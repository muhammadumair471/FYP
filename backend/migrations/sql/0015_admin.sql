ALTER TABLE dispatch.review_cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE dispatch.review_cases FORCE ROW LEVEL SECURITY;
CREATE POLICY migration_admin ON dispatch.review_cases TO CURRENT_USER USING (true) WITH CHECK (true);
CREATE TRIGGER record_change BEFORE UPDATE ON dispatch.review_cases FOR EACH ROW EXECUTE FUNCTION dispatch.touch_record();

CREATE FUNCTION dispatch.is_reviewer() RETURNS boolean LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM dispatch.users u JOIN dispatch.user_roles r ON r.user_id=u.id
 WHERE u.id=dispatch.actor() AND u.status='active' AND u.deleted_at IS NULL AND r.role='admin' AND r.revoked_at IS NULL)
$$;
REVOKE EXECUTE ON FUNCTION dispatch.is_reviewer FROM PUBLIC;

-- Only ready, non-retired upload metadata enters this internal projection.
CREATE VIEW dispatch.review_documents AS
 SELECT id,'vehicle'::text AS category,company_id,NULL::uuid AS owner_id,media_type,size_bytes,expires_on,created_at
 FROM dispatch.vehicle_documents WHERE status='ready' AND deleted_at IS NULL
 UNION ALL SELECT id,'personal_vehicle',NULL,user_id,media_type,size_bytes,expires_on,created_at
 FROM dispatch.personal_vehicle_documents WHERE status='ready' AND deleted_at IS NULL
 UNION ALL SELECT f.id,'driver',f.company_id,d.user_id,f.media_type,f.size_bytes,f.expires_on,f.created_at
 FROM dispatch.driver_documents f JOIN dispatch.drivers d ON d.id=f.driver_id AND d.company_id=f.company_id
 WHERE f.status='ready' AND f.deleted_at IS NULL;
REVOKE ALL ON dispatch.review_documents FROM PUBLIC;

