ALTER TABLE dispatch.companies
  ADD COLUMN contact_email varchar(254),
  ADD COLUMN contact_phone varchar(30),
  ADD COLUMN address varchar(300),
  ADD COLUMN operating_areas varchar(100)[] NOT NULL DEFAULT '{}',
  ADD COLUMN verification_status text NOT NULL DEFAULT 'pending',
  ADD CONSTRAINT ck_companies_verification CHECK (verification_status IN ('pending','verified','rejected')),
  ADD CONSTRAINT ck_companies_areas CHECK (cardinality(operating_areas)<=50);
ALTER TABLE dispatch.idempotency_keys ADD COLUMN response jsonb;

CREATE FUNCTION dispatch_auth.edit_profile(data jsonb) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
  UPDATE dispatch.users SET full_name=coalesce(data->>'full_name',full_name),
    phone=CASE WHEN data ? 'phone' THEN data->>'phone' ELSE phone END
    WHERE id=dispatch.actor() AND status='active' AND deleted_at IS NULL
$$;

CREATE FUNCTION dispatch_auth.my_companies() RETURNS TABLE(
 id uuid, name text, carrier_id uuid, status text, contact_email varchar, contact_phone varchar,
 address varchar, operating_areas varchar[], verification_status text, created_at timestamptz)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT c.id,c.name,k.id,c.status,c.contact_email,c.contact_phone,c.address,c.operating_areas,
 c.verification_status,c.created_at
 FROM dispatch.companies c JOIN dispatch.company_members m ON m.company_id=c.id
 JOIN dispatch.carriers k ON k.company_id=c.id
 WHERE m.user_id=dispatch.actor() AND m.status='active' AND c.status='active' AND c.deleted_at IS NULL
$$;

CREATE FUNCTION dispatch_auth.my_invites() RETURNS TABLE(
 membership_id uuid, company_id uuid, company_name text, is_owner boolean, is_dispatcher boolean,
 is_driver boolean,can_bid boolean,created_at timestamptz)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT m.id,c.id,c.name,m.is_owner,m.is_dispatcher,m.is_driver,m.can_bid,m.created_at
 FROM dispatch.company_members m JOIN dispatch.companies c ON c.id=m.company_id
 WHERE m.user_id=dispatch.actor() AND m.status='invited' AND c.status='active' AND c.deleted_at IS NULL
$$;

-- Serialize all changes for a given company before checking the current grant.
CREATE FUNCTION dispatch_auth.team_guard(cid uuid, invite uuid DEFAULT NULL) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE own boolean;
BEGIN
 PERFORM 1 FROM dispatch.companies WHERE id=cid AND status='active' AND deleted_at IS NULL FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 SELECT is_owner INTO own FROM dispatch.company_members WHERE company_id=cid AND user_id=dispatch.actor()
   AND ((invite IS NULL AND status='active') OR (id=invite AND status IN ('active','invited')));
 IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 IF invite IS NULL AND NOT own THEN RAISE EXCEPTION 'Denied' USING ERRCODE='P0403'; END IF;
END $$;

CREATE FUNCTION dispatch_auth.roster(cid uuid) RETURNS SETOF dispatch.company_members
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT m.* FROM dispatch.company_members m JOIN dispatch.companies c ON c.id=m.company_id
 WHERE m.company_id=cid AND c.status='active' AND c.deleted_at IS NULL AND EXISTS (
   SELECT FROM dispatch.company_members a WHERE a.user_id=dispatch.actor() AND a.company_id=cid
   AND a.status='active' AND a.is_owner)
$$;

CREATE FUNCTION dispatch_auth.save_company(cid uuid,data jsonb) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF cid IS NULL THEN
   INSERT INTO dispatch.companies(name,created_by,status) VALUES(data->>'name',dispatch.actor(),'active') RETURNING id INTO cid;
   INSERT INTO dispatch.company_members(company_id,user_id,is_owner,can_bid,status)
     VALUES(cid,dispatch.actor(),true,true,'active');
   INSERT INTO dispatch.carriers(company_id,status) VALUES(cid,'active');
 ELSE
   PERFORM dispatch_auth.team_guard(cid);
 END IF;
 UPDATE dispatch.companies SET name=coalesce(data->>'name',name),
   contact_email=CASE WHEN data ? 'contact_email' THEN data->>'contact_email' ELSE contact_email END,
   contact_phone=CASE WHEN data ? 'contact_phone' THEN data->>'contact_phone' ELSE contact_phone END,
   address=CASE WHEN data ? 'address' THEN data->>'address' ELSE address END,
   operating_areas=CASE WHEN data ? 'operating_areas' THEN ARRAY(SELECT jsonb_array_elements_text(data->'operating_areas')) ELSE operating_areas END,
   verification_status='pending' WHERE id=cid;
 RETURN cid;
END $$;

