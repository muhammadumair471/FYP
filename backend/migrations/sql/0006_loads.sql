ALTER TABLE dispatch.loads
 DROP CONSTRAINT ck_loads_rule, DROP CONSTRAINT ck_loads_consistency,
 ADD COLUMN legacy_record boolean NOT NULL DEFAULT true,
 ADD COLUMN pickup_address varchar(300), ADD COLUMN destination_address varchar(300),
 ADD COLUMN pickup_coordinates jsonb, ADD COLUMN destination_coordinates jsonb,
 ADD COLUMN pickup_start timestamptz, ADD COLUMN pickup_end timestamptz,
 ADD COLUMN goods_category text, ADD COLUMN dimensions_cm jsonb, ADD COLUMN cancellation_reason varchar(500);
-- Old shipments lack private stops and windows. Preserve them without manufacturing facts.
ALTER TABLE dispatch.loads ALTER COLUMN legacy_record SET DEFAULT false;
ALTER TABLE dispatch.loads ADD CONSTRAINT ck_loads_consistency CHECK (legacy_record OR status IN ('draft','cancelled') OR (num_nulls(pickup_date,pickup_start,pickup_end,goods_type,goods_category,weight_kg,category_id)=0 AND ((pickup_id IS NOT NULL AND pickup_address IS NOT NULL) OR pickup_coordinates IS NOT NULL) AND ((destination_id IS NOT NULL AND destination_address IS NOT NULL) OR destination_coordinates IS NOT NULL)));
ALTER TABLE dispatch.loads ADD CONSTRAINT ck_loads_window CHECK (pickup_start < pickup_end AND pickup_date=(pickup_start AT TIME ZONE 'Asia/Karachi')::date);
ALTER TABLE dispatch.loads ADD CONSTRAINT ck_loads_category CHECK (goods_category IN ('general','food','agriculture','textiles','machinery','construction','furniture','electronics','other'));
ALTER TABLE dispatch.loads ADD CONSTRAINT ck_loads_stops CHECK ((pickup_coordinates IS NULL OR destination_coordinates IS NULL OR pickup_coordinates <> destination_coordinates) AND (pickup_id IS DISTINCT FROM destination_id OR pickup_id IS NULL OR lower(btrim(pickup_address)) <> lower(btrim(destination_address))));
ALTER TABLE dispatch.load_images ADD COLUMN content bytea;

CREATE FUNCTION dispatch_auth.load_customer() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM dispatch.users u JOIN dispatch.user_roles r ON r.user_id=u.id
 WHERE u.id=dispatch.actor() AND r.role='customer' AND r.revoked_at IS NULL AND u.status='active' AND u.deleted_at IS NULL)
$$;
ALTER TABLE dispatch.loads ENABLE ROW LEVEL SECURITY;
ALTER TABLE dispatch.loads FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON dispatch.loads TO CURRENT_USER USING(true) WITH CHECK(true);
CREATE POLICY customer_loads ON dispatch.loads USING(customer_id=dispatch.actor() AND dispatch_auth.load_customer())
 WITH CHECK(customer_id=dispatch.actor() AND dispatch_auth.load_customer());
ALTER TABLE dispatch.load_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE dispatch.load_images FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON dispatch.load_images TO CURRENT_USER USING(true) WITH CHECK(true);
CREATE POLICY customer_photos ON dispatch.load_images USING(
 EXISTS(SELECT FROM dispatch.loads l WHERE l.id=load_id AND l.customer_id=dispatch.actor()))
 WITH CHECK(EXISTS(SELECT FROM dispatch.loads l WHERE l.id=load_id AND l.customer_id=dispatch.actor() AND l.status='draft'));

