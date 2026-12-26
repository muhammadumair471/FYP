"""Private load commands and carrier-safe reads."""

import hmac
import json
from datetime import UTC, datetime, timedelta
from time import time
from uuid import UUID
from zoneinfo import ZoneInfo

import jwt
from fastapi import HTTPException, Response
from sqlalchemy import select, text

from app.auth.security import digest
from app.fleet.storage import DatabaseStorage, clean
from app.loads.schemas import Cancelled, Listing, Photo, Shipment
from app.models import Load, LoadImage, Location, VehicleCategory
from app.onboarding.schemas import Page

PK = ZoneInfo("Asia/Karachi")


class Loads:
    def __init__(self, svc, user, carrier=None):
        self.db = svc.db
        self.actor = user.id
        self.secret = svc.secret
        self.carrier = carrier
        self.storage = DatabaseStorage()
        if carrier is None:
            if "customer" not in user.roles:
                raise HTTPException(403)
        elif "transporter" not in user.roles or not self.db.scalar(
            text("SELECT dispatch_auth.can_represent(:carrier)"), {"carrier": carrier}
        ):
            raise HTTPException(403)

    def owned(self, lid, lock=False):
        stmt = select(Load).where(Load.id == lid, Load.customer_id == self.actor)
        item = self.db.scalar(stmt.with_for_update() if lock else stmt)
        if item is None:
            raise HTTPException(404)
        return item

    @staticmethod
    def shipment(item):
        result = Shipment.model_validate(item, from_attributes=True)
        if (
            result.status == "open"
            and result.pickup_end
            and result.pickup_end <= datetime.now(UTC)
        ):
            result.status = "expired"
        return result

    def listing(self, lid):
        row = (
            self.db.execute(
                text("SELECT * FROM dispatch_auth.freight(:carrier) WHERE id=:id"),
                {"carrier": self.carrier, "id": lid},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise HTTPException(404)
        return Listing.model_validate(row)

    def page(self, params, lid=None):
        filters = params.model_dump(exclude_none=True, exclude={"limit", "cursor"})
        scope = digest(f"{self.actor}/{self.carrier}/{lid}/{filters}")
        where = []
        values = {"n": params.limit + 1}
        if self.carrier:
            source = "dispatch_auth.freight(:carrier)"
            values["carrier"] = self.carrier
            model = Listing
        elif lid:
            self.owned(lid)
            source = "dispatch.load_images"
            model = Photo
            where.append("load_id=:lid")
            values["lid"] = lid
        else:
            source = "dispatch.loads"
            model = Shipment
            where.append("customer_id=:actor")
            values["actor"] = self.actor
        for field in (
            "pickup_id",
            "destination_id",
            "category_id",
            "pickup_date",
            "status",
        ):
            if field in filters:
                expr = (
                    field
                    if field != "status"
                    else "CASE WHEN status='open' AND pickup_end<=now() THEN 'expired' ELSE status END"
                )
                where.append(f"{expr}=:{field}")
                values[field] = filters[field]
        if params.cursor:
            try:
                token = jwt.decode(
                    params.cursor,
                    self.secret,
                    algorithms=["HS256"],
                    audience="load-page",
                    options={"require": ["exp"]},
                )
                if token["scope"] != scope:
                    raise ValueError
                values.update(
                    when=datetime.fromisoformat(token["when"]), last=UUID(token["last"])
                )
            except (
                jwt.InvalidTokenError,
                ValueError,
                KeyError,
                TypeError,
                OverflowError,
            ):
                raise HTTPException(400) from None
            where.append("(created_at,id)<(:when,:last)")
        # Select only fields in the chosen response, never full image rows or customer IDs.
        columns = [
            k for k in model.model_fields if not (model is Listing and k == "status")
        ]
        if model is Shipment:
            columns[columns.index("status")] = (
                "CASE WHEN status='open' AND pickup_end<=now() THEN 'expired' ELSE status END AS status"
            )
        sql = f"SELECT {','.join(columns)},created_at FROM {source} WHERE {' AND '.join(where) or 'true'} ORDER BY created_at DESC,id DESC LIMIT :n"
        rows = self.db.execute(text(sql), values).mappings().all()
        cursor = None
        if len(rows) > params.limit:
            rows = rows[:-1]
            cursor = jwt.encode(
                {
                    "scope": scope,
                    "aud": "load-page",
                    "exp": int(time()) + 900,
                    "when": rows[-1]["created_at"].isoformat(),
                    "last": str(rows[-1]["id"]),
                },
                self.secret,
                algorithm="HS256",
            )
        return Page(
            items=[model.model_validate(row) for row in rows], next_cursor=cursor
        )

    def image(self, lid, iid):
        doc = self.db.scalar(
            select(LoadImage).where(LoadImage.id == iid, LoadImage.load_id == lid)
        )
        if doc is None:
            raise HTTPException(404)
        return doc

    def download(self, lid, iid):
        self.owned(lid)
        doc = self.image(lid, iid)
        return Response(
            self.storage.read(doc),
            media_type=doc.mime_type,
            headers={
                "Cache-Control": "private, no-store",
                "Content-Disposition": "attachment",
                "X-Content-Type-Options": "nosniff",
            },
        )

    def validate(self, item, changes):
        now = datetime.now(UTC)
        start, end = item.pickup_start, item.pickup_end
        if start:
            if start <= now or start > now + timedelta(days=365):
                raise HTTPException(422)
            day = start.astimezone(PK).date()
            if "pickup_date" in changes and item.pickup_date != day:
                raise HTTPException(422)
            item.pickup_date = day
        if (
            item.pickup_date
            and not now.astimezone(PK).date()
            <= item.pickup_date
            <= (now + timedelta(days=365)).astimezone(PK).date()
        ):
            raise HTTPException(422)
        if end and (
            end <= now
            or end > now + timedelta(days=372)
            or (start and not start < end <= start + timedelta(days=7))
        ):
            raise HTTPException(422)
        if (
            item.pickup_coordinates
            and item.pickup_coordinates == item.destination_coordinates
        ):
            raise HTTPException(422)
        if (
            item.pickup_id
            and item.pickup_id == item.destination_id
            and item.pickup_address
            and item.destination_address
            and item.pickup_address.casefold() == item.destination_address.casefold()
        ):
            raise HTTPException(422)
        for model, uid in (
            (Location, item.pickup_id),
            (Location, item.destination_id),
            (VehicleCategory, item.category_id),
        ):
            if uid and not self.db.scalar(
                select(model.id).where(model.id == uid, model.status == "active")
            ):
                raise HTTPException(422)
        if item.status == "open":
            item.legacy_record = False
            if not all(
                (
                    start,
                    end,
                    item.weight_kg,
                    item.goods_category,
                    item.goods_type,
                    item.category_id,
                    item.pickup_coordinates or (item.pickup_id and item.pickup_address),
                    item.destination_coordinates
                    or (item.destination_id and item.destination_address),
                )
            ):
                raise HTTPException(422)
            if self.db.scalar(
                select(LoadImage.id).where(
                    LoadImage.load_id == item.id, LoadImage.status != "ready"
                )
            ):
                raise HTTPException(409)

    def command(self, action, retry, lid=None, body=None, file=None, iid=None):
        data = body.model_dump(exclude_unset=True) if body else {}
        if file:
            file_hash, mime, content = clean(file)
            data = {"file": file_hash, "mime": mime}
        op = f"loads/{action}/{lid}/{iid}"
        args = {
            "op": op,
            "retry": retry,
            "hash": hmac.digest(
                self.secret,
                b"load-retry:" + json.dumps(data, sort_keys=True, default=str).encode(),
                "sha256",
            ).hex(),
        }
        previous = self.db.scalar(
            text("SELECT dispatch_auth.previous_result(:op,:retry,:hash)"), args
        )
        if previous is not None:
            self.owned(lid or UUID(previous["id"]))
            return previous or None
        item = (
            self.owned(lid, True)
            if lid
            else Load(customer_id=self.actor, status="draft")
        )
        if item.status != "draft" and (
            item.status != "open" or action not in ("edit", "cancel")
        ):
            raise HTTPException(409)
        if (
            action == "edit"
            and item.status == "open"
            and item.pickup_end
            and item.pickup_end <= datetime.now(UTC)
        ):
            raise HTTPException(409)
        if action == "cancel":
            item.status = "cancelled"
            item.cancellation_reason = body.reason
        elif action == "upload":
            slots = set(
                self.db.scalars(
                    select(LoadImage.position).where(LoadImage.load_id == lid)
                )
            )
            if len(slots) >= 5:
                raise HTTPException(409)
            photo = LoadImage(
                load_id=lid,
                position=min(set(range(1, 6)) - slots),
                status="ready",
                size_bytes=len(content),
                mime_type=mime,
            )
            self.storage.put(photo, content)
            self.db.add(photo)
        elif action == "discard":
            self.db.delete(self.image(lid, iid))
        else:
            with self.db.no_autoflush:
                if action == "publish":
                    item.status = "open"
                for field, value in data.items():
                    setattr(item, field, value)
                self.validate(item, data)
            self.db.add(item)
        self.db.flush()
        self.db.execute(
            text("SELECT dispatch_auth.load_event(:lid,:action)"),
            {"lid": item.id, "action": action},
        )
        if action == "cancel":
            result = Cancelled(id=lid, status="cancelled")
        elif action == "upload":
            result = Photo.model_validate(photo, from_attributes=True)
        elif action == "discard":
            result = None
        else:
            self.db.refresh(item)
            result = self.shipment(item)
        self.db.execute(
            text(
                "SELECT dispatch_auth.record_result(:op,:retry,:hash,NULL,:target,'load',CAST(:payload AS jsonb))"
            ),
            {
                **args,
                "target": item.id,
                "payload": result.model_dump_json() if result else "{}",
            },
        )
        return result
