from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.common import Record


class Location(Record, Base):
    __tablename__ = "locations"
    __table_args__ = (
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_locations_latitude"),
        sa.CheckConstraint(
            "longitude BETWEEN -180 AND 180", name="ck_locations_longitude"
        ),
        sa.CheckConstraint(
            "status IN ('active', 'retired')", name="ck_locations_status"
        ),
        sa.UniqueConstraint("province", "city"),
        sa.CheckConstraint(
            "(latitude IS NULL)=(longitude IS NULL)", name="ck_locations_rule"
        ),
        sa.Index("locations_i1", "city"),
    )

    province: Mapped[str] = mapped_column(sa.Text)
    city: Mapped[str] = mapped_column(sa.Text)
    latitude: Mapped[Decimal | None] = mapped_column(sa.Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(sa.Numeric(9, 6))
    status: Mapped[str] = mapped_column(sa.Text)
