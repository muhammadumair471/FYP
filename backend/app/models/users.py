from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.common import Record


class User(Record, Base):
    __tablename__ = "users"
    __table_args__ = (
        sa.CheckConstraint(
            "email = lower(btrim(email)) AND email <> ''", name="ck_users_email"
        ),
        sa.CheckConstraint("btrim(full_name) <> ''", name="ck_users_full_name"),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'disabled')", name="ck_users_status"
        ),
    )

    email: Mapped[str] = mapped_column(sa.Text, unique=True)
    full_name: Mapped[str] = mapped_column(sa.Text)
    phone: Mapped[str | None] = mapped_column(sa.Text)
    password_hash: Mapped[str] = mapped_column(sa.Text)
    status: Mapped[str] = mapped_column(sa.Text)
    deleted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    roles = relationship("UserRole", foreign_keys="[UserRole.user_id]", viewonly=True)
    memberships = relationship(
        "CompanyMember", foreign_keys="[CompanyMember.user_id]", viewonly=True
    )
    loads = relationship("Load", foreign_keys="[Load.customer_id]", viewonly=True)
    personal_vehicles = relationship(
        "PersonalVehicle", foreign_keys="[PersonalVehicle.user_id]", viewonly=True
    )
