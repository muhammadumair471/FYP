"""Separate public listing visibility from vehicle eligibility for offers."""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade():
    # Keep freight(uuid) vehicle-aware for quote writes and return matching.
    op.execute("""
    CREATE FUNCTION dispatch_auth.browse_freight(carrier uuid)
    RETURNS TABLE(
        id uuid, pickup_id uuid, destination_id uuid, pickup_date date,
        pickup_start timestamptz, pickup_end timestamptz, goods_category text,
        weight_kg numeric, category_id uuid, dimensions_cm jsonb,
        pickup_area jsonb, destination_area jsonb, created_at timestamptz
    )
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
        SELECT l.id, l.pickup_id, l.destination_id, l.pickup_date,
               l.pickup_start, l.pickup_end, l.goods_category, l.weight_kg,
               l.category_id, l.dimensions_cm,
               CASE WHEN l.pickup_id IS NULL THEN jsonb_build_object(
                   'lat', round((l.pickup_coordinates->>'lat')::numeric, 1),
                   'lon', round((l.pickup_coordinates->>'lon')::numeric, 1)) END,
               CASE WHEN l.destination_id IS NULL THEN jsonb_build_object(
                   'lat', round((l.destination_coordinates->>'lat')::numeric, 1),
                   'lon', round((l.destination_coordinates->>'lon')::numeric, 1)) END,
               l.created_at
        FROM dispatch.loads l
        JOIN dispatch.carriers c ON c.id=carrier
        JOIN dispatch.vehicle_categories cat ON cat.id=l.category_id AND cat.status='active'
        JOIN dispatch.users u ON u.id=l.customer_id AND u.status='active' AND u.deleted_at IS NULL
        WHERE dispatch_auth.can_represent(carrier)
          AND NOT l.legacy_record AND l.status='open' AND l.pickup_end>now()
          AND NOT EXISTS (SELECT FROM dispatch.bookings b WHERE b.load_id=l.id)
          AND l.customer_id<>dispatch.actor()
          AND NOT EXISTS (
              SELECT FROM dispatch.company_members m
              WHERE m.company_id=c.company_id AND m.user_id=l.customer_id AND m.status='active'
          )
    $$;
    REVOKE EXECUTE ON FUNCTION dispatch_auth.browse_freight(uuid) FROM PUBLIC;
    """)


def downgrade():
    op.execute("DROP FUNCTION dispatch_auth.browse_freight(uuid)")
