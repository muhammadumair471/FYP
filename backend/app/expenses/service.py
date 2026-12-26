import hmac
from decimal import ROUND_HALF_UP, Decimal, localcontext

from fastapi import HTTPException
from sqlalchemy import text

from app.api.pagination import market_page
from app.auth.security import digest
from app.expenses.schemas import Entry, FleetProfit, TripProfit

READ = """SELECT id,trip_id,submitted_by,kind,amount_pkr,incurred_on,notes,receipt,status,
 decided_by,decision_reason,replaces_id,correction_reason,created_at,superseded_status
 FROM dispatch_auth.visible_costs() WHERE company_id=:cid"""
ZERO = Decimal("0.00")


def margin(profit, revenue):
    if profit is None or not revenue:
        return None
    with localcontext() as ctx:
        ctx.prec = 64
        return (profit * 100 / revenue).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )


class Ledger:
    def __init__(self, svc, cid, owner=False):
        self.db = svc.db
        self.cid = cid
        self.actor = svc.actor
        self.secret = svc.secret
        self.db.execute(
            text("SELECT set_config('dispatch.company_id',:cid,true)"),
            {"cid": str(cid)},
        )
        m = self.db.execute(
            text("""SELECT is_owner,is_dispatcher,is_driver FROM dispatch.company_members
          WHERE company_id=:cid AND user_id=:actor AND status='active'"""),
            {"cid": cid, "actor": self.actor},
        ).first()
        if not m:
            raise HTTPException(404)
        if not m.is_owner and (owner or not (m.is_dispatcher or m.is_driver)):
            raise HTTPException(403)

    def one(self, eid):
        row = (
            self.db.execute(text(READ + " AND id=:eid"), {"cid": self.cid, "eid": eid})
            .mappings()
            .first()
        )
        if not row:
            raise HTTPException(404)
        return Entry.model_validate(row)

    def page(self, params):
        values = params.model_dump(exclude_none=True, exclude={"cursor", "limit"})
        values["cid"] = self.cid
        sql = READ
        for key in ("status", "kind", "trip_id"):
            if key in values:
                sql += f" AND {key}=:{key}"
        if "from_date" in values:
            sql += " AND incurred_on>=:from_date"
        if "to" in values:
            sql += " AND incurred_on<=:to"
        return market_page(
            self.db,
            self.secret,
            digest(f"expenses/{self.actor}/{values}"),
            params,
            sql,
            values,
            Entry,
        )

    def write(self, action, target, body, retry):
        payload = body.model_dump_json()
        keys = {
            "op": f"expense/{self.cid}/{action}/{target}",
            "retry": retry,
            "hash": hmac.digest(self.secret, payload.encode(), "sha256").hex(),
        }
        old = self.db.scalar(
            text("SELECT dispatch_auth.previous_result(:op,:retry,:hash)"), keys
        )
        if old is not None:
            self.one(old["id"])
            return Entry.model_validate(old)
        eid = self.db.scalar(
            text(
                "SELECT dispatch_auth.cost_command(:action,:target,CAST(:payload AS jsonb))"
            ),
            {"action": action, "target": target, "payload": payload},
        )
        result = self.one(eid)
        self.db.execute(
            text("""SELECT dispatch_auth.record_result(:op,:retry,:hash,:cid,:eid,
            'expense',CAST(:response AS jsonb))"""),
            {**keys, "cid": self.cid, "eid": eid, "response": result.model_dump_json()},
        )
        return result

    def trip(self, tid):
        # One snapshot for revenue, certification and every active category.
        rows = self.db.execute(
            text("""
          SELECT r.revenue_pkr,t.booking_id,t.status,t.certified_at,e.kind,e.status AS review,sum(e.amount_pkr) AS total
          FROM dispatch.trips t JOIN dispatch_auth.trip_revenues() r ON r.trip_id=t.id
          LEFT JOIN dispatch.expenses e ON e.company_id=t.company_id AND e.trip_id=t.id
            AND e.status IN ('pending','approved')
          WHERE t.company_id=:cid AND t.id=:tid
          GROUP BY t.id,r.revenue_pkr,e.kind,e.status
        """),
            {"cid": self.cid, "tid": tid},
        ).all()
        if not rows:
            raise HTTPException(404)
        trip = rows[0]
        revenue = trip.revenue_pkr
        totals = {"pending": ZERO, "approved": ZERO}
        breakdown = {}
        for row in rows:
            if row.kind:
                totals[row.review] += row.total
                breakdown[row.kind] = breakdown.get(row.kind, ZERO) + row.total
        warnings = []
        if revenue is None:
            warnings.append("missing_revenue")
        if totals["pending"]:
            warnings.append("pending_review")
        if not trip.certified_at:
            warnings.append("costs_not_certified")
        if trip.status == "cancelled":
            warnings.append("cancelled_trip")
        if not breakdown and not trip.certified_at:
            warnings.append("no_costs_recorded")
            costs = None
        else:
            costs = totals["approved"] + totals["pending"]
        profit = (
            None
            if revenue is None or costs is None or trip.status == "cancelled"
            else revenue - costs
        )
        return TripProfit(
            trip_id=tid,
            source="booking" if trip.booking_id else "internal_job",
            revenue_pkr=revenue,
            approved_pkr=totals["approved"],
            pending_pkr=totals["pending"],
            expenses_pkr=costs,
            breakdown_pkr=breakdown,
            net_profit_pkr=profit,
            margin_percent=margin(profit, revenue),
            certified_at=trip.certified_at,
            status="incomplete"
            if warnings
            else "final"
            if trip.status == "closed"
            else "certified",
            warnings=warnings,
        )

    def _delivered_costs(self, params):
        # Aggregate expenses before summing revenue. EXISTS avoids multiplying totals on reassignment.
        sql = """
        WITH delivered AS (
          SELECT t.id,r.revenue_pkr,t.status,t.certified_at,
           (SELECT max(h.occurred_at) FROM dispatch.trip_events h WHERE h.company_id=t.company_id
             AND h.trip_id=t.id AND h.event='delivered') AT TIME ZONE 'Asia/Karachi' AS delivered_at
          FROM dispatch.trips t JOIN dispatch_auth.trip_revenues() r ON t.id=r.trip_id
          WHERE t.company_id=:cid AND t.status IN ('delivered','closed')
        """
        values = params.model_dump(exclude_none=True)
        values["cid"] = self.cid
        filters = "".join(
            f" AND a.{k}=:{k}" for k in ("vehicle_id", "driver_id") if k in values
        )
        if filters:
            sql += (
                " AND EXISTS(SELECT FROM dispatch.assignments a WHERE a.company_id=:cid AND a.trip_id=t.id AND a.status='completed'"
                + filters
                + ")"
            )
        sql += """
        ), per_trip AS (
          SELECT d.id,d.delivered_at::date AS delivery_date,d.revenue_pkr,coalesce(sum(e.amount_pkr) FILTER(WHERE e.status='approved'),0.00) AS costs,
           d.status='closed' AND d.certified_at IS NOT NULL AND d.revenue_pkr IS NOT NULL
           AND count(*) FILTER(WHERE e.status='pending')=0 AS finalized
          FROM delivered d LEFT JOIN dispatch.expenses e ON e.company_id=:cid AND e.trip_id=d.id WHERE true
        """
        if "from_date" in values:
            sql += " AND d.delivered_at::date>=:from_date"
        if "to" in values:
            sql += " AND d.delivered_at::date<=:to"
        sql += """
          GROUP BY d.id,d.delivered_at,d.revenue_pkr,d.status,d.certified_at
        )
        """
        return sql, values

    def export_rows(self, params):
        sql, values = self._delivered_costs(params)
        sql += """
        SELECT id,delivery_date,revenue_pkr,costs,revenue_pkr-costs AS profit
        FROM per_trip WHERE finalized ORDER BY delivery_date,id LIMIT 10001
        """
        rows = self.db.execute(text(sql), values).all()
        if len(rows) > 10000:
            raise HTTPException(409)
        return rows

    def fleet(self, params):
        sql, values = self._delivered_costs(params)
        sql += """
        SELECT count(*) FILTER(WHERE finalized) AS finalized_count,
          count(*) FILTER(WHERE NOT finalized) AS incomplete_count,
          sum(revenue_pkr) FILTER(WHERE finalized) AS revenue_pkr,
          sum(costs) FILTER(WHERE finalized) AS expenses_pkr FROM per_trip
        """
        row = self.db.execute(text(sql), values).mappings().one()
        revenue = row["revenue_pkr"]
        profit = revenue - row["expenses_pkr"] if revenue is not None else None
        return FleetProfit(
            **row, profit_pkr=profit, margin_percent=margin(profit, revenue)
        )
