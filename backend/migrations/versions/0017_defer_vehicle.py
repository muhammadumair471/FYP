"""Require vehicle eligibility at scheduling instead of quoting or approval."""

from pathlib import Path

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def definition(filename, name):
    # Replay only the immutable function definitions, preserving existing grants.
    sql = (Path(__file__).parents[1] / "sql" / filename).read_text(encoding="utf8")
    start = sql.index("CREATE FUNCTION dispatch_auth." + name + "(")
    end = sql.index("END $$;", start) + len("END $$;")
    return sql[start:end].replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)


def install(defer):
    quote = definition("0007_offers.sql", "write_offer")
    accept = definition("0008_bookings.sql", "accept_offer")
    if defer:
        start = quote.index("    -- Reuse discovery eligibility")
        end = quote.index("    THEN RAISE EXCEPTION 'Carrier unavailable'", start)
        quote = (
            quote[:start]
            + "    IF NOT EXISTS(SELECT FROM dispatch_auth.browse_freight(carrier) f WHERE f.id=shipment)\n"
            + quote[end:]
        )
        start = accept.index(" -- A quote specifies a carrier")
        end = accept.index("o.estimated_pickup<=clock_timestamp()", start)
        accept = (
            accept[:start].replace(" pickup_slot tstzrange;", "")
            + " IF "
            + accept[end:]
        )
    op.execute(quote)
    op.execute(accept)


def upgrade():
    install(True)


def downgrade():
    install(False)
