ALTER TABLE dispatch.expenses ADD COLUMN notes text, ADD COLUMN receipt jsonb,
 ADD COLUMN superseded_status text,
 ADD CONSTRAINT ck_expenses_history CHECK(superseded_status IS NULL OR
    (status='superseded' AND superseded_status IN ('pending','approved','rejected'))),
 ADD COLUMN correction_reason text, DROP CONSTRAINT ck_expenses_kind,
 ADD CONSTRAINT ck_expenses_kind CHECK(kind IN ('fuel','driver','tolls','maintenance','handling','empty_return','lodging','other')),
 ADD CONSTRAINT ck_expenses_receipt CHECK(receipt IS NULL OR
   (jsonb_typeof(receipt)='object' AND coalesce(receipt->>'sha256','') ~ '^[a-f0-9]{64}$'));
CREATE UNIQUE INDEX uq_active_receipt ON dispatch.expenses(company_id,(receipt ->> 'sha256'))
 WHERE receipt IS NOT NULL AND status IN ('pending','approved');

CREATE FUNCTION dispatch_auth.visible_costs() RETURNS SETOF dispatch.expenses
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT e.* FROM dispatch.expenses e
 WHERE e.company_id=dispatch.workspace() AND dispatch.active_principals()
 AND (dispatch.staff(false) OR (e.submitted_by=dispatch.actor() AND EXISTS(
  SELECT FROM dispatch_auth.my_driving_work() a WHERE a.trip_id=e.trip_id
  AND a.status IN ('reserved','acknowledged','working','completed'))))
$$;

-- Expose only the frozen agreed price or the private contract. Never infer revenue from offers.
CREATE FUNCTION dispatch_auth.trip_revenues()
RETURNS TABLE(trip_id uuid,revenue_pkr numeric)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT t.id, CASE WHEN t.booking_id IS NOT NULL THEN b.agreed_pkr::numeric ELSE j.revenue_pkr::numeric END
 FROM dispatch.trips t
 LEFT JOIN dispatch.bookings b ON b.id=t.booking_id AND b.carrier_id=t.carrier_id
 LEFT JOIN dispatch.internal_jobs j ON j.company_id=t.company_id AND j.id=t.internal_job_id
 WHERE t.company_id=dispatch.workspace() AND dispatch.active_principals() AND dispatch.staff(true)
$$;

CREATE FUNCTION dispatch_auth.cost_command(cmd text,target uuid,p jsonb) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
 cid uuid:=dispatch.workspace(); uid uuid:=dispatch.actor(); tid uuid:=target;
 t dispatch.trips; previous dispatch.expenses; member dispatch.company_members;
 result uuid; attachment jsonb:=nullif(p->'receipt','null'::jsonb);
BEGIN
 IF NOT dispatch.active_principals() THEN RAISE EXCEPTION 'Inactive' USING ERRCODE='P0404'; END IF;
 SELECT * INTO member FROM dispatch.company_members
   WHERE company_id=cid AND user_id=uid AND status='active' FOR SHARE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Not a member' USING ERRCODE='P0404'; END IF;
 IF cmd='decision' AND NOT member.is_owner THEN RAISE EXCEPTION 'Owner only' USING ERRCODE='P0403'; END IF;
 IF cmd IN ('correct','decision') THEN
   SELECT trip_id INTO tid FROM dispatch_auth.visible_costs() WHERE id=target;
 END IF;
 -- Serialize against assignment changes, competing corrections, certification and closure.
 SELECT * INTO t FROM dispatch.trips WHERE company_id=cid AND id=tid FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Unknown trip' USING ERRCODE='P0404'; END IF;
 IF NOT (member.is_dispatcher OR member.is_owner) AND NOT EXISTS(
   SELECT FROM dispatch_auth.my_driving_work() WHERE trip_id=tid
   AND status IN ('reserved','acknowledged','working','completed'))
 THEN RAISE EXCEPTION 'Unknown assignment' USING ERRCODE='P0404'; END IF;
 IF t.status IN ('closed','cancelled') THEN RAISE EXCEPTION 'Locked' USING ERRCODE='P0409'; END IF;
 IF cmd IN ('correct','decision') THEN
   SELECT * INTO previous FROM dispatch.expenses WHERE company_id=cid AND trip_id=tid AND id=target FOR UPDATE;
   IF NOT FOUND OR NOT (member.is_dispatcher OR member.is_owner OR previous.submitted_by=uid)
   THEN RAISE EXCEPTION 'Unknown cost' USING ERRCODE='P0404'; END IF;
   IF previous.status='superseded' OR (cmd='decision' AND previous.status<>'pending')
   THEN RAISE EXCEPTION 'Stale cost' USING ERRCODE='P0409'; END IF;
 END IF;
 IF cmd='decision' THEN
   IF p->>'decision' NOT IN ('approved','rejected') THEN RAISE EXCEPTION 'Decision' USING ERRCODE='P0422'; END IF;
   UPDATE dispatch.expenses SET status=p->>'decision',decided_by=uid,decision_reason=p->>'reason'
    WHERE company_id=cid AND id=target RETURNING id INTO result;
 ELSIF cmd IN ('create','correct') THEN
   IF (p->>'incurred_on')::date>(clock_timestamp() AT TIME ZONE 'Asia/Karachi')::date
   THEN RAISE EXCEPTION 'Future expense' USING ERRCODE='P0422'; END IF;
   IF cmd='correct' THEN
     attachment:=coalesce(attachment,previous.receipt);
     UPDATE dispatch.expenses SET superseded_status=status,status='superseded' WHERE company_id=cid AND id=target;
   END IF;
   INSERT INTO dispatch.expenses(company_id,trip_id,submitted_by,kind,amount_pkr,incurred_on,
     status,notes,receipt,replaces_id,correction_reason)
    VALUES(cid,tid,uid,p->>'kind',(p->>'amount_pkr')::numeric,(p->>'incurred_on')::date,
     'pending',p->>'notes',attachment,previous.id,p->>'reason') RETURNING id INTO result;
 ELSE RAISE EXCEPTION 'Unknown command' USING ERRCODE='P0422'; END IF;
 UPDATE dispatch.trips SET certified_by=NULL,certified_at=NULL WHERE company_id=cid AND id=tid AND certified_at IS NOT NULL;
 RETURN result;
END $$;
REVOKE EXECUTE ON FUNCTION dispatch_auth.visible_costs,dispatch_auth.cost_command,dispatch_auth.trip_revenues FROM PUBLIC;
