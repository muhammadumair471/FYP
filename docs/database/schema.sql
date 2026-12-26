-- Dispatch AI design baseline. Run once in an empty PostgreSQL 15+ database.
BEGIN;
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE SCHEMA dispatch;
REVOKE ALL ON SCHEMA dispatch FROM PUBLIC;
SET LOCAL search_path = dispatch, pg_catalog, public;

CREATE DOMAIN money_pkr AS numeric(16,2)
  CHECK (VALUE >= 0 AND VALUE < 'Infinity');
CREATE DOMAIN slot AS tstzrange CHECK (
  NOT isempty(VALUE) AND lower_inc(VALUE) AND NOT upper_inc(VALUE)
  AND NOT lower_inf(VALUE) AND NOT upper_inf(VALUE)
  AND isfinite(lower(VALUE)) AND isfinite(upper(VALUE))
);

CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  email text NOT NULL UNIQUE CHECK (email = lower(btrim(email)) AND email <> ''),
  full_name text NOT NULL CHECK (btrim(full_name) <> ''),
  phone text,
  password_hash text NOT NULL,
  status text NOT NULL CHECK (status IN ('active', 'suspended', 'disabled')),
  deleted_at timestamptz
);


CREATE TABLE user_roles (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL REFERENCES users(id),
  role text NOT NULL CHECK (role IN ('customer', 'transporter', 'admin')),
  granted_by uuid REFERENCES users(id),
  revoked_at timestamptz
);
CREATE UNIQUE INDEX user_roles_i1 ON user_roles (user_id,role) WHERE revoked_at IS NULL;

CREATE TABLE sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL REFERENCES users(id),
  refresh_digest text NOT NULL UNIQUE,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  CHECK (expires_at > created_at)
);
CREATE INDEX sessions_i1 ON sessions (user_id,expires_at);

CREATE TABLE companies (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  name text NOT NULL CHECK (btrim(name) <> ''),
  created_by uuid NOT NULL REFERENCES users(id),
  status text NOT NULL CHECK (status IN ('active', 'suspended', 'retired')),
  deleted_at timestamptz
);
CREATE INDEX companies_i1 ON companies (created_by);

CREATE TABLE company_members (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  user_id uuid NOT NULL REFERENCES users(id),
  is_owner boolean NOT NULL DEFAULT false,
  is_dispatcher boolean NOT NULL DEFAULT false,
  is_driver boolean NOT NULL DEFAULT false,
  can_bid boolean NOT NULL DEFAULT false,
  status text NOT NULL CHECK (status IN ('invited', 'active', 'revoked')),
  UNIQUE (company_id,id),
  CHECK (is_owner OR is_dispatcher OR is_driver OR can_bid),
  UNIQUE (company_id,user_id)
);
CREATE INDEX company_members_i1 ON company_members (user_id,status);

CREATE TABLE carriers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid REFERENCES users(id) UNIQUE,
  company_id uuid REFERENCES companies(id) UNIQUE,
  status text NOT NULL CHECK (status IN ('active', 'suspended', 'retired')),
  CHECK (num_nonnulls(user_id,company_id)=1),
  UNIQUE (company_id,id),
  UNIQUE (user_id,id)
);


CREATE TABLE vehicle_categories (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  label text NOT NULL UNIQUE CHECK (btrim(label) <> ''),
  status text NOT NULL CHECK (status IN ('active', 'retired'))
);


CREATE TABLE locations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  province text NOT NULL,
  city text NOT NULL,
  latitude numeric(9,6) CHECK (latitude BETWEEN -90 AND 90),
  longitude numeric(9,6) CHECK (longitude BETWEEN -180 AND 180),
  status text NOT NULL CHECK (status IN ('active', 'retired')),
  UNIQUE (province,city),
  CHECK ((latitude IS NULL)=(longitude IS NULL))
);
CREATE INDEX locations_i1 ON locations (city);