CREATE FUNCTION dispatch_auth.load_event(lid uuid, event text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF NOT EXISTS (SELECT FROM dispatch.loads WHERE id=lid AND customer_id=dispatch.actor())
 THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 IF event='cancel' THEN
   IF EXISTS(SELECT FROM dispatch.bookings WHERE load_id=lid) THEN RAISE EXCEPTION 'Booked' USING ERRCODE='P0409'; END IF;
   UPDATE dispatch.offers SET status='cancelled' WHERE load_id=lid AND status='submitted';
 ELSIF event='edit' AND EXISTS(SELECT FROM dispatch.offers WHERE load_id=lid)
 THEN RAISE EXCEPTION 'Bid history' USING ERRCODE='P0409';
 END IF;
 INSERT INTO dispatch.outbox_events(event_type,resource_id,status) VALUES ('load.'||event,lid,'pending');
END $$;

CREATE FUNCTION dispatch_auth.can_represent(carrier uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM dispatch.carriers c
 JOIN dispatch.users u ON u.id=dispatch.actor() AND u.status='active' AND u.deleted_at IS NULL
 JOIN dispatch.user_roles r ON r.user_id=u.id AND r.role='transporter' AND r.revoked_at IS NULL
 WHERE c.id=carrier AND c.status='active' AND (c.user_id=u.id OR EXISTS(
 SELECT FROM dispatch.company_members m JOIN dispatch.companies f ON f.id=m.company_id
 WHERE m.company_id=c.company_id AND m.user_id=u.id AND m.status='active' AND m.can_bid
 AND f.status='active' AND f.deleted_at IS NULL)))
$$;

-- Explicit public projection. Text entered by the customer and images remain private.
CREATE FUNCTION dispatch_auth.freight(carrier uuid)
RETURNS TABLE(id uuid,pickup_id uuid,destination_id uuid,pickup_date date,pickup_start timestamptz,
 pickup_end timestamptz,goods_category text,weight_kg numeric,category_id uuid,dimensions_cm jsonb,
 pickup_area jsonb,destination_area jsonb,created_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT l.id,l.pickup_id,l.destination_id,l.pickup_date,l.pickup_start,l.pickup_end,l.goods_category,
 l.weight_kg,l.category_id,l.dimensions_cm,
 CASE WHEN l.pickup_id IS NULL THEN jsonb_build_object(
 'lat',round((l.pickup_coordinates->>'lat')::numeric,1),'lon',round((l.pickup_coordinates->>'lon')::numeric,1)) END,
 CASE WHEN l.destination_id IS NULL THEN jsonb_build_object(
 'lat',round((l.destination_coordinates->>'lat')::numeric,1),'lon',round((l.destination_coordinates->>'lon')::numeric,1)) END,
 l.created_at
 FROM dispatch.loads l JOIN dispatch.carriers c ON c.id=carrier
 JOIN dispatch.vehicle_categories cat ON cat.id=l.category_id AND cat.status='active'
 JOIN dispatch.users u ON u.id=l.customer_id AND u.status='active' AND u.deleted_at IS NULL
 WHERE dispatch_auth.can_represent(carrier) AND NOT l.legacy_record AND l.status='open' AND l.pickup_end>now()
 AND l.customer_id<>dispatch.actor()
 AND NOT EXISTS(SELECT FROM dispatch.company_members m WHERE m.company_id=c.company_id AND m.user_id=l.customer_id AND m.status='active')
 AND (EXISTS(SELECT FROM dispatch.personal_vehicles v WHERE v.user_id=c.user_id AND v.deleted_at IS NULL
   AND v.status='available' AND v.category_id=l.category_id AND v.capacity_kg>=l.weight_kg AND v.available_dates @> l.pickup_date
   AND NOT EXISTS(SELECT FROM dispatch.personal_services s WHERE s.vehicle_id=v.id AND s.status IN ('scheduled','in_transit')
   AND s.window_ && tstzrange(l.pickup_start,l.pickup_end,'[)')))
 OR EXISTS(SELECT FROM dispatch.vehicles v WHERE v.company_id=c.company_id AND v.deleted_at IS NULL
   AND v.status='available' AND v.category_id=l.category_id AND v.capacity_kg>=l.weight_kg AND v.available_dates @> l.pickup_date
   AND NOT EXISTS(SELECT FROM dispatch.assignments a WHERE a.vehicle_id=v.id AND a.status IN ('reserved','acknowledged','working')
   AND a.window_ && tstzrange(l.pickup_start,l.pickup_end,'[)'))
   AND NOT EXISTS(SELECT FROM dispatch.resource_blocks b WHERE b.vehicle_id=v.id AND b.status='active'
   AND b.window_ && tstzrange(l.pickup_start,l.pickup_end,'[)'))))
$$;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA dispatch_auth FROM PUBLIC;
