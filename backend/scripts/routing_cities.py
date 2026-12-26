"""Fill missing public coordinates. Preserve custom coordinates and retired rows."""

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert

from app.models import Location
from app.routing.pakistan import CITIES
from scripts.database import owner_engine


def populate(db):
    for province, city, lat, lon in CITIES:
        row = insert(Location).values(
            province=province, city=city, status="active", latitude=lat, longitude=lon
        )
        db.execute(
            row.on_conflict_do_update(
                index_elements=[Location.province, Location.city],
                set_={"latitude": lat, "longitude": lon, "updated_at": func.now()},
                where=(
                    Location.latitude.is_(None)
                    & Location.longitude.is_(None)
                    & (Location.status == "active")
                ),
            )
        )


if __name__ == "__main__":
    engine = owner_engine()
    if engine.url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError("Local development database required")
    with engine.begin() as db:
        populate(db)
    print("Pakistan city setup completed.")