CREATE TABLE personal_vehicles (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid NOT NULL REFERENCES users(id),
  category_id uuid NOT NULL REFERENCES vehicle_categories(id),
  registration text NOT NULL,
  capacity_kg numeric(12,3) NOT NULL CHECK (capacity_kg > 0 AND capacity_kg < 'Infinity'),
  city_id uuid NOT NULL REFERENCES locations(id),
  available_dates daterange NOT NULL CHECK (NOT isempty(available_dates)),
  status text NOT NULL CHECK (status IN ('available', 'unavailable', 'retired')),
  deleted_at timestamptz,
  UNIQUE (user_id,id)
);
CREATE UNIQUE INDEX personal_vehicles_i1 ON personal_vehicles (user_id,registration) WHERE deleted_at IS NULL;
CREATE INDEX personal_vehicles_i2 ON personal_vehicles (user_id,category_id,status,capacity_kg);

CREATE TABLE vehicles (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  category_id uuid NOT NULL REFERENCES vehicle_categories(id),
  registration text NOT NULL CHECK (btrim(registration) <> ''),
  capacity_kg numeric(12,3) NOT NULL CHECK (capacity_kg > 0 AND capacity_kg < 'Infinity'),
  city_id uuid NOT NULL REFERENCES locations(id),
  available_dates daterange NOT NULL CHECK (NOT isempty(available_dates)),
  status text NOT NULL CHECK (status IN ('available', 'unavailable', 'maintenance', 'retired')),
  deleted_at timestamptz,
  UNIQUE (company_id,id)
);
CREATE UNIQUE INDEX vehicles_i1 ON vehicles (company_id,registration) WHERE deleted_at IS NULL;
CREATE INDEX vehicles_i2 ON vehicles (company_id,category_id,status,capacity_kg);

CREATE TABLE drivers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  user_id uuid NOT NULL,
  license_number text NOT NULL,
  status text NOT NULL CHECK (status IN ('available', 'off_duty', 'suspended', 'retired')),
  deleted_at timestamptz,
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,user_id) REFERENCES company_members(company_id,user_id),
  UNIQUE (company_id,user_id)
);
CREATE UNIQUE INDEX drivers_i1 ON drivers (company_id,license_number) WHERE deleted_at IS NULL;
CREATE INDEX drivers_i2 ON drivers (company_id,status);

CREATE TABLE vehicle_documents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  vehicle_id uuid NOT NULL,
  kind text NOT NULL,
  object_key text NOT NULL UNIQUE,
  media_type text NOT NULL,
  size_bytes bigint NOT NULL CHECK (size_bytes > 0),
  expires_on date,
  status text NOT NULL CHECK (status IN ('pending', 'ready', 'rejected', 'retired')),
  deleted_at timestamptz,
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,vehicle_id) REFERENCES vehicles(company_id,id)
);
CREATE INDEX vehicle_documents_i1 ON vehicle_documents (company_id,vehicle_id,status);

CREATE TABLE driver_documents (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  driver_id uuid NOT NULL,
  kind text NOT NULL,
  object_key text NOT NULL UNIQUE,
  media_type text NOT NULL,
  size_bytes bigint NOT NULL CHECK (size_bytes > 0),
  expires_on date,
  status text NOT NULL CHECK (status IN ('pending', 'ready', 'rejected', 'retired')),
  deleted_at timestamptz,
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,driver_id) REFERENCES drivers(company_id,id)
);
CREATE INDEX driver_documents_i1 ON driver_documents (company_id,driver_id,status);

CREATE TABLE resource_blocks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  vehicle_id uuid,
  driver_id uuid,
  window_ slot NOT NULL,
  reason text NOT NULL,
  status text NOT NULL CHECK (status IN ('active', 'cancelled')),
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,vehicle_id) REFERENCES vehicles(company_id,id),
  FOREIGN KEY (company_id,driver_id) REFERENCES drivers(company_id,id),
  CHECK (num_nonnulls(vehicle_id,driver_id)=1)
);
CREATE INDEX resource_blocks_i1 ON resource_blocks (company_id,vehicle_id,status);
CREATE INDEX resource_blocks_i2 ON resource_blocks (company_id,driver_id,status);

