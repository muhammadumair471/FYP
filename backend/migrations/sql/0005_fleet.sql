CREATE TABLE dispatch.personal_vehicle_documents (
	user_id UUID NOT NULL,
	vehicle_id UUID NOT NULL,
	kind TEXT NOT NULL,
	content BYTEA,
	object_key TEXT NOT NULL,
	media_type TEXT NOT NULL,
	size_bytes BIGINT NOT NULL,
	expires_on DATE,
	status TEXT NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	id UUID DEFAULT gen_random_uuid() NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_personal_vehicle_documents PRIMARY KEY (id),
	CONSTRAINT ck_personal_vehicle_documents_size_bytes CHECK (size_bytes > 0),
	CONSTRAINT ck_personal_vehicle_documents_status CHECK (status IN ('pending', 'ready', 'rejected', 'retired')),
	CONSTRAINT uq_personal_vehicle_documents_user_id_id UNIQUE (user_id, id),
	CONSTRAINT fk_personal_vehicle_documents_user_id_vehicle_id_person_0c78 FOREIGN KEY(user_id, vehicle_id) REFERENCES dispatch.personal_vehicles (user_id, id),
	CONSTRAINT fk_personal_vehicle_documents_user_id_users FOREIGN KEY(user_id) REFERENCES dispatch.users (id),
	CONSTRAINT uq_personal_vehicle_documents_object_key UNIQUE (object_key)
);
CREATE INDEX personal_vehicle_documents_i1 ON dispatch.personal_vehicle_documents (user_id, vehicle_id, status);
ALTER TABLE dispatch.vehicle_documents ADD COLUMN content bytea;
ALTER TABLE dispatch.driver_documents ADD COLUMN content bytea;
ALTER TABLE dispatch.personal_vehicle_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE dispatch.personal_vehicle_documents FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON dispatch.personal_vehicle_documents TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE TRIGGER record_change BEFORE UPDATE ON dispatch.personal_vehicle_documents FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record();

CREATE FUNCTION dispatch_auth.personal_access() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM dispatch.users u JOIN dispatch.carriers c ON c.user_id=u.id
 JOIN dispatch.user_roles r ON r.user_id=u.id WHERE u.id=dispatch.actor() AND u.status='active'
 AND u.deleted_at IS NULL AND c.status='active' AND r.role='transporter' AND r.revoked_at IS NULL)
$$;

