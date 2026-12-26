CREATE FUNCTION dispatch.touch_record() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_ARGV[0] = 'immutable' THEN
    RAISE EXCEPTION 'Append-only record' USING ERRCODE='23514';
  END IF;
  IF TG_ARGV[0] = 'grant' THEN
    IF TG_OP = 'DELETE' OR OLD.revoked_at IS NOT NULL OR NEW.revoked_at IS NULL
       OR (NEW.id, NEW.user_id, NEW.role, NEW.granted_by)
          IS DISTINCT FROM (OLD.id, OLD.user_id, OLD.role, OLD.granted_by) THEN
      RAISE EXCEPTION 'Only one-way role revocation is allowed' USING ERRCODE='23514';
    END IF;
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

-- Expose only the active/inactive result to runtime roles, never account rows.
CREATE FUNCTION dispatch.active_principals() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $active$
  SELECT EXISTS (SELECT FROM dispatch.users
    WHERE id=dispatch.actor() AND status='active' AND deleted_at IS NULL)
  AND EXISTS (SELECT FROM dispatch.companies
    WHERE id=dispatch.workspace() AND status='active' AND deleted_at IS NULL)
$active$;

-- A membership lookup can only see the authenticated user's current row.
ALTER TABLE company_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE company_members FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON company_members TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY own_membership ON company_members FOR SELECT
  USING (company_id=dispatch.workspace() AND user_id=dispatch.actor() AND status='active' AND dispatch.active_principals());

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
CREATE POLICY migration_admin ON notifications TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY own_inbox ON notifications FOR SELECT USING (
  user_id=dispatch.actor() AND (company_id IS NULL OR
    (company_id=dispatch.workspace() AND EXISTS (SELECT 1 FROM dispatch.company_members m
      WHERE m.company_id=notifications.company_id AND m.user_id=dispatch.actor() AND m.status='active'))));

ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON audit_logs TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY owner_audit ON audit_logs FOR SELECT
  USING (company_id=dispatch.workspace() AND dispatch.staff(true));
ALTER TABLE personal_vehicles ENABLE ROW LEVEL SECURITY;
ALTER TABLE personal_vehicles FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON personal_vehicles TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY own_vehicles ON personal_vehicles FOR SELECT USING (user_id=dispatch.actor());
ALTER TABLE personal_services ENABLE ROW LEVEL SECURITY;
ALTER TABLE personal_services FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON personal_services TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY own_services ON personal_services FOR SELECT USING (user_id=dispatch.actor());

-- Runtime permissions are granted separately, after migrations.
-- Domain commands and marketplace access require separate scoped interfaces.
CREATE TRIGGER record_change BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');
CREATE TRIGGER record_change BEFORE UPDATE OR DELETE ON user_roles
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('grant');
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
CREATE POLICY migration_admin ON vehicles TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON vehicles FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON vehicles
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE drivers ENABLE ROW LEVEL SECURITY;
ALTER TABLE drivers FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON drivers TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON drivers FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON drivers
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE vehicle_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE vehicle_documents FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON vehicle_documents TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON vehicle_documents FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON vehicle_documents
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE driver_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE driver_documents FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON driver_documents TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON driver_documents FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON driver_documents
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE resource_blocks ENABLE ROW LEVEL SECURITY;
ALTER TABLE resource_blocks FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON resource_blocks TO CURRENT_USER USING (true) WITH CHECK (true);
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
CREATE POLICY migration_admin ON internal_jobs TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON internal_jobs FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON internal_jobs
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE trips ENABLE ROW LEVEL SECURITY;
ALTER TABLE trips FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON trips TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON trips FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON trips
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE assignments FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON assignments TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON assignments FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE ON assignments
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE trip_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE trip_events FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON trip_events TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON trip_events FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(false));
CREATE TRIGGER record_change BEFORE UPDATE OR DELETE ON trip_events
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('immutable');

ALTER TABLE expenses ENABLE ROW LEVEL SECURITY;
ALTER TABLE expenses FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON expenses TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON expenses FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON expenses
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE planning_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE planning_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON planning_runs TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE POLICY scoped_read ON planning_runs FOR SELECT USING (company_id=dispatch.workspace() AND dispatch.staff(true));
CREATE TRIGGER record_change BEFORE UPDATE ON planning_runs
  FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record('mutable');

ALTER TABLE ai_recommendations ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_recommendations FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON ai_recommendations TO CURRENT_USER USING (true) WITH CHECK (true);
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