CREATE TABLE loads (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  customer_id uuid NOT NULL REFERENCES users(id),
  pickup_id uuid REFERENCES locations(id),
  destination_id uuid REFERENCES locations(id),
  pickup_date date,
  goods_type text CHECK (btrim(goods_type) <> ''),
  weight_kg numeric(12,3) CHECK (weight_kg > 0 AND weight_kg < 'Infinity'),
  category_id uuid REFERENCES vehicle_categories(id),
  notes text,
  budget_pkr money_pkr CHECK (budget_pkr > 0),
  status text NOT NULL CHECK (status IN ('draft', 'open', 'expired', 'cancelled', 'booked')),
  CHECK (pickup_id <> destination_id),
  CHECK (status IN ('draft','cancelled') OR num_nulls(pickup_id,destination_id,pickup_date,goods_type,weight_kg,category_id)=0),
  UNIQUE (id,customer_id)
);
CREATE INDEX loads_i1 ON loads (customer_id,status,created_at);
CREATE INDEX loads_i2 ON loads (pickup_id,destination_id,category_id,pickup_date) WHERE status='open';
CREATE INDEX loads_i3 ON loads (pickup_date) WHERE status='open';

CREATE TABLE load_images (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  load_id uuid NOT NULL REFERENCES loads(id),
  position smallint NOT NULL CHECK (position BETWEEN 1 AND 5),
  object_key text NOT NULL UNIQUE,
  mime_type text NOT NULL CHECK (mime_type IN ('image/jpeg','image/png')),
  size_bytes integer NOT NULL CHECK (size_bytes BETWEEN 1 AND 5000000),
  status text NOT NULL CHECK (status IN ('pending', 'ready', 'failed')),
  UNIQUE (load_id,position)
);


CREATE TABLE offers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  load_id uuid NOT NULL REFERENCES loads(id),
  carrier_id uuid NOT NULL REFERENCES carriers(id),
  submitted_by uuid NOT NULL REFERENCES users(id),
  revision integer NOT NULL CHECK (revision > 0),
  price_pkr money_pkr NOT NULL CHECK (price_pkr > 0),
  message text,
  status text NOT NULL CHECK (status IN ('submitted', 'superseded', 'withdrawn', 'accepted', 'declined', 'expired', 'cancelled')),
  UNIQUE (load_id,carrier_id,revision),
  UNIQUE (load_id,id,carrier_id,price_pkr)
);
CREATE UNIQUE INDEX offers_i1 ON offers (load_id,carrier_id) WHERE status='submitted';
CREATE UNIQUE INDEX offers_i2 ON offers (load_id) WHERE status='accepted';
CREATE INDEX offers_i3 ON offers (carrier_id,status,created_at);

CREATE TABLE bookings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  load_id uuid NOT NULL UNIQUE,
  customer_id uuid NOT NULL REFERENCES users(id),
  offer_id uuid NOT NULL UNIQUE,
  carrier_id uuid NOT NULL REFERENCES carriers(id),
  agreed_pkr money_pkr NOT NULL CHECK (agreed_pkr > 0),
  terms jsonb NOT NULL CHECK (jsonb_typeof(terms)='object'),
  status text NOT NULL CHECK (status IN ('confirmed', 'scheduled', 'in_transit', 'delivered', 'cancelled')),
  FOREIGN KEY (load_id,customer_id) REFERENCES loads(id,customer_id),
  FOREIGN KEY (load_id,offer_id,carrier_id,agreed_pkr) REFERENCES offers(load_id,id,carrier_id,price_pkr),
  UNIQUE (id,carrier_id)
);
CREATE INDEX bookings_i1 ON bookings (customer_id,status);
CREATE INDEX bookings_i2 ON bookings (carrier_id,status);

CREATE TABLE booking_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  booking_id uuid NOT NULL REFERENCES bookings(id),
  seq integer NOT NULL CHECK (seq > 0),
  actor_id uuid NOT NULL REFERENCES users(id),
  party text NOT NULL CHECK (party IN ('customer', 'carrier', 'system')),
  track text NOT NULL CHECK (track IN ('arrangement', 'cancellation', 'progress')),
  event text NOT NULL CHECK (event IN ('proposed', 'agreed', 'rejected', 'requested', 'approved', 'scheduled', 'picked_up', 'in_transit', 'delayed', 'delivered')),
  summary text,
  CHECK ((track='arrangement' AND event IN ('proposed','agreed','rejected')) OR (track='cancellation' AND event IN ('requested','approved','rejected')) OR (track='progress' AND event IN ('scheduled','picked_up','in_transit','delayed','delivered'))),
  UNIQUE (booking_id,seq)
);
CREATE INDEX booking_events_i1 ON booking_events (booking_id,track,seq);

