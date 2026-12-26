-- Frozen PostgreSQL DDL for revision 0002.
CREATE TABLE dispatch.locations (
    province TEXT NOT NULL,
    city TEXT NOT NULL,
    latitude NUMERIC(9, 6),
    longitude NUMERIC(9, 6),
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_locations PRIMARY KEY (id),
    CONSTRAINT ck_locations_latitude CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT ck_locations_longitude CHECK (longitude BETWEEN -180 AND 180),
    CONSTRAINT ck_locations_status CHECK (status IN ('active', 'retired')),
    CONSTRAINT uq_locations_province_city UNIQUE (province, city),
    CONSTRAINT ck_locations_rule CHECK ((latitude IS NULL)=(longitude IS NULL))
);

CREATE INDEX locations_i1 ON dispatch.locations (city);

CREATE TABLE dispatch.users (
    email TEXT NOT NULL,
    full_name TEXT NOT NULL,
    phone TEXT,
    password_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT ck_users_email CHECK (email = lower(btrim(email)) AND email <> ''),
    CONSTRAINT ck_users_full_name CHECK (btrim(full_name) <> ''),
    CONSTRAINT ck_users_status CHECK (status IN ('active', 'suspended', 'disabled')),
    CONSTRAINT uq_users_email UNIQUE (email)
);

CREATE TABLE dispatch.companies (
    name TEXT NOT NULL,
    created_by UUID NOT NULL,
    status TEXT NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_companies PRIMARY KEY (id),
    CONSTRAINT ck_companies_name CHECK (btrim(name) <> ''),
    CONSTRAINT ck_companies_status CHECK (status IN ('active', 'suspended', 'retired')),
    CONSTRAINT fk_companies_created_by_users FOREIGN KEY(created_by) REFERENCES dispatch.users (id)
);

CREATE INDEX companies_i1 ON dispatch.companies (created_by);

CREATE TABLE dispatch.loads (
    customer_id UUID NOT NULL,
    pickup_id UUID,
    destination_id UUID,
    pickup_date DATE,
    goods_type TEXT,
    weight_kg NUMERIC(12, 3),
    category_id UUID,
    notes TEXT,
    budget_pkr dispatch.money_pkr,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_loads PRIMARY KEY (id),
    CONSTRAINT ck_loads_goods_type CHECK (btrim(goods_type) <> ''),
    CONSTRAINT ck_loads_weight_kg CHECK (weight_kg > 0 AND weight_kg < 'Infinity'),
    CONSTRAINT ck_loads_budget_pkr CHECK (budget_pkr > 0),
    CONSTRAINT ck_loads_status CHECK (status IN ('draft', 'open', 'expired', 'cancelled', 'booked')),
    CONSTRAINT ck_loads_rule CHECK (pickup_id <> destination_id),
    CONSTRAINT ck_loads_consistency CHECK (status IN ('draft','cancelled') OR num_nulls(pickup_id,destination_id,pickup_date,goods_type,weight_kg,category_id)=0),
    CONSTRAINT uq_loads_id_customer_id UNIQUE (id, customer_id),
    CONSTRAINT fk_loads_customer_id_users FOREIGN KEY(customer_id) REFERENCES dispatch.users (id),
    CONSTRAINT fk_loads_pickup_id_locations FOREIGN KEY(pickup_id) REFERENCES dispatch.locations (id),
    CONSTRAINT fk_loads_destination_id_locations FOREIGN KEY(destination_id) REFERENCES dispatch.locations (id),
    CONSTRAINT fk_loads_category_id_vehicle_categories FOREIGN KEY(category_id) REFERENCES dispatch.vehicle_categories (id)
);

CREATE INDEX loads_i1 ON dispatch.loads (customer_id, status, created_at);

CREATE INDEX loads_i2 ON dispatch.loads (pickup_id, destination_id, category_id, pickup_date) WHERE status='open';

CREATE INDEX loads_i3 ON dispatch.loads (pickup_date) WHERE status='open';

CREATE TABLE dispatch.personal_vehicles (
    user_id UUID NOT NULL,
    category_id UUID NOT NULL,
    registration TEXT NOT NULL,
    capacity_kg NUMERIC(12, 3) NOT NULL,
    city_id UUID NOT NULL,
    available_dates DATERANGE NOT NULL,
    status TEXT NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_personal_vehicles PRIMARY KEY (id),
    CONSTRAINT ck_personal_vehicles_capacity_kg CHECK (capacity_kg > 0 AND capacity_kg < 'Infinity'),
    CONSTRAINT ck_personal_vehicles_available_dates CHECK (NOT isempty(available_dates)),
    CONSTRAINT ck_personal_vehicles_status CHECK (status IN ('available', 'unavailable', 'retired')),
    CONSTRAINT uq_personal_vehicles_user_id_id UNIQUE (user_id, id),
    CONSTRAINT fk_personal_vehicles_user_id_users FOREIGN KEY(user_id) REFERENCES dispatch.users (id),
    CONSTRAINT fk_personal_vehicles_category_id_vehicle_categories FOREIGN KEY(category_id) REFERENCES dispatch.vehicle_categories (id),
    CONSTRAINT fk_personal_vehicles_city_id_locations FOREIGN KEY(city_id) REFERENCES dispatch.locations (id)
);