CREATE FUNCTION dispatch_auth.driver_contact(uid uuid)
RETURNS TABLE(full_name text,phone text,email text,eligible boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT u.full_name, CASE WHEN a.is_owner THEN u.phone END, CASE WHEN a.is_owner THEN u.email END,
    (d.status='active' AND d.is_driver AND u.status='active' AND u.deleted_at IS NULL)
 FROM dispatch.company_members a JOIN dispatch.company_members d ON d.company_id=a.company_id
 JOIN dispatch.users u ON u.id=d.user_id
 WHERE a.company_id=dispatch.workspace() AND a.user_id=dispatch.actor() AND a.status='active'
 AND (a.is_owner OR a.is_dispatcher) AND d.user_id=uid AND dispatch.active_principals()
 AND (d.is_driver OR EXISTS(SELECT FROM dispatch.drivers r WHERE r.company_id=a.company_id AND r.user_id=uid))
$$;

CREATE FUNCTION dispatch_auth.retire_driver(uid uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM dispatch_auth.team_guard(dispatch.workspace());
 UPDATE dispatch.company_members SET
   status=CASE WHEN is_owner OR is_dispatcher OR can_bid THEN status ELSE 'revoked' END,
   is_driver=NOT (is_owner OR is_dispatcher OR can_bid)
 WHERE company_id=dispatch.workspace() AND user_id=uid AND is_driver AND status='active'
 AND EXISTS (SELECT FROM dispatch.drivers d WHERE d.user_id=uid AND d.company_id=dispatch.workspace() AND d.deleted_at IS NOT NULL);
END $$;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA dispatch_auth FROM PUBLIC;

CREATE FUNCTION dispatch.capacity_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE kg numeric; capacity numeric;
BEGIN
 IF TG_TABLE_NAME='assignments' THEN
   IF NEW.status NOT IN ('reserved','acknowledged','working') THEN RETURN NEW; END IF;
   SELECT capacity_kg INTO capacity FROM dispatch.vehicles WHERE id=NEW.vehicle_id AND company_id=NEW.company_id AND deleted_at IS NULL FOR UPDATE;
   SELECT coalesce(j.weight_kg,l.weight_kg) INTO kg FROM dispatch.trips t
    LEFT JOIN dispatch.internal_jobs j ON j.id=t.internal_job_id AND j.company_id=t.company_id
    LEFT JOIN dispatch.bookings b ON b.id=t.booking_id LEFT JOIN dispatch.loads l ON l.id=b.load_id
    WHERE t.id=NEW.trip_id AND t.company_id=NEW.company_id FOR UPDATE OF t;
 ELSE
   IF NEW.status NOT IN ('scheduled','in_transit') THEN RETURN NEW; END IF;
   SELECT capacity_kg INTO capacity FROM dispatch.personal_vehicles WHERE id=NEW.vehicle_id AND user_id=NEW.user_id AND deleted_at IS NULL FOR UPDATE;
   SELECT l.weight_kg INTO kg FROM dispatch.bookings b JOIN dispatch.loads l ON l.id=b.load_id WHERE b.id=NEW.booking_id;
 END IF;
 IF capacity IS NULL OR kg IS NULL OR kg<=0 OR kg>capacity THEN
   RAISE EXCEPTION 'Invalid payload for registered capacity' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER capacity_guard BEFORE INSERT OR UPDATE ON dispatch.assignments FOR EACH ROW EXECUTE FUNCTION dispatch.capacity_guard();
CREATE TRIGGER capacity_guard BEFORE INSERT OR UPDATE ON dispatch.personal_services FOR EACH ROW EXECUTE FUNCTION dispatch.capacity_guard();

CREATE FUNCTION dispatch.protect_payload() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE busy boolean;
BEGIN
 CASE TG_TABLE_NAME
 WHEN 'vehicles' THEN SELECT EXISTS(SELECT FROM dispatch.assignments WHERE vehicle_id=OLD.id AND status IN ('reserved','acknowledged','working')) INTO busy;
 WHEN 'personal_vehicles' THEN SELECT EXISTS(SELECT FROM dispatch.personal_services WHERE vehicle_id=OLD.id AND status IN ('scheduled','in_transit')) INTO busy;
 WHEN 'internal_jobs' THEN SELECT EXISTS(SELECT FROM dispatch.trips WHERE internal_job_id=OLD.id) INTO busy;
 WHEN 'loads' THEN SELECT EXISTS(SELECT FROM dispatch.bookings WHERE load_id=OLD.id) INTO busy;
 WHEN 'trips' THEN SELECT EXISTS(SELECT FROM dispatch.assignments WHERE trip_id=OLD.id) INTO busy;
 WHEN 'bookings' THEN busy:=true;
 END CASE;
 IF busy THEN RAISE EXCEPTION 'Payload already committed' USING ERRCODE='P0409'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER protect_payload BEFORE UPDATE OF capacity_kg,deleted_at ON dispatch.vehicles FOR EACH ROW WHEN (OLD.capacity_kg IS DISTINCT FROM NEW.capacity_kg OR OLD.deleted_at IS DISTINCT FROM NEW.deleted_at) EXECUTE FUNCTION dispatch.protect_payload();
CREATE TRIGGER protect_payload BEFORE UPDATE OF capacity_kg,deleted_at ON dispatch.personal_vehicles FOR EACH ROW WHEN (OLD.capacity_kg IS DISTINCT FROM NEW.capacity_kg OR OLD.deleted_at IS DISTINCT FROM NEW.deleted_at) EXECUTE FUNCTION dispatch.protect_payload();
CREATE TRIGGER protect_payload BEFORE UPDATE OF weight_kg ON dispatch.loads FOR EACH ROW WHEN (OLD.weight_kg IS DISTINCT FROM NEW.weight_kg) EXECUTE FUNCTION dispatch.protect_payload();
CREATE TRIGGER protect_payload BEFORE UPDATE OF weight_kg ON dispatch.internal_jobs FOR EACH ROW WHEN (OLD.weight_kg IS DISTINCT FROM NEW.weight_kg) EXECUTE FUNCTION dispatch.protect_payload();
CREATE TRIGGER protect_payload BEFORE UPDATE OF internal_job_id,booking_id ON dispatch.trips FOR EACH ROW WHEN (OLD.internal_job_id IS DISTINCT FROM NEW.internal_job_id OR OLD.booking_id IS DISTINCT FROM NEW.booking_id) EXECUTE FUNCTION dispatch.protect_payload();
CREATE TRIGGER protect_payload BEFORE UPDATE OF load_id ON dispatch.bookings FOR EACH ROW WHEN (OLD.load_id IS DISTINCT FROM NEW.load_id) EXECUTE FUNCTION dispatch.protect_payload();
