"""Party-scoped quotes. SQL commands lock the shipment and recheck eligibility."""

import hmac
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.api.pagination import market_page
from app.auth.security import digest
from app.loads.service import Loads
from app.offers.schemas import Comparison, OfferView, Quote, Withdrawn


class Offers:
    def __init__(self, party: Loads):
        self.party = party
        self.db = party.db
        self.carrier = party.carrier

    def detail(self, oid: UUID):
        row = (
            self.db.execute(
                text("SELECT * FROM dispatch_auth.quotes(:carrier) WHERE id=:id"),
                {"carrier": self.carrier, "id": oid},
            )
            .mappings()
            .first()
        )
        if not row:
            raise HTTPException(404)
        return OfferView.model_validate(row)

    def page(self, params: Comparison, lid: UUID | None = None):
        if self.carrier is None:
            self.party.owned(lid)
        else:
            lid = params.load_id
        scope = digest(
            f"offers/{self.party.actor}/{self.carrier}/{lid}/{params.status}/{params.sort}"
        )
        values = {"carrier": self.carrier}
        sql = "SELECT * FROM dispatch_auth.quotes(:carrier) WHERE true"
        if self.carrier is None:
            sql = """SELECT q.*, dispatch_auth.quote_verification(q.id) AS verification_status
                     FROM dispatch_auth.quotes(:carrier) q WHERE true"""
        if lid:
            sql += " AND load_id=:lid"
            values["lid"] = lid
        if params.status:
            sql += " AND status=:status"
            values["status"] = params.status
        return market_page(
            self.db, self.party.secret, scope, params, sql, values, OfferView
        )

    def write(self, action: str, retry: UUID, target: UUID, body: Quote | None = None):
        if not self.carrier:
            raise HTTPException(403)
        op = f"offers/{self.carrier}/{action}/{target}"
        data = body.model_dump_json() if body else ""
        keys = {
            "op": op,
            "retry": retry,
            "hash": hmac.digest(
                self.party.secret, b"offer-retry:" + data.encode(), "sha256"
            ).hex(),
        }
        previous = self.db.scalar(
            text("SELECT dispatch_auth.previous_result(:op,:retry,:hash)"), keys
        )
        if previous is not None:
            self.detail(UUID(previous["id"]))
            return previous
        values = {
            "operation": action,
            "carrier": self.carrier,
            "shipment": target if action == "submit" else None,
            "previous": None if action == "submit" else target,
            "revision": getattr(body, "expected_revision", None),
            "amount": body.price_pkr if body else None,
            "pickup": body.estimated_pickup if body else None,
            "delivery": body.estimated_delivery if body else None,
            "note": body.message if body else None,
        }
        oid = self.db.scalar(
            text("""SELECT dispatch_auth.write_offer(
            :operation,:carrier,:shipment,:previous,CAST(:revision AS integer),
            CAST(:amount AS numeric),:pickup,:delivery,:note)"""),
            values,
        )
        result = (
            Withdrawn(id=oid, status="withdrawn")
            if action == "withdraw"
            else self.detail(oid)
        )
        self.db.execute(
            text("""
            SELECT dispatch_auth.record_result(:op,:retry,:hash,
             (SELECT company_id FROM dispatch_auth.memberships(dispatch.actor()) WHERE carrier_id=:carrier),
             :target,'offer',CAST(:payload AS jsonb))"""),
            {
                **keys,
                "carrier": self.carrier,
                "target": oid,
                "payload": result.model_dump_json(),
            },
        )
        return result