CREATE TABLE personal_services (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  booking_id uuid NOT NULL UNIQUE,
  carrier_id uuid NOT NULL,
  user_id uuid NOT NULL REFERENCES users(id),
  vehicle_id uuid NOT NULL,
  window_ slot NOT NULL,
  status text NOT NULL CHECK (status IN ('scheduled', 'in_transit', 'delivered', 'cancelled')),
  FOREIGN KEY (booking_id,carrier_id) REFERENCES bookings(id,carrier_id),
  FOREIGN KEY (user_id,carrier_id) REFERENCES carriers(user_id,id),
  FOREIGN KEY (user_id,vehicle_id) REFERENCES personal_vehicles(user_id,id),
  EXCLUDE USING gist (vehicle_id WITH =,window_ WITH &&) WHERE (status IN ('scheduled','in_transit'))
);
CREATE INDEX personal_services_i1 ON personal_services (user_id,status);

CREATE TABLE reviews (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  booking_id uuid NOT NULL REFERENCES bookings(id),
  author_id uuid NOT NULL REFERENCES users(id),
  side text NOT NULL CHECK (side IN ('customer', 'carrier')),
  stars smallint NOT NULL CHECK (stars BETWEEN 1 AND 5),
  comment text,
  status text NOT NULL CHECK (status IN ('pending', 'published', 'hidden')),
  UNIQUE (booking_id,side)
);
CREATE INDEX reviews_i1 ON reviews (author_id,created_at);

CREATE TABLE internal_jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  pickup_id uuid NOT NULL REFERENCES locations(id),
  destination_id uuid NOT NULL REFERENCES locations(id),
  category_id uuid NOT NULL REFERENCES vehicle_categories(id),
  weight_kg numeric(12,3) NOT NULL CHECK (weight_kg > 0 AND weight_kg < 'Infinity'),
  goods_type text NOT NULL,
  pickup_date date NOT NULL,
  revenue_pkr money_pkr,
  status text NOT NULL CHECK (status IN ('open', 'planned', 'completed', 'cancelled')),
  UNIQUE (company_id,id),
  CHECK (pickup_id <> destination_id)
);
CREATE INDEX internal_jobs_i1 ON internal_jobs (company_id,status,pickup_date);

CREATE TABLE trips (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  booking_id uuid UNIQUE,
  carrier_id uuid,
  internal_job_id uuid,
  window_ slot NOT NULL,
  status text NOT NULL CHECK (status IN ('planned', 'assigned', 'acknowledged', 'picked_up', 'in_transit', 'delivered', 'closed', 'cancelled')),
  actual_km numeric(12,3) CHECK (actual_km >= 0 AND actual_km < 'Infinity'),
  certified_by uuid,
  certified_at timestamptz,
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,internal_job_id) REFERENCES internal_jobs(company_id,id),
  CHECK ((booking_id IS NOT NULL)=(carrier_id IS NOT NULL) AND num_nonnulls(booking_id,internal_job_id)=1),
  FOREIGN KEY (company_id,carrier_id) REFERENCES carriers(company_id,id),
  FOREIGN KEY (booking_id,carrier_id) REFERENCES bookings(id,carrier_id),
  FOREIGN KEY (company_id,certified_by) REFERENCES company_members(company_id,user_id),
  CHECK ((certified_by IS NULL)=(certified_at IS NULL) AND (status <> 'closed' OR certified_at IS NOT NULL)),
  UNIQUE (company_id,internal_job_id)
);
CREATE INDEX trips_i1 ON trips (company_id,status,created_at);