CREATE UNIQUE INDEX personal_vehicles_i1 ON dispatch.personal_vehicles (user_id, registration) WHERE deleted_at IS NULL;

CREATE INDEX personal_vehicles_i2 ON dispatch.personal_vehicles (user_id, category_id, status, capacity_kg);

CREATE TABLE dispatch.sessions (
    user_id UUID NOT NULL,
    refresh_digest TEXT NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_sessions PRIMARY KEY (id),
    CONSTRAINT ck_sessions_rule CHECK (expires_at > created_at),
    CONSTRAINT fk_sessions_user_id_users FOREIGN KEY(user_id) REFERENCES dispatch.users (id),
    CONSTRAINT uq_sessions_refresh_digest UNIQUE (refresh_digest)
);

CREATE INDEX sessions_i1 ON dispatch.sessions (user_id, expires_at);

CREATE TABLE dispatch.user_roles (
    user_id UUID NOT NULL,
    role TEXT NOT NULL,
    granted_by UUID,
    revoked_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_user_roles PRIMARY KEY (id),
    CONSTRAINT ck_user_roles_role CHECK (role IN ('customer', 'transporter', 'admin')),
    CONSTRAINT fk_user_roles_user_id_users FOREIGN KEY(user_id) REFERENCES dispatch.users (id),
    CONSTRAINT fk_user_roles_granted_by_users FOREIGN KEY(granted_by) REFERENCES dispatch.users (id)
);

CREATE UNIQUE INDEX user_roles_i1 ON dispatch.user_roles (user_id, role) WHERE revoked_at IS NULL;

CREATE TABLE dispatch.audit_logs (
    company_id UUID,
    actor_id UUID,
    request_id UUID NOT NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id UUID NOT NULL,
    result TEXT NOT NULL,
    reason TEXT,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_audit_logs PRIMARY KEY (id),
    CONSTRAINT ck_audit_logs_result CHECK (result IN ('success', 'denied', 'failed')),
    CONSTRAINT fk_audit_logs_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT fk_audit_logs_actor_id_users FOREIGN KEY(actor_id) REFERENCES dispatch.users (id)
);

CREATE INDEX audit_logs_i1 ON dispatch.audit_logs (company_id, created_at);

CREATE INDEX audit_logs_i2 ON dispatch.audit_logs (request_id);

