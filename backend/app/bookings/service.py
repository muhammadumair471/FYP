"""All commands run inside the verified actor transaction supplied by the API."""

import hmac
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.api.pagination import market_page
from app.auth.security import digest
from app.bookings.schemas import Acceptance, BookingView, Cancellation, Event, Schedule
from app.loads.service import Loads


class Bookings:
    def __init__(self, party: Loads):
        self.db = party.db
        self.carrier = party.carrier
        self.actor = party.actor
        self.secret = party.secret

    def detail(self, bid):
        row = (
            self.db.execute(
                text(
                    "SELECT * FROM dispatch_auth.party_bookings(:carrier) WHERE id=:bid"
                ),
                {"carrier": self.carrier, "bid": bid},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise HTTPException(404)
        return BookingView.model_validate(row)

    def page(self, params, bid=None):
        filters = params.model_dump(exclude_none=True, exclude={"limit", "cursor"})
        scope = digest(f"booking/{self.actor}/{self.carrier}/{bid}/{filters}")
        values = {"carrier": self.carrier}
        if bid:
            self.detail(bid)
            values["bid"] = bid
            model = Event
            sql = "SELECT * FROM dispatch_auth.party_history(:carrier,:bid) WHERE true"
        else:
            model = BookingView
            sql = "SELECT * FROM dispatch_auth.party_bookings(:carrier) WHERE true"
        for field in ("status", "load_id", "track"):
            if field in filters:
                sql += f" AND {field}=:{field}"
                values[field] = filters[field]
        return market_page(self.db, self.secret, scope, params, sql, values, model)

    def command(self, action, target, retry, body):
        operation = f"booking/{action}/{self.carrier}/{target}"
        fingerprint = hmac.digest(
            self.secret, b"booking-retry:" + body.model_dump_json().encode(), "sha256"
        ).hex()
        keys = {"op": operation, "retry": retry, "hash": fingerprint}
        previous = self.db.scalar(
            text("SELECT dispatch_auth.previous_result(:op,:retry,:hash)"), keys
        )
        if previous is not None:
            self.detail(UUID(previous["id"]) if action == "accept" else target)
            return previous
        if isinstance(body, Acceptance):
            if self.carrier is not None:
                raise HTTPException(403)
            bid = self.db.scalar(
                text(
                    "SELECT dispatch_auth.accept_offer(:lid,:oid,CAST(:rev AS integer),CAST(:price AS numeric))"
                ),
                {
                    "lid": body.load_id,
                    "oid": target,
                    "rev": body.expected_revision,
                    "price": body.expected_price_pkr,
                },
            )
        else:
            bid = target
            schedule = isinstance(body, Schedule)
            args = {
                "bid": bid,
                "carrier": self.carrier,
                "channel": "progress" if schedule else action,
                "step": "scheduled" if schedule else body.event,
                "description": body.reason
                if isinstance(body, Cancellation)
                else getattr(body, "summary", None),
                "vehicle": body.vehicle_id if schedule else None,
                "starts": body.start_at if schedule else None,
                "ends": body.end_at if schedule else None,
            }
            eid = self.db.scalar(
                text("""SELECT dispatch_auth.booking_action(:bid,:carrier,:channel,:step,
               :description,:vehicle,:starts,:ends)"""),
                args,
            )
        if action == "arrangement":
            row = (
                self.db.execute(
                    text(
                        "SELECT * FROM dispatch_auth.party_history(:carrier,:bid) WHERE id=:eid"
                    ),
                    {"carrier": self.carrier, "bid": bid, "eid": eid},
                )
                .mappings()
                .one()
            )
            result = Event.model_validate(row)
        else:
            result = self.detail(bid)
        self.db.execute(
            text("""SELECT dispatch_auth.record_result(:op,:retry,:hash,
           (SELECT company_id FROM dispatch_auth.memberships(dispatch.actor()) WHERE carrier_id=CAST(:carrier AS uuid)),
           :bid,'booking',CAST(:payload AS jsonb))"""),
            {
                **keys,
                "carrier": self.carrier,
                "bid": bid,
                "payload": result.model_dump_json(),
            },
        )
        return result