CREATE TABLE assignments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  trip_id uuid NOT NULL,
  vehicle_id uuid NOT NULL,
  driver_id uuid NOT NULL,
  assigned_by uuid NOT NULL,
  window_ slot NOT NULL,
  status text NOT NULL CHECK (status IN ('reserved', 'acknowledged', 'working', 'released', 'completed', 'cancelled')),
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,trip_id) REFERENCES trips(company_id,id),
  FOREIGN KEY (company_id,vehicle_id) REFERENCES vehicles(company_id,id),
  FOREIGN KEY (company_id,driver_id) REFERENCES drivers(company_id,id),
  FOREIGN KEY (company_id,assigned_by) REFERENCES company_members(company_id,user_id),
  EXCLUDE USING gist (company_id WITH =,vehicle_id WITH =,window_ WITH &&) WHERE (status IN ('reserved','acknowledged','working')),
  EXCLUDE USING gist (company_id WITH =,driver_id WITH =,window_ WITH &&) WHERE (status IN ('reserved','acknowledged','working'))
);
CREATE UNIQUE INDEX assignments_i1 ON assignments (company_id,trip_id) WHERE status IN ('reserved','acknowledged','working');
CREATE INDEX assignments_i2 ON assignments (company_id,driver_id,status);
CREATE INDEX assignments_i3 ON assignments (company_id,trip_id);

CREATE TABLE trip_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  trip_id uuid NOT NULL,
  actor_id uuid NOT NULL,
  event text NOT NULL CHECK (event IN ('planned', 'assigned', 'acknowledged', 'picked_up', 'in_transit', 'delay', 'delivered', 'closed', 'reopened', 'cancelled')),
  occurred_at timestamptz NOT NULL,
  notes text,
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,trip_id) REFERENCES trips(company_id,id),
  FOREIGN KEY (company_id,actor_id) REFERENCES company_members(company_id,user_id)
);
CREATE INDEX trip_events_i1 ON trip_events (company_id,trip_id,occurred_at);

CREATE TABLE expenses (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  trip_id uuid NOT NULL,
  submitted_by uuid NOT NULL,
  kind text NOT NULL CHECK (kind IN ('fuel', 'driver', 'tolls', 'maintenance', 'handling', 'empty_return', 'other')),
  amount_pkr money_pkr NOT NULL CHECK (amount_pkr > 0),
  incurred_on date NOT NULL,
  status text NOT NULL CHECK (status IN ('pending', 'approved', 'rejected', 'superseded')),
  decided_by uuid,
  decision_reason text,
  replaces_id uuid,
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,trip_id) REFERENCES trips(company_id,id),
  FOREIGN KEY (company_id,submitted_by) REFERENCES company_members(company_id,user_id),
  FOREIGN KEY (company_id,decided_by) REFERENCES company_members(company_id,user_id),
  CHECK (status NOT IN ('approved','rejected') OR (decided_by IS NOT NULL AND decision_reason IS NOT NULL)),
  UNIQUE (company_id,trip_id,id),
  FOREIGN KEY (company_id,trip_id,replaces_id) REFERENCES expenses(company_id,trip_id,id),
  CHECK (replaces_id <> id),
  UNIQUE (company_id,replaces_id)
);
CREATE INDEX expenses_i1 ON expenses (company_id,trip_id,status);
CREATE INDEX expenses_i2 ON expenses (company_id,incurred_on);

CREATE TABLE planning_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  requested_by uuid NOT NULL,
  window_ slot NOT NULL,
  input_version text NOT NULL,
  settings jsonb NOT NULL CHECK (jsonb_typeof(settings)='object'),
  status text NOT NULL CHECK (status IN ('queued', 'running', 'ranked', 'optimal', 'feasible', 'infeasible', 'timed_out', 'failed')),
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,requested_by) REFERENCES company_members(company_id,user_id)
);
CREATE INDEX planning_runs_i1 ON planning_runs (company_id,status,created_at);

