import hmac

from fastapi import HTTPException
from sqlalchemy import text

from app.api.pagination import market_page
from app.auth.security import digest
from app.trips.schemas import (
    AssignmentView,
    Certificate,
    DrivingTrip,
    EventView,
    JobView,
    TripView,
)

# Only fixed projections and server-selected sources enter SQL.
slot = "lower(window_) AS start_at,upper(window_) AS end_at"
assignment = f"id,trip_id,vehicle_id,driver_id,status,{slot}"
sources = {
    "job": (
        "dispatch.internal_jobs",
        "id,pickup_id,destination_id,category_id,pickup_date,goods_type,weight_kg,revenue_pkr,status",
        JobView,
    ),
    "trip": (
        "dispatch.trips",
        f"id,company_id,booking_id,internal_job_id,status,{slot}",
        TripView,
    ),
    "assignment": ("dispatch.assignments", assignment, AssignmentView),
    "mine": ("dispatch_auth.my_driving_work()", assignment, AssignmentView),
    "history": (
        "dispatch.trip_events",
        "id,trip_id,event,occurred_at,notes,proof",
        EventView,
    ),
}


class Dispatch:
    def __init__(self, svc, cid, driver=False):
        self.db = svc.db
        self.cid = cid
        self.actor = svc.actor
        self.secret = svc.secret
        self.db.execute(
            text("SELECT set_config('dispatch.company_id',:cid,true)"),
            {"cid": str(cid)},
        )
        member = self.db.execute(
            text(
                "SELECT is_driver,is_owner,is_dispatcher FROM dispatch.company_members WHERE company_id=:cid AND user_id=:uid AND status='active'"
            ),
            {"cid": cid, "uid": self.actor},
        ).first()
        if member is None:
            raise HTTPException(404)
        self.owner = member.is_owner
        if not (
            member.is_driver if driver else member.is_owner or member.is_dispatcher
        ):
            raise HTTPException(403)

    def driving_trip(self, target):
        row = self.db.scalar(
            text("SELECT dispatch_auth.my_trip(:tid)"), {"tid": target}
        )
        if not row:
            raise HTTPException(404)
        return DrivingTrip.model_validate(row)

    def one(self, kind, target):
        table, fields, model = sources[kind]
        row = (
            self.db.execute(
                text(f"SELECT {fields} FROM {table} WHERE company_id=:cid AND id=:id"),
                {"cid": self.cid, "id": target},
            )
            .mappings()
            .first()
        )
        if not row:
            raise HTTPException(404)
        return model.model_validate(row)

    def page(self, kind, params, tid=None):
        table, fields, model = sources[kind]
        values = params.model_dump(exclude_none=True, exclude={"cursor", "limit"})
        values["cid"] = self.cid
        sql = f"SELECT {fields} FROM {table} x WHERE company_id=:cid"
        if tid:
            self.one("trip", tid)
            values["trip_id"] = tid
        for name in ("trip_id", "status", "pickup_date"):
            if name in values:
                sql += f" AND x.{name}=:{name}"
        if "from_at" in values:
            sql += " AND upper(window_)>:from_at"
        if "to" in values:
            sql += " AND lower(window_)<:to"
        filters = "".join(
            f" AND {key}=:{key}" for key in ("driver_id", "vehicle_id") if key in values
        )
        if filters and kind == "trip":
            sql += (
                " AND EXISTS(SELECT FROM dispatch.assignments WHERE company_id=:cid AND trip_id=x.id AND status IN ('reserved','acknowledged','working')"
                + filters
                + ")"
            )
        else:
            sql += filters
        scope = digest(f"dispatch/{self.actor}/{kind}/{values}")
        return market_page(self.db, self.secret, scope, params, sql, values, model)

    def command(self, cmd, retry, target=None, body=None):
        if cmd in ("certify", "reopen") and not self.owner:
            raise HTTPException(403)
        payload = body.model_dump_json() if body else "{}"
        keys = {
            "op": f"dispatch/{self.cid}/{cmd}/{target}",
            "retry": retry,
            "hash": hmac.digest(self.secret, payload.encode(), "sha256").hex(),
        }
        old = self.db.scalar(
            text("SELECT dispatch_auth.previous_result(:op,:retry,:hash)"), keys
        )
        if old is not None:
            return old
        result = self.db.scalar(
            text(
                "SELECT dispatch_auth.trip_command(:cmd,:target,CAST(:payload AS jsonb))"
            ),
            {"cmd": cmd, "target": target, "payload": payload},
        )
        kind = {
            "job": "job",
            "reserve": "assignment",
            "replace": "assignment",
            "ack": "mine",
            "event": "event",
            "certify": "certificate",
        }.get(cmd, "trip")
        if cmd == "certify":
            response = Certificate.model_validate(result)
        elif cmd == "event":
            response = EventView.model_validate(result)
        else:
            response = self.one(kind, result["id"])
        self.db.execute(
            text(
                "SELECT dispatch_auth.record_result(:op,:retry,:hash,:cid,:id,:kind,CAST(:response AS jsonb))"
            ),
            {
                **keys,
                "cid": self.cid,
                "id": result.get("id", target),
                "kind": "assignment" if kind == "mine" else kind,
                "response": response.model_dump_json(),
            },
        )
        return response
