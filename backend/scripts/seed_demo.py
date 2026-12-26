"""Seed fictional development data only. No credentials, market data or real identities."""

import argparse
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import NAMESPACE_URL, UUID, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.models import (
    Carrier,
    Company,
    CompanyMember,
    Driver,
    Expense,
    InternalJob,
    Load,
    Location,
    Offer,
    Trip,
    User,
    UserRole,
    Vehicle,
    VehicleCategory,
)
from scripts.database import owner_engine


def demo_id(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"https://demo.invalid/dispatch-ai/{key}")


def seed(db: Session) -> bool:
    """Insert a single complete fixture in the caller's transaction. Never reset data."""
    db.execute(text("LOCK TABLE dispatch.users IN SHARE ROW EXCLUSIVE MODE"))
    if db.get(User, demo_id("customer")):
        return False
    if db.scalar(select(User.id).limit(1)) or db.scalar(select(Company.id).limit(1)):
        raise RuntimeError(
            "Refusing to mix fictional accounts with an existing dataset"
        )

    def add(model, key, **fields):
        item = model(id=demo_id(key), **fields)
        db.add(item)
        db.flush()
        return item

    def person(key):
        # Locked password marker, deliberately not a usable authentication hash.
        return add(
            User,
            key,
            full_name=f"Fictional {key}",
            email=f"{key}@demo.invalid",
            password_hash="!",
            status="active",
        )

    zone = ZoneInfo("Asia/Karachi")
    today = datetime.now(zone).date()
    customer = person("customer")
    add(UserRole, "customer-role", user_id=customer.id, role="customer")
    places = []
    for city in ("Lahore", "Faisalabad"):
        location = db.scalar(select(Location).filter_by(city=city, province="Punjab"))
        if location is None:
            location = add(
                Location, city, city=city, province="Punjab", status="active"
            )
        places.append(location)

    category = db.scalar(select(VehicleCategory).filter_by(label="Mazda"))
    if category is None:
        category = add(VehicleCategory, "category", label="Mazda", status="active")
    if category.status != "active" or any(place.status != "active" for place in places):
        raise RuntimeError("Demo requires active cities and category")

    carriers = []
    for code in ("a", "b"):
        owner = person(f"owner-{code}")
        add(UserRole, f"carrier-role-{code}", user_id=owner.id, role="transporter")
        if code == "a":
            add(UserRole, "second-role", user_id=owner.id, role="customer")
        company = add(
            Company,
            f"company-{code}",
            name=f"Fictional Fleet {code.upper()}",
            created_by=owner.id,
            status="active",
        )
        scope = {"company_id": company.id}
        add(
            CompanyMember,
            f"owner-member-{code}",
            **scope,
            user_id=owner.id,
            is_owner=True,
            can_bid=True,
            status="active",
        )
        carrier = add(Carrier, f"carrier-{code}", **scope, status="active")
        carriers.append((carrier.id, owner.id))
        for index, capacity in enumerate((3000, 5000)):
            tag = f"{code}-{index}"
            account = person(f"driver-{tag}")
            add(
                CompanyMember,
                f"member-{tag}",
                **scope,
                user_id=account.id,
                is_driver=True,
                status="active",
            )
            add(
                Driver,
                f"driver-row-{tag}",
                **scope,
                user_id=account.id,
                license_number=f"FICTIONAL-{tag}",
                status="available",
            )
            add(
                Vehicle,
                f"vehicle-{tag}",
                **scope,
                registration=f"FICTIONAL-{tag}",
                category_id=category.id,
                city_id=places[index].id,
                capacity_kg=Decimal(capacity),
                available_dates=Range(today, today + timedelta(days=30)),
                status="available",
            )

        job = add(
            InternalJob,
            f"job-{code}",
            **scope,
            pickup_id=places[0].id,
            destination_id=places[1].id,
            category_id=category.id,
            weight_kg=1000,
            goods_type="Fictional internal freight",
            pickup_date=today,
            status="planned",
        )
        start = datetime.combine(today, datetime.min.time(), zone) + timedelta(hours=9)
        trip = add(
            Trip,
            f"trip-{code}",
            **scope,
            internal_job_id=job.id,
            window_=Range(start, start + timedelta(hours=3)),
            status="planned",
        )
        add(
            Expense,
            f"expense-{code}",
            **scope,
            trip_id=trip.id,
            submitted_by=owner.id,
            amount_pkr=Decimal("1.00"),
            incurred_on=today,
            kind="other",
            status="pending",
        )

    for index, kg in enumerate((2000, 4000)):
        load = add(
            Load,
            f"load-{index}",
            customer_id=customer.id,
            pickup_id=places[index].id,
            destination_id=places[1 - index].id,
            pickup_date=today + timedelta(days=index + 1),
            pickup_address="Fictional pickup depot",
            destination_address="Fictional receiving depot",
            pickup_start=start + timedelta(days=index + 1),
            pickup_end=start + timedelta(days=index + 1, hours=2),
            goods_category="general",
            goods_type="Fictional demo cartons",
            weight_kg=kg,
            category_id=category.id,
            notes="Synthetic demonstration only. Quotes are not market rates.",
            status="open",
        )
        for bidder, (carrier_id, actor_id) in enumerate(carriers):
            add(
                Offer,
                f"offer-{index}-{bidder}",
                load_id=load.id,
                carrier_id=carrier_id,
                submitted_by=actor_id,
                revision=1,
                price_pkr=Decimal(100 + bidder),
                estimated_pickup=load.pickup_start + timedelta(minutes=30),
                estimated_delivery=load.pickup_end + timedelta(hours=4),
                message="Fictional price for testing only",
                status="submitted",
            )
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fictional", action="store_true", required=True)
    parser.parse_args()
    engine = owner_engine()
    if engine.url.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Demo seeding is restricted to a local PostgreSQL server")
    with Session(engine) as db, db.begin():
        inserted = seed(db)
    print(
        "Inserted fictional demo data."
        if inserted
        else "Demo already present. No changes."
    )
