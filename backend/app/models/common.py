"""Shared UUID, timestamp and PostgreSQL domain types for dispatch rows."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Numeric, func
from sqlalchemy.dialects.postgresql import DOMAIN, TSTZRANGE
from sqlalchemy.orm import Mapped, mapped_column

MONEY_PKR = DOMAIN(
    "money_pkr",
    Numeric(16, 2),
    schema="dispatch",
    create_type=False,
    check="VALUE >= 0 AND VALUE < 'Infinity'",
)


class SlotDomain(DOMAIN):
    """Keep the domain in DDL and use the driver's timestamp range codec."""

    def bind_processor(self, dialect):
        return dialect.type_descriptor(self.data_type).bind_processor(dialect)

    def result_processor(self, dialect, coltype):
        return dialect.type_descriptor(self.data_type).result_processor(
            dialect, coltype
        )


SLOT = SlotDomain(
    "slot",
    TSTZRANGE(),
    schema="dispatch",
    create_type=False,
    check="NOT isempty(VALUE) AND lower_inc(VALUE) AND NOT upper_inc(VALUE) "
    "AND NOT lower_inf(VALUE) AND NOT upper_inf(VALUE) "
    "AND isfinite(lower(VALUE)) AND isfinite(upper(VALUE))",
)


class Record:
    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=func.gen_random_uuid()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
