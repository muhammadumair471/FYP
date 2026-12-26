"""All onboarding operations share one transaction and one verified actor."""

import json
from collections.abc import Iterator
from datetime import datetime
from time import time
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.auth.dependencies import auth_db, current_user, profile
from app.auth.schemas import Profile
from app.auth.security import digest, key
from app.onboarding.schemas import CompanyView, Invitation, Member, Page, Paging, Roster


class Onboarding:
    def __init__(self, db: Session, user: Profile, secret: bytes):
        self.db = db
        self.actor = user.id
        self.secret = secret
        db.execute(
            text("SELECT set_config('dispatch.user_id',:uid,true)"),
            {"uid": str(user.id)},
        )

    def company(self, cid):
        row = (
            self.db.execute(
                text("SELECT * FROM dispatch_auth.my_companies() WHERE id=:cid"),
                {"cid": cid},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise HTTPException(404)
        return CompanyView.model_validate(row)

    def guard(self, cid, invite=None):
        self.db.execute(
            text("SELECT dispatch_auth.team_guard(:cid,:invite)"),
            {"cid": cid, "invite": invite},
        )

    def page(self, params: Paging, kind: str, cid: UUID | None = None):
        values = {"n": params.limit + 1}
        filters = []
        column = "id"
        if kind == "companies":
            source = "dispatch_auth.my_companies()"
            model = CompanyView
        elif kind == "invitations":
            source = "dispatch_auth.my_invites()"
            model = Invitation
            column = "membership_id"
        else:
            self.guard(cid)
            source = "dispatch_auth.roster(:cid)"
            values["cid"] = cid
            model = Member
            if isinstance(params, Roster):
                if params.role:
                    filters.append(
                        {
                            "owner": "is_owner",
                            "dispatcher": "is_dispatcher",
                            "driver": "is_driver",
                        }[params.role]
                    )
                if params.status:
                    filters.append("status=:status")
                    values["status"] = params.status
        scope = digest(
            f"{self.actor}:{kind}:{cid}:"
            + params.model_dump_json(exclude={"cursor", "limit"})
        )
        if params.cursor:
            try:
                token = jwt.decode(
                    params.cursor,
                    self.secret,
                    algorithms=["HS256"],
                    audience="onboarding-page",
                    options={"require": ["exp"]},
                )
                if token["scope"] != scope:
                    raise ValueError
                values.update(
                    when=datetime.fromisoformat(token["when"]), last=UUID(token["last"])
                )
            except (
                jwt.InvalidTokenError,
                KeyError,
                ValueError,
                TypeError,
                OverflowError,
            ):
                raise HTTPException(400) from None
            filters.append(f"(created_at,{column})<(:when,:last)")
        # Identifiers and predicates are fixed above. Bind all client-supplied values.
        where = " AND ".join(filters) or "TRUE"
        sql = f"SELECT * FROM {source} WHERE {where} ORDER BY created_at DESC,{column} DESC LIMIT :n"
        rows = self.db.execute(text(sql), values).mappings().all()
        cursor = None
        if len(rows) > params.limit:
            rows = rows[:-1]
            cursor = jwt.encode(
                {
                    "scope": scope,
                    "aud": "onboarding-page",
                    "exp": int(time()) + 900,
                    "when": rows[-1]["created_at"].isoformat(),
                    "last": str(rows[-1][column]),
                },
                self.secret,
                algorithm="HS256",
            )
        return Page(
            items=[model.model_validate(row) for row in rows], next_cursor=cursor
        )

    def command(self, action, retry, body=None, cid=None, mid=None):
        if cid:
            self.guard(cid, mid if action == "accept" else None)
        data = (
            body.model_dump(mode="json", exclude_unset=action != "invite")
            if body
            else {}
        )
        encoded = json.dumps(data, sort_keys=True)
        op = f"onboarding/{action}/{cid}/{mid}"
        args = {"op": op, "retry": retry, "hash": digest(encoded)}
        previous = self.db.scalar(
            text("SELECT dispatch_auth.previous_result(:op,:retry,:hash)"), args
        )
        if previous is not None:
            if action == "create":
                self.company(UUID(previous["id"]))
            if action == "accept" and not self.db.scalar(
                text(
                    "SELECT EXISTS(SELECT FROM dispatch_auth.my_companies() WHERE id=:cid)"
                ),
                {"cid": cid},
            ):
                raise HTTPException(409)
            return previous or None
        if action in ("profile", "role"):
            if action == "profile":
                self.db.execute(
                    text("SELECT dispatch_auth.edit_profile(CAST(:data AS jsonb))"),
                    {"data": encoded},
                )
            else:
                self.db.execute(
                    text("SELECT dispatch_auth.activate(:actor,:role)"),
                    {"actor": self.actor, "role": data["role"]},
                )
            result = profile(self.db, self.actor, None)
            target = self.actor
            kind = "user"
        elif action in ("create", "edit"):
            cid = self.db.scalar(
                text("SELECT dispatch_auth.save_company(:cid,CAST(:data AS jsonb))"),
                {"cid": cid, "data": encoded},
            )
            result = self.company(cid)
            target = cid
            kind = "company"
        else:
            row = (
                self.db.execute(
                    text(
                        "SELECT * FROM dispatch_auth.change_member(:cid,:mid,:action,CAST(:data AS jsonb))"
                    ),
                    {"cid": cid, "mid": mid, "action": action, "data": encoded},
                )
                .mappings()
                .one()
            )
            result = Member.model_validate(row) if action != "revoke" else None
            target = row["id"]
            kind = "membership"
        self.db.execute(
            text(
                "SELECT dispatch_auth.record_result(:op,:retry,:hash,:cid,:target,:kind,CAST(:payload AS jsonb))"
            ),
            {
                **args,
                "cid": cid,
                "target": target,
                "kind": kind,
                "payload": result.model_dump_json() if result else "{}",
            },
        )
        return result


def service(
    request: Request,
    user: Annotated[Profile, Depends(current_user)],
    db: Annotated[Session, Depends(auth_db)],
) -> Iterator[Onboarding]:
    if any(
        len(request.query_params.getlist(name)) > 1 for name in request.query_params
    ):
        raise HTTPException(422)
    try:
        with db.begin():
            yield Onboarding(db, user, key(request))
    except DBAPIError as exc:
        conflict = {"P0410": "LOAD_ALREADY_BOOKED", "P0411": "OFFER_STALE"}.get(
            getattr(exc.orig, "sqlstate", None)
        )
        if conflict:
            raise HTTPException(409, detail=conflict) from None
        status = {
            "P0403": 403,
            "P0404": 404,
            "P0409": 409,
            "P0422": 422,
            "23505": 409,
            "23P01": 409,
        }.get(getattr(exc.orig, "sqlstate", None))
        if status:
            raise HTTPException(status) from None
        raise