CREATE FUNCTION dispatch_auth.review_rows(bucket text, mine boolean)
RETURNS TABLE(id uuid,subject_type text,display_name text,statement text,status text,created_at timestamptz,decision_reason text,load_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT r.id,r.subject_type,r.display_name,r.statement,r.status,r.created_at,
 CASE WHEN mine THEN NULL ELSE r.decision_reason END,CASE WHEN r.queue='reports' THEN r.subject_id END
 FROM dispatch.review_cases r WHERE r.queue=bucket AND bucket IN ('verifications','reports')
 AND ((mine AND r.applicant=dispatch.actor() AND (r.company_id IS NULL OR EXISTS(
   SELECT FROM dispatch.company_members m JOIN dispatch.companies c ON c.id=m.company_id
   WHERE m.company_id=r.company_id AND m.user_id=dispatch.actor() AND m.is_owner AND m.status='active'
   AND c.status='active' AND c.deleted_at IS NULL))) OR (NOT mine AND dispatch.is_reviewer()))
 UNION ALL
 SELECT d.id,d.category,'Document metadata',concat(d.media_type,' / ',d.size_bytes,' bytes / expiry ',coalesce(d.expires_on::text,'unspecified')),
 coalesce(r.status,'pending'),d.created_at,r.decision_reason,NULL::uuid
 FROM dispatch.review_documents d LEFT JOIN dispatch.review_cases r ON r.queue='documents' AND r.id=d.id
 WHERE bucket='documents' AND NOT mine AND dispatch.is_reviewer()
$$;

CREATE FUNCTION dispatch_auth.open_listings()
RETURNS TABLE(id uuid,goods_category text,weight_kg numeric,pickup_date date,created_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT l.id,l.goods_category,l.weight_kg,l.pickup_date,l.created_at FROM dispatch.loads l
 WHERE dispatch.is_reviewer() AND l.status='open' AND NOT l.legacy_record AND l.pickup_end>statement_timestamp()
 AND NOT EXISTS(SELECT FROM dispatch.bookings b WHERE b.load_id=l.id)
$$;

CREATE FUNCTION dispatch_auth.admin_history()
RETURNS TABLE(id uuid,actor_id uuid,action text,target_type text,target_id uuid,created_at timestamptz,reason text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT a.id,a.actor_id,a.action,a.target_type,a.target_id,a.created_at,a.reason FROM dispatch.audit_logs a
 WHERE dispatch.is_reviewer() AND a.action IN ('admin.approved','admin.rejected','admin.removed') AND a.reason IS NOT NULL
$$;

CREATE FUNCTION dispatch_auth.submit_case(kind text, target uuid, description text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE uid uuid:=dispatch.actor(); label text; cid uuid; result uuid; bucket text:='verifications';
BEGIN
 IF kind='company' THEN
   cid:=target;
   SELECT c.name INTO label FROM dispatch.companies c JOIN dispatch.company_members m ON m.company_id=c.id
    WHERE c.id=cid AND c.status='active' AND c.deleted_at IS NULL AND c.verification_status<>'verified'
    AND m.user_id=uid AND m.is_owner AND m.status='active' FOR UPDATE OF c;
 ELSIF kind='transporter' AND dispatch_auth.personal_access() THEN
   target:=uid;
   SELECT full_name INTO label FROM dispatch.users WHERE id=uid FOR UPDATE;
   IF EXISTS(SELECT FROM dispatch.review_cases WHERE subject_type=kind AND subject_id=uid AND status='approved' AND display_name=label)
   THEN RAISE EXCEPTION 'Already approved' USING ERRCODE='P0409'; END IF;
 ELSIF kind='load' THEN
   bucket:='reports';
   SELECT 'Shipment report' INTO label FROM dispatch.loads WHERE id=target AND status='open' AND NOT legacy_record
    AND pickup_end>statement_timestamp() AND customer_id<>uid FOR UPDATE;
   IF EXISTS(SELECT FROM dispatch.review_cases WHERE queue=bucket AND subject_id=target AND applicant=uid AND status='pending')
   THEN RAISE EXCEPTION 'Duplicate report' USING ERRCODE='P0409'; END IF;
 END IF;
 IF label IS NULL THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 INSERT INTO dispatch.review_cases(queue,subject_type,subject_id,company_id,applicant,display_name,statement)
 VALUES(bucket,kind,target,cid,uid,label,description) RETURNING id INTO result;
 RETURN result;
END $$;

CREATE FUNCTION dispatch_auth.admin_decide(bucket text,target uuid,outcome text,note text,request uuid,fingerprint text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE uid uuid:=dispatch.actor(); r dispatch.review_cases; d dispatch.review_documents; buyer uuid; state text;
BEGIN
 IF NOT dispatch.is_reviewer() THEN RAISE EXCEPTION 'Forbidden' USING ERRCODE='P0403'; END IF;
 IF note IS NULL OR length(btrim(note)) NOT BETWEEN 3 AND 500 OR outcome IS NULL OR
 NOT ((bucket='loads' AND outcome='removed') OR (bucket IN ('verifications','reports','documents') AND outcome IN ('approved','rejected')))
 THEN RAISE EXCEPTION 'Invalid decision' USING ERRCODE='P0422'; END IF;
 IF dispatch_auth.previous_result('review/'||bucket||'/'||target::text,request,fingerprint) IS NOT NULL THEN RETURN; END IF;
 state:=CASE WHEN outcome='approved' THEN 'verified' ELSE 'rejected' END;
 IF bucket='loads' THEN
   SELECT customer_id INTO buyer FROM dispatch.loads WHERE id=target AND NOT legacy_record FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Unknown load' USING ERRCODE='P0404'; END IF;
   IF buyer=uid THEN RAISE EXCEPTION 'Self review' USING ERRCODE='P0403'; END IF;
   UPDATE dispatch.loads SET status='cancelled',cancellation_reason='Removed by marketplace moderation'
     WHERE id=target AND status='open' AND pickup_end>clock_timestamp()
     AND NOT EXISTS(SELECT FROM dispatch.bookings WHERE load_id=target);
   IF NOT FOUND THEN RAISE EXCEPTION 'Closed' USING ERRCODE='P0409'; END IF;
   UPDATE dispatch.offers SET status='cancelled' WHERE load_id=target AND status='submitted';
   PERFORM dispatch.notify_users(NULL,ARRAY[buyer],'load.removed',target,'Your listing was removed by marketplace moderation.');
 ELSE
   IF bucket='documents' THEN
     SELECT * INTO d FROM dispatch.review_documents WHERE id=target;
     IF NOT FOUND THEN RAISE EXCEPTION 'Unknown document' USING ERRCODE='P0404'; END IF;
     INSERT INTO dispatch.review_cases(id,queue,subject_type,subject_id,company_id,applicant,display_name,statement)
      VALUES(target,bucket,d.category,target,d.company_id,d.owner_id,'Document metadata','Metadata review');
   END IF;
   SELECT * INTO r FROM dispatch.review_cases WHERE id=target AND queue=bucket FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Missing' USING ERRCODE='P0404'; END IF;
   IF r.status<>'pending' THEN RAISE EXCEPTION 'Decided' USING ERRCODE='P0409'; END IF;
   IF r.applicant=uid OR EXISTS(SELECT FROM dispatch.company_members WHERE company_id=r.company_id AND user_id=uid AND status='active')
     OR (bucket='reports' AND EXISTS(SELECT FROM dispatch.loads WHERE id=r.subject_id AND customer_id=uid))
   THEN RAISE EXCEPTION 'Self review' USING ERRCODE='P0403'; END IF;
   IF r.subject_type='company' THEN
     UPDATE dispatch.companies SET verification_status=state WHERE id=r.company_id AND name=r.display_name
       AND status='active' AND deleted_at IS NULL AND EXISTS(SELECT FROM dispatch.company_members
       WHERE company_id=r.company_id AND user_id=r.applicant AND is_owner AND status='active');
     IF NOT FOUND AND outcome='approved' THEN RAISE EXCEPTION 'Stale review' USING ERRCODE='P0409'; END IF;
   ELSIF r.subject_type='transporter' THEN
     IF outcome='approved' AND NOT EXISTS(SELECT FROM dispatch.users WHERE id=r.applicant AND full_name=r.display_name AND status='active' AND deleted_at IS NULL FOR SHARE)
     THEN RAISE EXCEPTION 'Stale review' USING ERRCODE='P0409'; END IF;
     PERFORM dispatch.notify_users(NULL,ARRAY[r.applicant],'verification.'||state,target,'Transporter review result: '||state||'.');
   END IF;
   UPDATE dispatch.review_cases SET status=outcome,decision_reason=note WHERE id=target;
 END IF;
 INSERT INTO dispatch.idempotency_keys(actor_id,operation,retry_key,request_digest,result_id,expires_at,response)
 VALUES(uid,'review/'||bucket||'/'||target::text,request,fingerprint,target,now()+interval '24 hours','{}'::jsonb);
 INSERT INTO dispatch.audit_logs(actor_id,request_id,action,target_type,target_id,result,reason)
 VALUES(uid,request,'admin.'||outcome,bucket,target,'success',note);
END $$;
REVOKE EXECUTE ON FUNCTION dispatch_auth.review_rows,dispatch_auth.submit_case,dispatch_auth.admin_decide,
 dispatch_auth.open_listings,dispatch_auth.admin_history FROM PUBLIC;
