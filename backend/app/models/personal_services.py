from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import SLOT, Record


class PersonalService(Record, Base):
    __tablename__ = "personal_services"
    __table_args__ = (
        sa.CheckConstraint(
            "status IN ('scheduled', 'in_transit', 'delivered', 'cancelled')",
            name="ck_personal_services_status",
        ),
        sa.ForeignKeyConstraint(
            ["booking_id", "carrier_id"],
            ["dispatch.bookings.id", "dispatch.bookings.carrier_id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id", "carrier_id"],
            ["dispatch.carriers.user_id", "dispatch.carriers.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id", "vehicle_id"],
            ["dispatch.personal_vehicles.user_id", "dispatch.personal_vehicles.id"],
        ),
        ExcludeConstraint(
            ("vehicle_id", "="),
            ("window_", "&&"),
            using="gist",
            where=sa.text("status IN ('scheduled','in_transit')"),
            name="ex_personal_services_vehicle_id",
        ),
        sa.Index("personal_services_i1", "user_id", "status"),
    )

    booking_id: Mapped[UUID] = mapped_column(unique=True)
    carrier_id: Mapped[UUID] = mapped_column()
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    vehicle_id: Mapped[UUID] = mapped_column()
    window_: Mapped[Range[datetime]] = mapped_column(SLOT)
    status: Mapped[str] = mapped_column(sa.Text)

    user = relationship("User", foreign_keys=[user_id])
    booking = relationship(
        "Booking",
        foreign_keys="[PersonalService.booking_id, PersonalService.carrier_id]",
        viewonly=True,
    )
    carrier = relationship(
        "Carrier",
        foreign_keys="[PersonalService.user_id, PersonalService.carrier_id]",
        viewonly=True,
    )
    vehicle = relationship(
        "PersonalVehicle",
        foreign_keys="[PersonalService.user_id, PersonalService.vehicle_id]",
        viewonly=True,
    )