CREATE TABLE ai_recommendations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid NOT NULL REFERENCES companies(id),
  run_id uuid NOT NULL,
  trip_id uuid NOT NULL,
  vehicle_id uuid,
  driver_id uuid,
  score numeric(6,3) CHECK (score BETWEEN 0 AND 100),
  estimated_revenue_pkr money_pkr,
  estimated_cost_pkr money_pkr,
  evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence)='object'),
  status text NOT NULL CHECK (status IN ('candidate', 'recommended', 'excluded', 'unassigned')),
  UNIQUE (company_id,id),
  FOREIGN KEY (company_id,run_id) REFERENCES planning_runs(company_id,id),
  FOREIGN KEY (company_id,trip_id) REFERENCES trips(company_id,id),
  FOREIGN KEY (company_id,vehicle_id) REFERENCES vehicles(company_id,id),
  FOREIGN KEY (company_id,driver_id) REFERENCES drivers(company_id,id),
  CHECK (status NOT IN ('candidate','recommended') OR num_nulls(vehicle_id,driver_id,score)=0)
);
CREATE UNIQUE INDEX ai_recommendations_i1 ON ai_recommendations (company_id,run_id,trip_id) WHERE status='recommended';
CREATE INDEX ai_recommendations_i2 ON ai_recommendations (company_id,run_id,trip_id,score);

CREATE TABLE outbox_events (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid REFERENCES companies(id),
  event_type text NOT NULL,
  resource_id uuid NOT NULL,
  status text NOT NULL CHECK (status IN ('pending', 'leased', 'delivered', 'failed')),
  attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  next_attempt_at timestamptz NOT NULL DEFAULT now(),
  lease_until timestamptz,
  UNIQUE (company_id,id)
);
CREATE INDEX outbox_events_i1 ON outbox_events (status,next_attempt_at);

CREATE TABLE notifications (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid REFERENCES companies(id),
  user_id uuid NOT NULL REFERENCES users(id),
  event_id uuid NOT NULL REFERENCES outbox_events(id),
  message text NOT NULL,
  read_at timestamptz,
  FOREIGN KEY (company_id,user_id) REFERENCES company_members(company_id,user_id),
  FOREIGN KEY (company_id,event_id) REFERENCES outbox_events(company_id,id),
  UNIQUE (event_id,user_id)
);
CREATE INDEX notifications_i1 ON notifications (user_id,company_id,created_at);

CREATE TABLE audit_logs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid REFERENCES companies(id),
  actor_id uuid REFERENCES users(id),
  request_id uuid NOT NULL,
  action text NOT NULL,
  target_type text NOT NULL,
  target_id uuid NOT NULL,
  result text NOT NULL CHECK (result IN ('success', 'denied', 'failed')),
  reason text
);
CREATE INDEX audit_logs_i1 ON audit_logs (company_id,created_at);
CREATE INDEX audit_logs_i2 ON audit_logs (request_id);

CREATE TABLE idempotency_keys (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  company_id uuid REFERENCES companies(id),
  actor_id uuid NOT NULL REFERENCES users(id),
  operation text NOT NULL,
  retry_key uuid NOT NULL,
  request_digest text NOT NULL,
  result_id uuid,
  expires_at timestamptz NOT NULL,
  UNIQUE NULLS NOT DISTINCT (actor_id,company_id,operation,retry_key)
);
CREATE INDEX idempotency_keys_i1 ON idempotency_keys (expires_at);

CREATE FUNCTION dispatch.touch_record() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_ARGV[0] = 'immutable' THEN
    RAISE EXCEPTION 'Append-only record' USING ERRCODE='23514';
  END IF;
  NEW.created_at := OLD.created_at;
  NEW.updated_at := clock_timestamp();
  RETURN NEW;
END $$;

CREATE FUNCTION dispatch.actor() RETURNS uuid LANGUAGE sql STABLE AS $$
  SELECT nullif(current_setting('dispatch.user_id',true),'')::uuid
$$;
CREATE FUNCTION dispatch.workspace() RETURNS uuid LANGUAGE sql STABLE AS $$
  SELECT nullif(current_setting('dispatch.company_id',true),'')::uuid
$$;

-- A membership lookup can only see the authenticated user's current row.
ALTER TABLE company_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE company_members FORCE ROW LEVEL SECURITY;
CREATE POLICY own_membership ON company_members FOR SELECT
  USING (company_id=dispatch.workspace() AND user_id=dispatch.actor() AND status='active');

