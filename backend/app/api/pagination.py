"""Signed keyset pagination for marketplace queries with a stable UUID tie-breaker."""

from datetime import datetime
from decimal import Decimal
from time import time
from uuid import UUID

import jwt
from fastapi import HTTPException
from sqlalchemy import text

from app.onboarding.schemas import Page

# No client text is interpolated into SQL.
ORDERS = {
    "occurred": ("occurred_at", "ASC", datetime.fromisoformat),
    "sequence": ("seq", "ASC", int),
    "newest": ("created_at", "DESC", datetime.fromisoformat),
    "pickup_asc": ("pickup_start", "ASC", datetime.fromisoformat),
    "weight_asc": ("weight_kg", "ASC", Decimal),
    "weight_desc": ("weight_kg", "DESC", Decimal),
    "price_asc": ("price_pkr", "ASC", Decimal),
    "price_desc": ("price_pkr", "DESC", Decimal),
}


def market_page(db, secret, scope, params, statement, values, model):
    column, direction, parse = ORDERS[getattr(params, "sort", "newest")]
    if params.cursor:
        try:
            token = jwt.decode(
                params.cursor,
                secret,
                algorithms=["HS256"],
                audience="market-page",
                options={"require": ["exp"]},
            )
            if token["scope"] != scope:
                raise ValueError
            values.update(boundary=parse(token["boundary"]), last=UUID(token["last"]))
        except (
            jwt.InvalidTokenError,
            ValueError,
            TypeError,
            KeyError,
            OverflowError,
            ArithmeticError,
        ):
            raise HTTPException(400) from None
        comparison = "<" if direction == "DESC" else ">"
        statement += f" AND ({column},id){comparison}(:boundary,:last)"
    values["n"] = params.limit + 1
    rows = (
        db.execute(
            text(statement + f" ORDER BY {column} {direction},id {direction} LIMIT :n"),
            values,
        )
        .mappings()
        .all()
    )
    cursor = None
    if len(rows) > params.limit:
        rows = rows[:-1]
        cursor = jwt.encode(
            {
                "aud": "market-page",
                "scope": scope,
                "exp": int(time()) + 900,
                "boundary": str(rows[-1][column]),
                "last": str(rows[-1]["id"]),
            },
            secret,
            algorithm="HS256",
        )
    return Page(items=[model.model_validate(row) for row in rows], next_cursor=cursor)
