from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import MONEY_PKR, Record


class Load(Record, Base):
    __tablename__ = "loads"
    __table_args__ = (
        sa.CheckConstraint("btrim(goods_type) <> ''", name="ck_loads_goods_type"),
        sa.CheckConstraint(
            "weight_kg > 0 AND weight_kg < 'Infinity'", name="ck_loads_weight_kg"
        ),
        sa.CheckConstraint("budget_pkr > 0", name="ck_loads_budget_pkr"),
        sa.CheckConstraint(
            "status IN ('draft', 'open', 'expired', 'cancelled', 'booked')",
            name="ck_loads_status",
        ),
        sa.CheckConstraint(
            "legacy_record OR status IN ('draft','cancelled') OR (num_nulls(pickup_date,pickup_start,pickup_end,goods_type,goods_category,weight_kg,category_id)=0 AND ((pickup_id IS NOT NULL AND pickup_address IS NOT NULL) OR pickup_coordinates IS NOT NULL) AND ((destination_id IS NOT NULL AND destination_address IS NOT NULL) OR destination_coordinates IS NOT NULL))",
            name="ck_loads_consistency",
        ),
        sa.CheckConstraint(
            "pickup_start < pickup_end AND pickup_date=(pickup_start AT TIME ZONE 'Asia/Karachi')::date",
            name="ck_loads_window",
        ),
        sa.CheckConstraint(
            "goods_category IN ('general','food','agriculture','textiles','machinery','construction','furniture','electronics','other')",
            name="ck_loads_category",
        ),
        sa.CheckConstraint(
            "(pickup_coordinates IS NULL OR destination_coordinates IS NULL OR pickup_coordinates <> destination_coordinates) AND (pickup_id IS DISTINCT FROM destination_id OR pickup_id IS NULL OR lower(btrim(pickup_address)) <> lower(btrim(destination_address)))",
            name="ck_loads_stops",
        ),
        sa.UniqueConstraint("id", "customer_id"),
        sa.Index("loads_i1", "customer_id", "status", "created_at"),
        sa.Index(
            "loads_i2",
            "pickup_id",
            "destination_id",
            "category_id",
            "pickup_date",
            postgresql_where=sa.text("status='open'"),
        ),
        sa.Index("loads_i3", "pickup_date", postgresql_where=sa.text("status='open'")),
    )

    legacy_record: Mapped[bool] = mapped_column(server_default=sa.false())
    customer_id: Mapped[UUID] = mapped_column(sa.ForeignKey("dispatch.users.id"))
    pickup_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.locations.id")
    )
    destination_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.locations.id")
    )
    pickup_address: Mapped[str | None] = mapped_column(sa.String(300))
    destination_address: Mapped[str | None] = mapped_column(sa.String(300))
    pickup_coordinates: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    destination_coordinates: Mapped[dict | None] = mapped_column(
        JSONB(none_as_null=True)
    )
    dimensions_cm: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    pickup_start: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    pickup_end: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    goods_category: Mapped[str | None] = mapped_column(sa.Text)
    cancellation_reason: Mapped[str | None] = mapped_column(sa.String(500))
    pickup_date: Mapped[date | None] = mapped_column(sa.Date)
    goods_type: Mapped[str | None] = mapped_column(sa.Text)
    weight_kg: Mapped[Decimal | None] = mapped_column(sa.Numeric(12, 3))
    category_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("dispatch.vehicle_categories.id")
    )
    notes: Mapped[str | None] = mapped_column(sa.Text)
    budget_pkr: Mapped[Decimal | None] = mapped_column(MONEY_PKR)
    status: Mapped[str] = mapped_column(sa.Text)

    customer = relationship("User", foreign_keys=[customer_id])
    pickup = relationship("Location", foreign_keys=[pickup_id])
    destination = relationship("Location", foreign_keys=[destination_id])
    category = relationship("VehicleCategory", foreign_keys=[category_id])
    images = relationship(
        "LoadImage", foreign_keys="[LoadImage.load_id]", viewonly=True
    )
    offers = relationship("Offer", foreign_keys="[Offer.load_id]", viewonly=True)
    booking = relationship(
        "Booking",
        foreign_keys="[Booking.load_id,Booking.customer_id]",
        viewonly=True,
        uselist=False,
    )