CREATE FUNCTION dispatch.staff(owner_only boolean) RETURNS boolean
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $$
  SELECT EXISTS (SELECT 1 FROM dispatch.company_members AS m
    WHERE m.company_id=dispatch.workspace() AND m.user_id=dispatch.actor()
      AND m.status='active' AND (m.is_owner OR (NOT owner_only AND m.is_dispatcher)))
$$;

-- Protect against assigning an inbox row to the wrong event scope, including NULL.
CREATE FUNCTION dispatch.check_notice() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM dispatch.outbox_events e
     WHERE e.id=NEW.event_id AND e.company_id IS NOT DISTINCT FROM NEW.company_id) THEN
    RAISE EXCEPTION 'Invalid notification scope' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER notice_scope BEFORE INSERT OR UPDATE ON notifications
  FOR EACH ROW EXECUTE FUNCTION dispatch.check_notice();

ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications FORCE ROW LEVEL SECURITY;
CREATE POLICY own_inbox ON notifications FOR SELECT USING (
  user_id=dispatch.actor() AND (company_id IS NULL OR
    (company_id=dispatch.workspace() AND EXISTS (SELECT 1 FROM dispatch.company_members m
      WHERE m.company_id=notifications.company_id AND m.user_id=dispatch.actor() AND m.status='active'))));

ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;
CREATE POLICY owner_audit ON audit_logs FOR SELECT
  USING (company_id=dispatch.workspace() AND dispatch.staff(true));
ALTER TABLE personal_vehicles ENABLE ROW LEVEL SECURITY;
ALTER TABLE personal_vehicles FORCE ROW LEVEL SECURITY;
CREATE POLICY own_vehicles ON personal_vehicles FOR SELECT USING (user_id=dispatch.actor());
ALTER TABLE personal_services ENABLE ROW LEVEL SECURITY;
ALTER TABLE personal_services FORCE ROW LEVEL SECURITY;
CREATE POLICY own_services ON personal_services FOR SELECT USING (user_id=dispatch.actor());

-- No grants to application logins in this design baseline.
-- Domain commands and marketplace access require separate scoped interfaces.
CREATE TRIGGER record_change BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE OR DELETE ON user_roles
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('immutable');
CREATE TRIGGER record_change BEFORE UPDATE ON sessions
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON companies
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON company_members
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON carriers
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON vehicle_categories
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON locations
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON personal_vehicles
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE vehicles ENABLE ROW LEVEL SECURITY;
ALTER TABLE vehicles FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON vehicles FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON vehicles
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE drivers ENABLE ROW LEVEL SECURITY;
ALTER TABLE drivers FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON drivers FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON drivers
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE vehicle_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE vehicle_documents FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON vehicle_documents FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON vehicle_documents
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE driver_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE driver_documents FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON driver_documents FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON driver_documents
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE resource_blocks ENABLE ROW LEVEL SECURITY;
ALTER TABLE resource_blocks FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON resource_blocks FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON resource_blocks
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON loads
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON load_images
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON offers
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON bookings
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE OR DELETE ON booking_events
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('immutable');
CREATE TRIGGER record_change BEFORE UPDATE ON personal_services
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON reviews
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE internal_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE internal_jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON internal_jobs FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON internal_jobs
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE trips ENABLE ROW LEVEL SECURITY;
ALTER TABLE trips FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON trips FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON trips
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE assignments FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON assignments FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON assignments
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE trip_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE trip_events FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON trip_events FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE OR DELETE ON trip_events
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('immutable');

ALTER TABLE expenses ENABLE ROW LEVEL SECURITY;
ALTER TABLE expenses FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON expenses FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON expenses
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE planning_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE planning_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON planning_runs FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON planning_runs
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE ai_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_recommendations FORCE ROW LEVEL SECURITY;
CREATE POLICY scoped_read ON ai_recommendations FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON ai_recommendations
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON outbox_events
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE ON notifications
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE OR DELETE ON audit_logs
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('immutable');
CREATE TRIGGER record_change BEFORE UPDATE ON idempotency_keys
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
COMMIT;