CREATE TABLE dispatch.carriers (
    user_id UUID,
    company_id UUID,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_carriers PRIMARY KEY (id),
    CONSTRAINT ck_carriers_status CHECK (status IN ('active', 'suspended', 'retired')),
    CONSTRAINT ck_carriers_rule CHECK (num_nonnulls(user_id,company_id)=1),
    CONSTRAINT uq_carriers_company_id_id UNIQUE (company_id, id),
    CONSTRAINT uq_carriers_user_id_id UNIQUE (user_id, id),
    CONSTRAINT uq_carriers_user_id UNIQUE (user_id),
    CONSTRAINT fk_carriers_user_id_users FOREIGN KEY(user_id) REFERENCES dispatch.users (id),
    CONSTRAINT uq_carriers_company_id UNIQUE (company_id),
    CONSTRAINT fk_carriers_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE TABLE dispatch.company_members (
    company_id UUID NOT NULL,
    user_id UUID NOT NULL,
    is_owner BOOLEAN DEFAULT false NOT NULL,
    is_dispatcher BOOLEAN DEFAULT false NOT NULL,
    is_driver BOOLEAN DEFAULT false NOT NULL,
    can_bid BOOLEAN DEFAULT false NOT NULL,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_company_members PRIMARY KEY (id),
    CONSTRAINT ck_company_members_status CHECK (status IN ('invited', 'active', 'revoked')),
    CONSTRAINT uq_company_members_company_id_id UNIQUE (company_id, id),
    CONSTRAINT ck_company_members_rule CHECK (is_owner OR is_dispatcher OR is_driver OR can_bid),
    CONSTRAINT uq_company_members_company_id_user_id UNIQUE (company_id, user_id),
    CONSTRAINT fk_company_members_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT fk_company_members_user_id_users FOREIGN KEY(user_id) REFERENCES dispatch.users (id)
);

CREATE INDEX company_members_i1 ON dispatch.company_members (user_id, status);

CREATE TABLE dispatch.idempotency_keys (
    company_id UUID,
    actor_id UUID NOT NULL,
    operation TEXT NOT NULL,
    retry_key UUID NOT NULL,
    request_digest TEXT NOT NULL,
    result_id UUID,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_idempotency_keys PRIMARY KEY (id),
    CONSTRAINT uq_idempotency_keys_actor_id_company_id_operation_retry_key UNIQUE NULLS NOT DISTINCT (actor_id, company_id, operation, retry_key),
    CONSTRAINT fk_idempotency_keys_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT fk_idempotency_keys_actor_id_users FOREIGN KEY(actor_id) REFERENCES dispatch.users (id)
);

CREATE INDEX idempotency_keys_i1 ON dispatch.idempotency_keys (expires_at);

CREATE TABLE dispatch.internal_jobs (
    company_id UUID NOT NULL,
    pickup_id UUID NOT NULL,
    destination_id UUID NOT NULL,
    category_id UUID NOT NULL,
    weight_kg NUMERIC(12, 3) NOT NULL,
    goods_type TEXT NOT NULL,
    pickup_date DATE NOT NULL,
    revenue_pkr dispatch.money_pkr,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_internal_jobs PRIMARY KEY (id),
    CONSTRAINT ck_internal_jobs_weight_kg CHECK (weight_kg > 0 AND weight_kg < 'Infinity'),
    CONSTRAINT ck_internal_jobs_status CHECK (status IN ('open', 'planned', 'completed', 'cancelled')),
    CONSTRAINT uq_internal_jobs_company_id_id UNIQUE (company_id, id),
    CONSTRAINT ck_internal_jobs_rule CHECK (pickup_id <> destination_id),
    CONSTRAINT fk_internal_jobs_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT fk_internal_jobs_pickup_id_locations FOREIGN KEY(pickup_id) REFERENCES dispatch.locations (id),
    CONSTRAINT fk_internal_jobs_destination_id_locations FOREIGN KEY(destination_id) REFERENCES dispatch.locations (id),
    CONSTRAINT fk_internal_jobs_category_id_vehicle_categories FOREIGN KEY(category_id) REFERENCES dispatch.vehicle_categories (id)
);

CREATE INDEX internal_jobs_i1 ON dispatch.internal_jobs (company_id, status, pickup_date);

CREATE TABLE dispatch.load_images (
    load_id UUID NOT NULL,
    position SMALLINT NOT NULL,
    object_key TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_load_images PRIMARY KEY (id),
    CONSTRAINT ck_load_images_position CHECK (position BETWEEN 1 AND 5),
    CONSTRAINT ck_load_images_mime_type CHECK (mime_type IN ('image/jpeg','image/png')),
    CONSTRAINT ck_load_images_size_bytes CHECK (size_bytes BETWEEN 1 AND 5000000),
    CONSTRAINT ck_load_images_status CHECK (status IN ('pending', 'ready', 'failed')),
    CONSTRAINT uq_load_images_load_id_position UNIQUE (load_id, position),
    CONSTRAINT fk_load_images_load_id_loads FOREIGN KEY(load_id) REFERENCES dispatch.loads (id),
    CONSTRAINT uq_load_images_object_key UNIQUE (object_key)
);

CREATE TABLE dispatch.outbox_events (
    company_id UUID,
    event_type TEXT NOT NULL,
    resource_id UUID NOT NULL,
    status TEXT NOT NULL,
    attempts INTEGER DEFAULT 0 NOT NULL,
    next_attempt_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    lease_until TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_outbox_events PRIMARY KEY (id),
    CONSTRAINT ck_outbox_events_status CHECK (status IN ('pending', 'leased', 'delivered', 'failed')),
    CONSTRAINT ck_outbox_events_attempts CHECK (attempts >= 0),
    CONSTRAINT uq_outbox_events_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_outbox_events_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE INDEX outbox_events_i1 ON dispatch.outbox_events (status, next_attempt_at);

CREATE TABLE dispatch.vehicles (
    company_id UUID NOT NULL,
    category_id UUID NOT NULL,
    registration TEXT NOT NULL,
    capacity_kg NUMERIC(12, 3) NOT NULL,
    city_id UUID NOT NULL,
    available_dates DATERANGE NOT NULL,
    status TEXT NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_vehicles PRIMARY KEY (id),
    CONSTRAINT ck_vehicles_registration CHECK (btrim(registration) <> ''),
    CONSTRAINT ck_vehicles_capacity_kg CHECK (capacity_kg > 0 AND capacity_kg < 'Infinity'),
    CONSTRAINT ck_vehicles_available_dates CHECK (NOT isempty(available_dates)),
    CONSTRAINT ck_vehicles_status CHECK (status IN ('available', 'unavailable', 'maintenance', 'retired')),
    CONSTRAINT uq_vehicles_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_vehicles_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT fk_vehicles_category_id_vehicle_categories FOREIGN KEY(category_id) REFERENCES dispatch.vehicle_categories (id),
    CONSTRAINT fk_vehicles_city_id_locations FOREIGN KEY(city_id) REFERENCES dispatch.locations (id)
);

CREATE UNIQUE INDEX vehicles_i1 ON dispatch.vehicles (company_id, registration) WHERE deleted_at IS NULL;

CREATE INDEX vehicles_i2 ON dispatch.vehicles (company_id, category_id, status, capacity_kg);

CREATE TABLE dispatch.drivers (
    company_id UUID NOT NULL,
    user_id UUID NOT NULL,
    license_number TEXT NOT NULL,
    status TEXT NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_drivers PRIMARY KEY (id),
    CONSTRAINT ck_drivers_status CHECK (status IN ('available', 'off_duty', 'suspended', 'retired')),
    CONSTRAINT uq_drivers_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_drivers_company_id_user_id_company_members FOREIGN KEY(company_id, user_id) REFERENCES dispatch.company_members (company_id, user_id),
    CONSTRAINT uq_drivers_company_id_user_id UNIQUE (company_id, user_id),
    CONSTRAINT fk_drivers_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE UNIQUE INDEX drivers_i1 ON dispatch.drivers (company_id, license_number) WHERE deleted_at IS NULL;

CREATE INDEX drivers_i2 ON dispatch.drivers (company_id, status);

CREATE TABLE dispatch.notifications (
    company_id UUID,
    user_id UUID NOT NULL,
    event_id UUID NOT NULL,
    message TEXT NOT NULL,
    read_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_notifications PRIMARY KEY (id),
    CONSTRAINT fk_notifications_company_id_user_id_company_members FOREIGN KEY(company_id, user_id) REFERENCES dispatch.company_members (company_id, user_id),
    CONSTRAINT fk_notifications_company_id_event_id_outbox_events FOREIGN KEY(company_id, event_id) REFERENCES dispatch.outbox_events (company_id, id),
    CONSTRAINT uq_notifications_event_id_user_id UNIQUE (event_id, user_id),
    CONSTRAINT fk_notifications_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT fk_notifications_user_id_users FOREIGN KEY(user_id) REFERENCES dispatch.users (id),
    CONSTRAINT fk_notifications_event_id_outbox_events FOREIGN KEY(event_id) REFERENCES dispatch.outbox_events (id)
);

CREATE INDEX notifications_i1 ON dispatch.notifications (user_id, company_id, created_at);

CREATE TABLE dispatch.offers (
    load_id UUID NOT NULL,
    carrier_id UUID NOT NULL,
    submitted_by UUID NOT NULL,
    revision INTEGER NOT NULL,
    price_pkr dispatch.money_pkr NOT NULL,
    message TEXT,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_offers PRIMARY KEY (id),
    CONSTRAINT ck_offers_revision CHECK (revision > 0),
    CONSTRAINT ck_offers_price_pkr CHECK (price_pkr > 0),
    CONSTRAINT ck_offers_status CHECK (status IN ('submitted', 'superseded', 'withdrawn', 'accepted', 'declined', 'expired', 'cancelled')),
    CONSTRAINT uq_offers_load_id_carrier_id_revision UNIQUE (load_id, carrier_id, revision),
    CONSTRAINT uq_offers_load_id_id_carrier_id_price_pkr UNIQUE (load_id, id, carrier_id, price_pkr),
    CONSTRAINT fk_offers_load_id_loads FOREIGN KEY(load_id) REFERENCES dispatch.loads (id),
    CONSTRAINT fk_offers_carrier_id_carriers FOREIGN KEY(carrier_id) REFERENCES dispatch.carriers (id),
    CONSTRAINT fk_offers_submitted_by_users FOREIGN KEY(submitted_by) REFERENCES dispatch.users (id)
);

CREATE UNIQUE INDEX offers_i1 ON dispatch.offers (load_id, carrier_id) WHERE status='submitted';

CREATE UNIQUE INDEX offers_i2 ON dispatch.offers (load_id) WHERE status='accepted';

CREATE INDEX offers_i3 ON dispatch.offers (carrier_id, status, created_at);

CREATE TABLE dispatch.planning_runs (
    company_id UUID NOT NULL,
    requested_by UUID NOT NULL,
    window_ dispatch.slot NOT NULL,
    input_version TEXT NOT NULL,
    settings JSONB NOT NULL,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_planning_runs PRIMARY KEY (id),
    CONSTRAINT ck_planning_runs_settings CHECK (jsonb_typeof(settings)='object'),
    CONSTRAINT ck_planning_runs_status CHECK (status IN ('queued', 'running', 'ranked', 'optimal', 'feasible', 'infeasible', 'timed_out', 'failed')),
    CONSTRAINT uq_planning_runs_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_planning_runs_company_id_requested_by_company_members FOREIGN KEY(company_id, requested_by) REFERENCES dispatch.company_members (company_id, user_id),
    CONSTRAINT fk_planning_runs_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE INDEX planning_runs_i1 ON dispatch.planning_runs (company_id, status, created_at);

CREATE TABLE dispatch.vehicle_documents (
    company_id UUID NOT NULL,
    vehicle_id UUID NOT NULL,
    kind TEXT NOT NULL,
    object_key TEXT NOT NULL,
    media_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL,
    expires_on DATE,
    status TEXT NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_vehicle_documents PRIMARY KEY (id),
    CONSTRAINT ck_vehicle_documents_size_bytes CHECK (size_bytes > 0),
    CONSTRAINT ck_vehicle_documents_status CHECK (status IN ('pending', 'ready', 'rejected', 'retired')),
    CONSTRAINT uq_vehicle_documents_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_vehicle_documents_company_id_vehicle_id_vehicles FOREIGN KEY(company_id, vehicle_id) REFERENCES dispatch.vehicles (company_id, id),
    CONSTRAINT fk_vehicle_documents_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT uq_vehicle_documents_object_key UNIQUE (object_key)
);

CREATE INDEX vehicle_documents_i1 ON dispatch.vehicle_documents (company_id, vehicle_id, status);

CREATE TABLE dispatch.bookings (
    load_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    offer_id UUID NOT NULL,
    carrier_id UUID NOT NULL,
    agreed_pkr dispatch.money_pkr NOT NULL,
    terms JSONB NOT NULL,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_bookings PRIMARY KEY (id),
    CONSTRAINT ck_bookings_agreed_pkr CHECK (agreed_pkr > 0),
    CONSTRAINT ck_bookings_terms CHECK (jsonb_typeof(terms)='object'),
    CONSTRAINT ck_bookings_status CHECK (status IN ('confirmed', 'scheduled', 'in_transit', 'delivered', 'cancelled')),
    CONSTRAINT fk_bookings_load_id_customer_id_loads FOREIGN KEY(load_id, customer_id) REFERENCES dispatch.loads (id, customer_id),
    CONSTRAINT fk_bookings_load_id_offer_id_carrier_id_agreed_pkr_offers FOREIGN KEY(load_id, offer_id, carrier_id, agreed_pkr) REFERENCES dispatch.offers (load_id, id, carrier_id, price_pkr),
    CONSTRAINT uq_bookings_id_carrier_id UNIQUE (id, carrier_id),
    CONSTRAINT uq_bookings_load_id UNIQUE (load_id),
    CONSTRAINT fk_bookings_customer_id_users FOREIGN KEY(customer_id) REFERENCES dispatch.users (id),
    CONSTRAINT uq_bookings_offer_id UNIQUE (offer_id),
    CONSTRAINT fk_bookings_carrier_id_carriers FOREIGN KEY(carrier_id) REFERENCES dispatch.carriers (id)
);

CREATE INDEX bookings_i1 ON dispatch.bookings (customer_id, status);

CREATE INDEX bookings_i2 ON dispatch.bookings (carrier_id, status);

CREATE TABLE dispatch.driver_documents (
    company_id UUID NOT NULL,
    driver_id UUID NOT NULL,
    kind TEXT NOT NULL,
    object_key TEXT NOT NULL,
    media_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL,
    expires_on DATE,
    status TEXT NOT NULL,
    deleted_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_driver_documents PRIMARY KEY (id),
    CONSTRAINT ck_driver_documents_size_bytes CHECK (size_bytes > 0),
    CONSTRAINT ck_driver_documents_status CHECK (status IN ('pending', 'ready', 'rejected', 'retired')),
    CONSTRAINT uq_driver_documents_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_driver_documents_company_id_driver_id_drivers FOREIGN KEY(company_id, driver_id) REFERENCES dispatch.drivers (company_id, id),
    CONSTRAINT fk_driver_documents_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT uq_driver_documents_object_key UNIQUE (object_key)
);

CREATE INDEX driver_documents_i1 ON dispatch.driver_documents (company_id, driver_id, status);

CREATE TABLE dispatch.resource_blocks (
    company_id UUID NOT NULL,
    vehicle_id UUID,
    driver_id UUID,
    window_ dispatch.slot NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_resource_blocks PRIMARY KEY (id),
    CONSTRAINT ck_resource_blocks_status CHECK (status IN ('active', 'cancelled')),
    CONSTRAINT uq_resource_blocks_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_resource_blocks_company_id_vehicle_id_vehicles FOREIGN KEY(company_id, vehicle_id) REFERENCES dispatch.vehicles (company_id, id),
    CONSTRAINT fk_resource_blocks_company_id_driver_id_drivers FOREIGN KEY(company_id, driver_id) REFERENCES dispatch.drivers (company_id, id),
    CONSTRAINT ck_resource_blocks_rule CHECK (num_nonnulls(vehicle_id,driver_id)=1),
    CONSTRAINT fk_resource_blocks_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE INDEX resource_blocks_i1 ON dispatch.resource_blocks (company_id, vehicle_id, status);

CREATE INDEX resource_blocks_i2 ON dispatch.resource_blocks (company_id, driver_id, status);

CREATE TABLE dispatch.booking_events (
    booking_id UUID NOT NULL,
    seq INTEGER NOT NULL,
    actor_id UUID NOT NULL,
    party TEXT NOT NULL,
    track TEXT NOT NULL,
    event TEXT NOT NULL,
    summary TEXT,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_booking_events PRIMARY KEY (id),
    CONSTRAINT ck_booking_events_seq CHECK (seq > 0),
    CONSTRAINT ck_booking_events_party CHECK (party IN ('customer', 'carrier', 'system')),
    CONSTRAINT ck_booking_events_track CHECK (track IN ('arrangement', 'cancellation', 'progress')),
    CONSTRAINT ck_booking_events_event CHECK (event IN ('proposed', 'agreed', 'rejected', 'requested', 'approved', 'scheduled', 'picked_up', 'in_transit', 'delayed', 'delivered')),
    CONSTRAINT ck_booking_events_rule CHECK ((track='arrangement' AND event IN ('proposed','agreed','rejected')) OR (track='cancellation' AND event IN ('requested','approved','rejected')) OR (track='progress' AND event IN ('scheduled','picked_up','in_transit','delayed','delivered'))),
    CONSTRAINT uq_booking_events_booking_id_seq UNIQUE (booking_id, seq),
    CONSTRAINT fk_booking_events_booking_id_bookings FOREIGN KEY(booking_id) REFERENCES dispatch.bookings (id),
    CONSTRAINT fk_booking_events_actor_id_users FOREIGN KEY(actor_id) REFERENCES dispatch.users (id)
);

CREATE INDEX booking_events_i1 ON dispatch.booking_events (booking_id, track, seq);

CREATE TABLE dispatch.personal_services (
    booking_id UUID NOT NULL,
    carrier_id UUID NOT NULL,
    user_id UUID NOT NULL,
    vehicle_id UUID NOT NULL,
    window_ dispatch.slot NOT NULL,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_personal_services PRIMARY KEY (id),
    CONSTRAINT ck_personal_services_status CHECK (status IN ('scheduled', 'in_transit', 'delivered', 'cancelled')),
    CONSTRAINT fk_personal_services_booking_id_carrier_id_bookings FOREIGN KEY(booking_id, carrier_id) REFERENCES dispatch.bookings (id, carrier_id),
    CONSTRAINT fk_personal_services_user_id_carrier_id_carriers FOREIGN KEY(user_id, carrier_id) REFERENCES dispatch.carriers (user_id, id),
    CONSTRAINT fk_personal_services_user_id_vehicle_id_personal_vehicles FOREIGN KEY(user_id, vehicle_id) REFERENCES dispatch.personal_vehicles (user_id, id),
    CONSTRAINT ex_personal_services_vehicle_id EXCLUDE USING gist (vehicle_id WITH =, window_ WITH &&) WHERE (status IN ('scheduled','in_transit')),
    CONSTRAINT uq_personal_services_booking_id UNIQUE (booking_id),
    CONSTRAINT fk_personal_services_user_id_users FOREIGN KEY(user_id) REFERENCES dispatch.users (id)
);

CREATE INDEX personal_services_i1 ON dispatch.personal_services (user_id, status);

CREATE TABLE dispatch.reviews (
    booking_id UUID NOT NULL,
    author_id UUID NOT NULL,
    side TEXT NOT NULL,
    stars SMALLINT NOT NULL,
    comment TEXT,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_reviews PRIMARY KEY (id),
    CONSTRAINT ck_reviews_side CHECK (side IN ('customer', 'carrier')),
    CONSTRAINT ck_reviews_stars CHECK (stars BETWEEN 1 AND 5),
    CONSTRAINT ck_reviews_status CHECK (status IN ('pending', 'published', 'hidden')),
    CONSTRAINT uq_reviews_booking_id_side UNIQUE (booking_id, side),
    CONSTRAINT fk_reviews_booking_id_bookings FOREIGN KEY(booking_id) REFERENCES dispatch.bookings (id),
    CONSTRAINT fk_reviews_author_id_users FOREIGN KEY(author_id) REFERENCES dispatch.users (id)
);

CREATE INDEX reviews_i1 ON dispatch.reviews (author_id, created_at);

CREATE TABLE dispatch.trips (
    company_id UUID NOT NULL,
    booking_id UUID,
    carrier_id UUID,
    internal_job_id UUID,
    window_ dispatch.slot NOT NULL,
    status TEXT NOT NULL,
    actual_km NUMERIC(12, 3),
    certified_by UUID,
    certified_at TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_trips PRIMARY KEY (id),
    CONSTRAINT ck_trips_status CHECK (status IN ('planned', 'assigned', 'acknowledged', 'picked_up', 'in_transit', 'delivered', 'closed', 'cancelled')),
    CONSTRAINT ck_trips_actual_km CHECK (actual_km >= 0 AND actual_km < 'Infinity'),
    CONSTRAINT uq_trips_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_trips_company_id_internal_job_id_internal_jobs FOREIGN KEY(company_id, internal_job_id) REFERENCES dispatch.internal_jobs (company_id, id),
    CONSTRAINT ck_trips_rule CHECK ((booking_id IS NOT NULL)=(carrier_id IS NOT NULL) AND num_nonnulls(booking_id,internal_job_id)=1),
    CONSTRAINT fk_trips_company_id_carrier_id_carriers FOREIGN KEY(company_id, carrier_id) REFERENCES dispatch.carriers (company_id, id),
    CONSTRAINT fk_trips_booking_id_carrier_id_bookings FOREIGN KEY(booking_id, carrier_id) REFERENCES dispatch.bookings (id, carrier_id),
    CONSTRAINT fk_trips_company_id_certified_by_company_members FOREIGN KEY(company_id, certified_by) REFERENCES dispatch.company_members (company_id, user_id),
    CONSTRAINT ck_trips_consistency CHECK ((certified_by IS NULL)=(certified_at IS NULL) AND (status <> 'closed' OR certified_at IS NOT NULL)),
    CONSTRAINT uq_trips_company_id_internal_job_id UNIQUE (company_id, internal_job_id),
    CONSTRAINT fk_trips_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id),
    CONSTRAINT uq_trips_booking_id UNIQUE (booking_id)
);

CREATE INDEX trips_i1 ON dispatch.trips (company_id, status, created_at);

CREATE TABLE dispatch.ai_recommendations (
    company_id UUID NOT NULL,
    run_id UUID NOT NULL,
    trip_id UUID NOT NULL,
    vehicle_id UUID,
    driver_id UUID,
    score NUMERIC(6, 3),
    estimated_revenue_pkr dispatch.money_pkr,
    estimated_cost_pkr dispatch.money_pkr,
    evidence JSONB NOT NULL,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_ai_recommendations PRIMARY KEY (id),
    CONSTRAINT ck_ai_recommendations_score CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT ck_ai_recommendations_evidence CHECK (jsonb_typeof(evidence)='object'),
    CONSTRAINT ck_ai_recommendations_status CHECK (status IN ('candidate', 'recommended', 'excluded', 'unassigned')),
    CONSTRAINT uq_ai_recommendations_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_ai_recommendations_company_id_run_id_planning_runs FOREIGN KEY(company_id, run_id) REFERENCES dispatch.planning_runs (company_id, id),
    CONSTRAINT fk_ai_recommendations_company_id_trip_id_trips FOREIGN KEY(company_id, trip_id) REFERENCES dispatch.trips (company_id, id),
    CONSTRAINT fk_ai_recommendations_company_id_vehicle_id_vehicles FOREIGN KEY(company_id, vehicle_id) REFERENCES dispatch.vehicles (company_id, id),
    CONSTRAINT fk_ai_recommendations_company_id_driver_id_drivers FOREIGN KEY(company_id, driver_id) REFERENCES dispatch.drivers (company_id, id),
    CONSTRAINT ck_ai_recommendations_rule CHECK (status NOT IN ('candidate','recommended') OR num_nulls(vehicle_id,driver_id,score)=0),
    CONSTRAINT fk_ai_recommendations_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE UNIQUE INDEX ai_recommendations_i1 ON dispatch.ai_recommendations (company_id, run_id, trip_id) WHERE status='recommended';

CREATE INDEX ai_recommendations_i2 ON dispatch.ai_recommendations (company_id, run_id, trip_id, score);

CREATE TABLE dispatch.assignments (
    company_id UUID NOT NULL,
    trip_id UUID NOT NULL,
    vehicle_id UUID NOT NULL,
    driver_id UUID NOT NULL,
    assigned_by UUID NOT NULL,
    window_ dispatch.slot NOT NULL,
    status TEXT NOT NULL,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_assignments PRIMARY KEY (id),
    CONSTRAINT ck_assignments_status CHECK (status IN ('reserved', 'acknowledged', 'working', 'released', 'completed', 'cancelled')),
    CONSTRAINT uq_assignments_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_assignments_company_id_trip_id_trips FOREIGN KEY(company_id, trip_id) REFERENCES dispatch.trips (company_id, id),
    CONSTRAINT fk_assignments_company_id_vehicle_id_vehicles FOREIGN KEY(company_id, vehicle_id) REFERENCES dispatch.vehicles (company_id, id),
    CONSTRAINT fk_assignments_company_id_driver_id_drivers FOREIGN KEY(company_id, driver_id) REFERENCES dispatch.drivers (company_id, id),
    CONSTRAINT fk_assignments_company_id_assigned_by_company_members FOREIGN KEY(company_id, assigned_by) REFERENCES dispatch.company_members (company_id, user_id),
    CONSTRAINT ex_assignments_vehicle_id EXCLUDE USING gist (company_id WITH =, vehicle_id WITH =, window_ WITH &&) WHERE (status IN ('reserved','acknowledged','working')),
    CONSTRAINT ex_assignments_driver_id EXCLUDE USING gist (company_id WITH =, driver_id WITH =, window_ WITH &&) WHERE (status IN ('reserved','acknowledged','working')),
    CONSTRAINT fk_assignments_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE UNIQUE INDEX assignments_i1 ON dispatch.assignments (company_id, trip_id) WHERE status IN ('reserved','acknowledged','working');

CREATE INDEX assignments_i2 ON dispatch.assignments (company_id, driver_id, status);

CREATE INDEX assignments_i3 ON dispatch.assignments (company_id, trip_id);

CREATE TABLE dispatch.expenses (
    company_id UUID NOT NULL,
    trip_id UUID NOT NULL,
    submitted_by UUID NOT NULL,
    kind TEXT NOT NULL,
    amount_pkr dispatch.money_pkr NOT NULL,
    incurred_on DATE NOT NULL,
    status TEXT NOT NULL,
    decided_by UUID,
    decision_reason TEXT,
    replaces_id UUID,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_expenses PRIMARY KEY (id),
    CONSTRAINT ck_expenses_kind CHECK (kind IN ('fuel', 'driver', 'tolls', 'maintenance', 'handling', 'empty_return', 'other')),
    CONSTRAINT ck_expenses_amount_pkr CHECK (amount_pkr > 0),
    CONSTRAINT ck_expenses_status CHECK (status IN ('pending', 'approved', 'rejected', 'superseded')),
    CONSTRAINT uq_expenses_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_expenses_company_id_trip_id_trips FOREIGN KEY(company_id, trip_id) REFERENCES dispatch.trips (company_id, id),
    CONSTRAINT fk_expenses_company_id_submitted_by_company_members FOREIGN KEY(company_id, submitted_by) REFERENCES dispatch.company_members (company_id, user_id),
    CONSTRAINT fk_expenses_company_id_decided_by_company_members FOREIGN KEY(company_id, decided_by) REFERENCES dispatch.company_members (company_id, user_id),
    CONSTRAINT ck_expenses_rule CHECK (status NOT IN ('approved','rejected') OR (decided_by IS NOT NULL AND decision_reason IS NOT NULL)),
    CONSTRAINT uq_expenses_company_id_trip_id_id UNIQUE (company_id, trip_id, id),
    CONSTRAINT fk_expenses_company_id_trip_id_replaces_id_expenses FOREIGN KEY(company_id, trip_id, replaces_id) REFERENCES dispatch.expenses (company_id, trip_id, id),
    CONSTRAINT ck_expenses_consistency CHECK (replaces_id <> id),
    CONSTRAINT uq_expenses_company_id_replaces_id UNIQUE (company_id, replaces_id),
    CONSTRAINT fk_expenses_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE INDEX expenses_i1 ON dispatch.expenses (company_id, trip_id, status);

CREATE INDEX expenses_i2 ON dispatch.expenses (company_id, incurred_on);

CREATE TABLE dispatch.trip_events (
    company_id UUID NOT NULL,
    trip_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    event TEXT NOT NULL,
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL,
    notes TEXT,
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    CONSTRAINT pk_trip_events PRIMARY KEY (id),
    CONSTRAINT ck_trip_events_event CHECK (event IN ('planned', 'assigned', 'acknowledged', 'picked_up', 'in_transit', 'delay', 'delivered', 'closed', 'reopened', 'cancelled')),
    CONSTRAINT uq_trip_events_company_id_id UNIQUE (company_id, id),
    CONSTRAINT fk_trip_events_company_id_trip_id_trips FOREIGN KEY(company_id, trip_id) REFERENCES dispatch.trips (company_id, id),
    CONSTRAINT fk_trip_events_company_id_actor_id_company_members FOREIGN KEY(company_id, actor_id) REFERENCES dispatch.company_members (company_id, user_id),
    CONSTRAINT fk_trip_events_company_id_companies FOREIGN KEY(company_id) REFERENCES dispatch.companies (id)
);

CREATE INDEX trip_events_i1 ON dispatch.trip_events (company_id, trip_id, occurred_at);
