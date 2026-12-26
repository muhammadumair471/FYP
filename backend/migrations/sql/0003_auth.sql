CREATE SCHEMA dispatch_auth;
REVOKE ALL ON SCHEMA dispatch_auth FROM PUBLIC;

CREATE FUNCTION dispatch_auth.activate(actor uuid, requested text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
  IF requested IS NULL OR requested NOT IN ('customer','transporter') THEN
    RAISE EXCEPTION 'Invalid role' USING ERRCODE='23514';
  END IF;
  INSERT INTO dispatch.user_roles(user_id,role) VALUES(actor,requested)
    ON CONFLICT (user_id,role) WHERE revoked_at IS NULL DO NOTHING;
  IF requested='transporter' THEN
    INSERT INTO dispatch.carriers(user_id,status) VALUES(actor,'active')
      ON CONFLICT(user_id) DO NOTHING;
  END IF;
END $$;

CREATE FUNCTION dispatch_auth.register_account(address text, display_name text, encoded text, requested text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actor uuid;
BEGIN
  INSERT INTO dispatch.users(email,full_name,password_hash,status)
    VALUES(address,display_name,encoded,'active') RETURNING id INTO actor;
  PERFORM dispatch_auth.activate(actor,requested);
  RETURN actor;
END $$;

CREATE FUNCTION dispatch_auth.credentials(address text)
RETURNS TABLE(id uuid,password_hash text)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
  SELECT u.id,u.password_hash FROM dispatch.users u
  WHERE u.email=address AND u.deleted_at IS NULL AND u.status='active'
$$;

CREATE FUNCTION dispatch_auth.start_session(actor uuid, sid uuid, digest text, expiry timestamptz)
RETURNS uuid LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
  INSERT INTO dispatch.sessions(id,user_id,refresh_digest,expires_at)
  SELECT sid,u.id,digest,expiry FROM dispatch.users u
  WHERE u.id=actor AND u.status='active' AND u.deleted_at IS NULL RETURNING id
$$;

-- A signed but stale refresh credential revokes its session under the same row lock.
CREATE FUNCTION dispatch_auth.rotate(actor uuid, sid uuid, previous text, replacement text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE current_digest text;
BEGIN
  SELECT s.refresh_digest INTO current_digest FROM dispatch.sessions s
  JOIN dispatch.users u ON u.id=s.user_id
  WHERE s.id=sid AND s.user_id=actor AND s.revoked_at IS NULL
    AND s.expires_at>clock_timestamp() AND u.status='active' AND u.deleted_at IS NULL
  FOR UPDATE OF s;
  IF NOT FOUND THEN RETURN false; END IF;
  IF replacement IS NULL OR current_digest IS DISTINCT FROM previous THEN
    UPDATE dispatch.sessions SET revoked_at=clock_timestamp() WHERE id=sid;
  ELSE
    UPDATE dispatch.sessions SET refresh_digest=replacement WHERE id=sid;
  END IF;
  RETURN current_digest=previous;
END $$;

CREATE FUNCTION dispatch_auth.principal(actor uuid, sid uuid)
RETURNS TABLE(id uuid,full_name text,email text,phone text,roles text[],personal_carrier_id uuid)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
  SELECT u.id,u.full_name,u.email,u.phone,
    ARRAY(SELECT r.role FROM dispatch.user_roles r WHERE r.user_id=u.id AND r.revoked_at IS NULL ORDER BY r.role),
    c.id
  FROM dispatch.users u LEFT JOIN dispatch.carriers c ON c.user_id=u.id AND c.status='active'
  WHERE u.id=actor AND u.deleted_at IS NULL AND u.status='active'
    AND (sid IS NULL OR EXISTS (SELECT FROM dispatch.sessions s WHERE s.id=sid
      AND s.user_id=actor AND s.revoked_at IS NULL AND s.expires_at>clock_timestamp()))
$$;

CREATE FUNCTION dispatch_auth.memberships(actor uuid)
RETURNS TABLE(membership_id uuid, company_id uuid, carrier_id uuid, roles text[], can_bid boolean)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
  SELECT m.id,m.company_id,c.id,array_remove(ARRAY[
    CASE WHEN m.is_owner THEN 'owner' END,CASE WHEN m.is_dispatcher THEN 'dispatcher' END,
    CASE WHEN m.is_driver THEN 'driver' END],NULL),m.can_bid
  FROM dispatch.company_members m JOIN dispatch.companies f ON f.id=m.company_id
  LEFT JOIN dispatch.carriers c ON c.company_id=m.company_id AND c.status='active'
  WHERE m.user_id=actor AND m.status='active' AND f.status='active' AND f.deleted_at IS NULL
$$;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA dispatch_auth FROM PUBLIC;
