import hmac
import json
from datetime import UTC, datetime
from time import time
from uuid import UUID

import jwt
from fastapi import HTTPException, Response
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import Range

from app.auth.security import digest
from app.fleet.schemas import Category, City, Document, DriverView, Fit, VehicleView
from app.fleet.storage import DatabaseStorage, Storage, clean
from app.models import (
    Assignment,
    Driver,
    DriverDocument,
    Location,
    PersonalService,
    PersonalVehicle,
    PersonalVehicleDocument,
    ResourceBlock,
    Vehicle,
    VehicleCategory,
    VehicleDocument,
)
from app.onboarding.schemas import Page

DOCS = {
    Vehicle: VehicleDocument,
    Driver: DriverDocument,
    PersonalVehicle: PersonalVehicleDocument,
}


class Fleet:
    def __init__(
        self,
        service,
        model,
        cid=None,
        write=False,
        private=False,
        storage: Storage | None = None,
    ):
        self.db = service.db
        self.actor = service.actor
        self.secret = service.secret
        self.cid = cid
        self.model = model
        self.owner = False
        self.storage = storage or DatabaseStorage()
        if model in (Location, VehicleCategory):
            self.query = select(model).where(model.status == "active")
            return
        if model == PersonalVehicle:
            if not self.db.scalar(text("SELECT dispatch_auth.personal_access()")):
                raise HTTPException(403)
            self.owner = True
            self.scope = {"user_id": self.actor}
        else:
            if not cid:
                raise HTTPException(404)
            self.db.execute(
                text("SELECT set_config('dispatch.company_id',:cid,true)"),
                {"cid": str(cid)},
            )
            if write:
                service.guard(cid)
            if not self.db.scalar(
                text(
                    "SELECT EXISTS(SELECT FROM dispatch.company_members WHERE company_id=:cid AND user_id=:actor AND status='active')"
                ),
                {"cid": cid, "actor": self.actor},
            ):
                raise HTTPException(404)
            self.owner = self.db.scalar(text("SELECT dispatch.staff(true)"))
            if not self.owner and (
                private
                or write
                or not self.db.scalar(text("SELECT dispatch.staff(false)"))
            ):
                raise HTTPException(403)
            self.scope = {"company_id": cid}
        self.query = select(model).filter_by(**self.scope, deleted_at=None)
        self.doc = DOCS[model]
        self.parent = "driver_id" if model == Driver else "vehicle_id"

    def docs(self, asset):
        return select(self.doc).filter_by(
            **self.scope, **{self.parent: asset.id}, deleted_at=None
        )

    def one(self, uid, write=False):
        stmt = self.query.where(self.model.id == uid)
        item = self.db.scalar(stmt.with_for_update() if write else stmt)
        if not item:
            raise HTTPException(404)
        return item

    def contact(self, uid):
        return self.db.execute(
            text("SELECT * FROM dispatch_auth.driver_contact(:uid)"), {"uid": uid}
        ).first()

    def view(self, item):
        if isinstance(item, Location):
            return City.model_validate(item, from_attributes=True)
        if isinstance(item, VehicleCategory):
            return Category.model_validate(item, from_attributes=True)
        if isinstance(item, tuple(DOCS.values())):
            return Document(
                id=item.id,
                mime_type=item.media_type,
                kind=item.kind,
                size_bytes=item.size_bytes,
                status=item.status,
                expires_on=item.expires_on,
            )
        refs = (
            list(self.db.scalars(self.docs(item).with_only_columns(self.doc.id)))
            if self.owner
            else None
        )
        if isinstance(item, Driver):
            person = self.contact(item.user_id)
            if not person:
                raise HTTPException(404)
            return DriverView(
                id=item.id,
                company_id=self.cid,
                user_id=item.user_id,
                display_name=person.full_name,
                phone=person.phone,
                email=person.email,
                status=item.status if person.eligible else "suspended",
                license_status=item.license_status,
                document_ids=refs,
            )
        return VehicleView(
            id=item.id,
            company_id=self.cid,
            user_id=getattr(item, "user_id", None),
            registration=item.registration,
            body_type=item.body_type,
            cargo_length_ft=item.cargo_length_ft,
            capacity_kg=item.capacity_kg,
            category_id=item.category_id,
            city_id=item.city_id,
            available_from=item.available_dates.lower,
            available_until=item.available_dates.upper,
            status=item.status,
            verification_status=item.verification_status,
            document_ids=refs,
        )

    def page(self, params, asset_id=None):
        model = self.model
        stmt = self.query
        if asset_id:
            stmt = self.docs(self.one(asset_id))
            model = self.doc
        filters = params.model_dump(exclude_none=True, exclude={"limit", "cursor"})
        for name, value in filters.items():
            if name == "min_capacity_kg":
                stmt = stmt.where(model.capacity_kg >= value)
            elif model is Driver and name == "status":
                stmt = stmt.where(
                    text("""CASE WHEN (SELECT eligible FROM dispatch_auth.driver_contact(drivers.user_id))
                                      THEN drivers.status ELSE 'suspended' END = :effective""").bindparams(
                        effective=value
                    )
                )
            elif name in ("city", "province"):
                stmt = stmt.where(
                    func.lower(getattr(model, name)) == value.strip().lower()
                )
            else:
                stmt = stmt.where(getattr(model, name) == value)
        scope = digest(
            f"{self.actor}/{self.cid}/{model.__tablename__}/{asset_id}/{filters}"
        )
        if params.cursor:
            try:
                c = jwt.decode(
                    params.cursor,
                    self.secret,
                    algorithms=["HS256"],
                    audience="fleet-page",
                    options={"require": ["exp"]},
                )
                if c["scope"] != scope:
                    raise ValueError
                when = datetime.fromisoformat(c["when"])
                stmt = stmt.where(
                    (model.created_at < when)
                    | ((model.created_at == when) & (model.id < UUID(c["last"])))
                )
            except (
                jwt.InvalidTokenError,
                ValueError,
                KeyError,
                TypeError,
                OverflowError,
            ):
                raise HTTPException(400) from None
        rows = self.db.scalars(
            stmt.order_by(model.created_at.desc(), model.id.desc()).limit(
                params.limit + 1
            )
        ).all()
        cursor = None
        if len(rows) > params.limit:
            rows = rows[:-1]
            cursor = jwt.encode(
                {
                    "scope": scope,
                    "aud": "fleet-page",
                    "exp": int(time()) + 900,
                    "when": rows[-1].created_at.isoformat(),
                    "last": str(rows[-1].id),
                },
                self.secret,
                algorithm="HS256",
            )
        return Page(items=[self.view(row) for row in rows], next_cursor=cursor)

    def capacity(self, uid, body):
        vehicle = self.one(uid)
        if body.weight_kg > vehicle.capacity_kg:
            raise HTTPException(422)
        return Fit(
            vehicle_id=uid, weight_kg=body.weight_kg, capacity_kg=vehicle.capacity_kg
        )

    def idle(self, item):
        if self.model == PersonalVehicle:
            busy = self.db.scalar(
                select(PersonalService.id).where(
                    PersonalService.vehicle_id == item.id,
                    PersonalService.status.in_(("scheduled", "in_transit")),
                )
            )
        else:
            busy = self.db.scalar(
                select(Assignment.id).where(
                    getattr(Assignment, self.parent) == item.id,
                    Assignment.status.in_(("reserved", "acknowledged", "working")),
                )
            )
            busy = busy or self.db.scalar(
                select(ResourceBlock.id).where(
                    getattr(ResourceBlock, self.parent) == item.id,
                    ResourceBlock.status == "active",
                    func.upper(ResourceBlock.window_) > func.now(),
                )
            )
        if busy:
            raise HTTPException(409)

    def validate_asset(self, item, data):
        if self.model == Driver:
            person = self.contact(item.user_id)
            if not person or not person.eligible:
                raise HTTPException(422)
            if "license_number" in data:
                item.license_status = "pending"
            return
        if self.model == PersonalVehicle and item.status == "maintenance":
            raise HTTPException(422)
        for catalog, uid in (
            (VehicleCategory, item.category_id),
            (Location, item.city_id),
        ):
            if not self.db.scalar(
                select(catalog.id).where(catalog.id == uid, catalog.status == "active")
            ):
                raise HTTPException(422)
        start = data.get("available_from") or item.available_dates.lower
        end = data.get("available_until") or item.available_dates.upper
        if not start or not end or end <= start:
            raise HTTPException(422)
        item.available_dates = Range(start, end)
        if data.keys() & {
            "capacity_kg",
            "category_id",
            "registration",
            "body_type",
            "cargo_length_ft",
        }:
            item.verification_status = "pending"

    def download(self, uid, did):
        doc = self.db.scalar(self.docs(self.one(uid)).where(self.doc.id == did))
        if not doc or doc.media_type not in ("image/png", "image/jpeg"):
            raise HTTPException(404)
        return Response(
            self.storage.read(doc),
            media_type=doc.media_type,
            headers={
                "Content-Disposition": "attachment",
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "private, no-store",
            },
        )

    def command(self, action, retry, uid=None, body=None, did=None, file=None):
        if not self.owner:
            raise HTTPException(403)
        data = body.model_dump(exclude_unset=action != "create") if body else {}
        if file:
            file_hash, mime, content = clean(file)
            data = {"file": file_hash, "mime": mime}
        op = f"fleet/{self.model.__tablename__}/{self.cid}/{action}/{uid}/{did}"
        args = {
            "op": op,
            "retry": retry,
            "hash": hmac.digest(
                self.secret,
                b"fleet-retry:"
                + json.dumps(data, sort_keys=True, default=str).encode(),
                "sha256",
            ).hex(),
        }
        previous = self.db.scalar(
            text("SELECT dispatch_auth.previous_result(:op,:retry,:hash)"), args
        )
        if previous is not None:
            return previous or None
        item = self.one(uid, True) if uid else self.model(**self.scope)
        result = None
        if action in ("upload", "remove_document"):
            if file:
                doc = self.doc(
                    **self.scope,
                    **{self.parent: uid},
                    kind="supporting_document",
                    status="ready",
                    media_type=mime,
                    size_bytes=len(content),
                )
                self.storage.put(doc, content)
                self.db.add(doc)
            else:
                doc = self.db.scalar(
                    self.docs(item).where(self.doc.id == did).with_for_update()
                )
                if not doc:
                    raise HTTPException(404)
                doc.status = "retired"
                doc.deleted_at = datetime.now(UTC)
                self.storage.retire(doc)
            if self.model == Driver:
                item.license_status = "pending"
            else:
                item.verification_status = "pending"
            self.db.flush()
            if file:
                result = self.view(doc)
            target = doc
        else:
            if uid:
                self.idle(item)
            if action == "retire":
                item.deleted_at = datetime.now(UTC)
                item.status = "retired"
                for doc in self.db.scalars(self.docs(item)):
                    doc.deleted_at = item.deleted_at
                    doc.status = "retired"
                    self.storage.retire(doc)
                self.db.flush()
                if self.model == Driver:
                    self.db.execute(
                        text("SELECT dispatch_auth.retire_driver(:uid)"),
                        {"uid": item.user_id},
                    )
            else:
                with self.db.no_autoflush:
                    for name, value in data.items():
                        if name not in ("available_from", "available_until"):
                            setattr(item, name, value)
                    self.validate_asset(item, data)
                self.db.add(item)
                self.db.flush()
                self.db.refresh(item)
                result = self.view(item)
            target = item
        self.db.execute(
            text(
                "SELECT dispatch_auth.record_result(:op,:retry,:hash,:cid,:target,:kind,CAST(:payload AS jsonb))"
            ),
            {
                **args,
                "cid": self.cid,
                "target": target.id,
                "kind": target.__tablename__,
                "payload": result.model_dump_json() if result else "{}",
            },
        )
        return result
