from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import MONEY_PKR, Record


class Booking(Record, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        sa.CheckConstraint(
            "payment_mode='offline_direct'", name="ck_bookings_payment_mode"
        ),
        sa.CheckConstraint("agreed_pkr > 0", name="ck_bookings_agreed_pkr"),
        sa.CheckConstraint("jsonb_typeof(terms)='object'", name="ck_bookings_terms"),
        sa.CheckConstraint(
            "status IN ('confirmed', 'scheduled', 'in_transit', 'delivered', 'cancelled')",
            name="ck_bookings_status",
        ),
        sa.ForeignKeyConstraint(
            ["load_id", "customer_id"],
            ["dispatch.loads.id", "dispatch.loads.customer_id"],
        ),
        sa.ForeignKeyConstraint(
            ["load_id", "offer_id", "carrier_id", "agreed_pkr"],
            [
                "dispatch.offers.load_id",
                "dispatch.offers.id",
                "dispatch.offers.carrier_id",
                "dispatch.offers.price_pkr",
            ],
        ),
        sa.UniqueConstraint("id", "carrier_id"),
        sa.Index("bookings_i1", "customer_id", "status"),
        sa.Index("bookings_i2", "carrier_id", "status"),
    )

    load_id: Mapped[UUID] = mapped_column(unique=True)
    customer_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    offer_id: Mapped[UUID] = mapped_column(unique=True)
    carrier_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.carriers.id"))
    agreed_pkr: Mapped[Decimal] = mapped_column(MONEY_PKR)
    payment_mode: Mapped[str] = mapped_column(
        sa.Text, server_default=sa.text("'offline_direct'")
    )
    terms: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(sa.Text)

    customer = relationship("User", foreign_keys=[customer_id])
    carrier = relationship("Carrier", foreign_keys=[carrier_id])
    load = relationship(
        "Load", foreign_keys="[Booking.load_id, Booking.customer_id]", viewonly=True
    )
    offer = relationship(
        "Offer",
        foreign_keys="[Booking.load_id, Booking.offer_id, Booking.carrier_id, Booking.agreed_pkr]",
        viewonly=True,
    )
    events = relationship(
        "BookingEvent", foreign_keys="[BookingEvent.booking_id]", viewonly=True
    )
