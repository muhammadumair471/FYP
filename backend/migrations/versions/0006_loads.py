"""Customer shipments and limited marketplace projection."""

from pathlib import Path

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        (Path(__file__).parents[1] / "sql" / "0006_loads.sql").read_text(
            encoding="utf8"
        )
    )


def downgrade():
    op.execute("""
    LOCK TABLE dispatch.loads,dispatch.load_images IN ACCESS EXCLUSIVE MODE;
    DO $guard$ DECLARE grantee_name text;
    BEGIN
     IF EXISTS(SELECT FROM dispatch.loads WHERE num_nonnulls(pickup_start,pickup_end,goods_category,dimensions_cm,
      pickup_address,destination_address,pickup_coordinates,destination_coordinates,cancellation_reason)>0)
      OR EXISTS(SELECT FROM dispatch.load_images WHERE content IS NOT NULL)
     THEN RAISE EXCEPTION 'Refusing to drop shipment details'; END IF;
     FOR grantee_name IN SELECT DISTINCT grantee FROM information_schema.role_table_grants
      WHERE table_schema='dispatch' AND table_name IN ('loads','load_images') AND grantee<>current_user
      AND grantee IN (SELECT grantee FROM information_schema.routine_privileges WHERE routine_schema='dispatch_auth' AND routine_name='load_customer')
     LOOP
      EXECUTE format('REVOKE SELECT,INSERT,UPDATE ON dispatch.loads FROM %I',grantee_name);
      EXECUTE format('REVOKE SELECT,INSERT,DELETE ON dispatch.load_images FROM %I',grantee_name);
     END LOOP;
    END $guard$;
    DROP FUNCTION dispatch_auth.freight(uuid), dispatch_auth.can_represent(uuid), dispatch_auth.load_event(uuid,text);
    DROP POLICY customer_photos ON dispatch.load_images;
    DROP POLICY migration_admin ON dispatch.load_images;
    DROP POLICY customer_loads ON dispatch.loads;
    DROP POLICY migration_admin ON dispatch.loads;
    DROP FUNCTION dispatch_auth.load_customer();
    ALTER TABLE dispatch.load_images NO FORCE ROW LEVEL SECURITY;
    ALTER TABLE dispatch.load_images DISABLE ROW LEVEL SECURITY;
    ALTER TABLE dispatch.loads NO FORCE ROW LEVEL SECURITY;
    ALTER TABLE dispatch.loads DISABLE ROW LEVEL SECURITY;
    ALTER TABLE dispatch.load_images DROP COLUMN content;
    ALTER TABLE dispatch.loads DROP CONSTRAINT ck_loads_consistency,
     DROP COLUMN pickup_start,DROP COLUMN pickup_end,DROP COLUMN pickup_address,DROP COLUMN destination_address,
     DROP COLUMN pickup_coordinates,DROP COLUMN destination_coordinates,DROP COLUMN dimensions_cm,
     DROP COLUMN legacy_record,DROP COLUMN goods_category,DROP COLUMN cancellation_reason,
     ADD CONSTRAINT ck_loads_rule CHECK(pickup_id<>destination_id),
     ADD CONSTRAINT ck_loads_consistency CHECK(status IN ('draft','cancelled') OR num_nulls(pickup_id,destination_id,pickup_date,goods_type,weight_kg,category_id)=0);
    """)
