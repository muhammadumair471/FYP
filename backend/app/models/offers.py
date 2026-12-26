from datetime import datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import MONEY_PKR, Record


class Offer(Record, Base):
    __tablename__ = "offers"
    __table_args__ = (
        sa.CheckConstraint("revision > 0", name="ck_offers_revision"),
        sa.CheckConstraint("price_pkr > 0", name="ck_offers_price_pkr"),
        sa.CheckConstraint("currency='PKR'", name="ck_offers_currency"),
        sa.CheckConstraint(
            "num_nonnulls(estimated_pickup,estimated_delivery)=0 OR (num_nonnulls(estimated_pickup,estimated_delivery)=2 AND estimated_pickup < estimated_delivery)",
            name="ck_offers_estimates",
        ),
        sa.Index("offers_compare", "load_id", "price_pkr", "id"),
        sa.CheckConstraint(
            "status IN ('submitted', 'superseded', 'withdrawn', 'accepted', 'declined', 'expired', 'cancelled')",
            name="ck_offers_status",
        ),
        sa.UniqueConstraint("load_id", "carrier_id", "revision"),
        sa.UniqueConstraint("load_id", "id", "carrier_id", "price_pkr"),
        sa.Index(
            "offers_i1",
            "load_id",
            "carrier_id",
            unique=True,
            postgresql_where=sa.text("status='submitted'"),
        ),
        sa.Index(
            "offers_i2",
            "load_id",
            unique=True,
            postgresql_where=sa.text("status='accepted'"),
        ),
        sa.Index("offers_i3", "carrier_id", "status", "created_at"),
    )

    load_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.loads.id"))
    carrier_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.carriers.id"))
    submitted_by: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    revision: Mapped[int] = mapped_column()
    price_pkr: Mapped[Decimal] = mapped_column(MONEY_PKR)
    currency: Mapped[str] = mapped_column(sa.Text, server_default=sa.text("'PKR'"))
    estimated_pickup: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True)
    )
    estimated_delivery: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True)
    )
    message: Mapped[str | None] = mapped_column(sa.Text)
    status: Mapped[str] = mapped_column(sa.Text)

    load = relationship("Load", foreign_keys=[load_id])
    carrier = relationship("Carrier", foreign_keys=[carrier_id])
    submitted_by_user = relationship("User", foreign_keys=[submitted_by])
    booking = relationship(
        "Booking",
        foreign_keys="[Booking.load_id,Booking.offer_id,Booking.carrier_id,Booking.agreed_pkr]",
        viewonly=True,
        uselist=False,
    )