CREATE FUNCTION dispatch_auth.change_member(cid uuid,mid uuid,action text,data jsonb)
RETURNS dispatch.company_members LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
 target uuid;
 m dispatch.company_members;
 own boolean := (data->>'is_owner')::boolean;
 drv boolean := (data->>'is_driver')::boolean;
 dsp boolean := (data->>'is_dispatcher')::boolean;
 bid boolean := (data->>'can_bid')::boolean;
BEGIN
 IF action='accept' THEN
   PERFORM dispatch_auth.team_guard(cid,mid);
   UPDATE dispatch.company_members SET status='active'
    WHERE id=mid AND company_id=cid AND user_id=dispatch.actor() AND status='invited' RETURNING * INTO m;
   IF NOT FOUND THEN RAISE EXCEPTION 'Not pending' USING ERRCODE='P0409'; END IF;
   RETURN m;
 END IF;
 PERFORM dispatch_auth.team_guard(cid);
 IF action='invite' THEN
   SELECT id INTO target FROM dispatch.users WHERE email=data->>'email' AND status='active' AND deleted_at IS NULL;
   IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
   INSERT INTO dispatch.company_members(company_id,user_id,is_owner,is_driver,is_dispatcher,can_bid,status)
    VALUES(cid,target,own,drv,dsp,bid,'invited') ON CONFLICT(company_id,user_id)
    DO UPDATE SET status='invited',is_owner=own,is_driver=drv,is_dispatcher=dsp,can_bid=bid
    WHERE dispatch.company_members.status='revoked' RETURNING * INTO m;
   IF NOT FOUND THEN RAISE EXCEPTION 'Already invited' USING ERRCODE='P0409'; END IF;
   RETURN m;
 END IF;
 SELECT * INTO m FROM dispatch.company_members WHERE company_id=cid AND id=mid AND status<>'revoked' FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 IF m.status='active' AND m.is_owner AND (action='revoke' OR NOT own) AND NOT EXISTS (
    SELECT FROM dispatch.company_members a JOIN dispatch.users u ON u.id=a.user_id
    WHERE a.company_id=cid AND a.id<>mid AND a.is_owner AND a.status='active' AND u.status='active' AND u.deleted_at IS NULL
 ) THEN RAISE EXCEPTION 'Last owner' USING ERRCODE='P0409'; END IF;
 IF (action='revoke' OR NOT drv) AND EXISTS (
    SELECT FROM dispatch.assignments a JOIN dispatch.drivers d ON d.id=a.driver_id AND d.company_id=a.company_id
    WHERE a.company_id=cid AND d.user_id=m.user_id AND a.status IN ('reserved','acknowledged','working')
 ) THEN RAISE EXCEPTION 'Assigned driver' USING ERRCODE='P0409'; END IF;
 IF action='revoke' THEN
   UPDATE dispatch.company_members SET status='revoked' WHERE id=mid AND company_id=cid RETURNING * INTO m;
 ELSIF action='replace' THEN
   UPDATE dispatch.company_members SET is_owner=own,is_driver=drv,is_dispatcher=dsp,can_bid=bid
     WHERE id=mid AND company_id=cid RETURNING * INTO m;
 ELSE RAISE EXCEPTION 'Invalid operation' USING ERRCODE='P0403';
 END IF;
 RETURN m;
END $$;

CREATE FUNCTION dispatch_auth.previous_result(op text, retry uuid, fingerprint text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE prior dispatch.idempotency_keys;
BEGIN
 PERFORM pg_advisory_xact_lock(hashtextextended(dispatch.actor()::text || op || retry::text,0));
 SELECT * INTO prior FROM dispatch.idempotency_keys WHERE actor_id=dispatch.actor() AND operation=op AND retry_key=retry FOR UPDATE;
 IF FOUND AND prior.expires_at<=now() THEN DELETE FROM dispatch.idempotency_keys WHERE id=prior.id; RETURN NULL; END IF;
 IF FOUND AND prior.request_digest<>fingerprint THEN RAISE EXCEPTION 'Idempotency conflict' USING ERRCODE='P0409'; END IF;
 RETURN prior.response;
END $$;

CREATE FUNCTION dispatch_auth.record_result(op text,retry uuid,fingerprint text,cid uuid,target uuid,kind text,payload jsonb)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 INSERT INTO dispatch.idempotency_keys(actor_id,company_id,operation,retry_key,request_digest,result_id,expires_at,response)
 VALUES(dispatch.actor(),cid,op,retry,fingerprint,target,now()+interval '24 hours',payload);
 INSERT INTO dispatch.audit_logs(actor_id,company_id,request_id,action,target_type,target_id,result)
 VALUES(dispatch.actor(),cid,gen_random_uuid(),op,kind,target,'success');
END $$;

REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA dispatch_auth FROM PUBLIC;
