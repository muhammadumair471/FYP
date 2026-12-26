-- Drivers have no general SELECT policy on trips, rosters or assignments.
CREATE FUNCTION dispatch_auth.my_driving_work()
RETURNS SETOF dispatch.assignments LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT a.* FROM dispatch.assignments a
 JOIN dispatch.drivers d ON d.company_id=a.company_id AND d.id=a.driver_id
 JOIN dispatch.company_members m ON m.company_id=d.company_id AND m.user_id=d.user_id
 WHERE a.company_id=dispatch.workspace() AND d.user_id=dispatch.actor()
 AND dispatch.active_principals() AND m.status='active' AND m.is_driver AND d.deleted_at IS NULL
$$;

CREATE FUNCTION dispatch_auth.my_trip(tid uuid) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('id',t.id,'status',t.status,'vehicle_id',a.vehicle_id,
  'start_at',lower(t.window_),'end_at',upper(t.window_),
  'pickup_id',coalesce(j.pickup_id,l.pickup_id),'destination_id',coalesce(j.destination_id,l.destination_id),
  'weight_kg',coalesce(j.weight_kg,l.weight_kg)::text)
 FROM dispatch_auth.my_driving_work() a JOIN dispatch.trips t ON t.id=a.trip_id AND t.company_id=a.company_id
 LEFT JOIN dispatch.internal_jobs j ON j.company_id=t.company_id AND j.id=t.internal_job_id
 LEFT JOIN dispatch.bookings b ON b.id=t.booking_id AND b.carrier_id=t.carrier_id
 LEFT JOIN dispatch.loads l ON l.id=b.load_id
 WHERE t.id=tid AND a.status IN ('reserved','acknowledged','working','completed')
$$;

CREATE FUNCTION dispatch_auth.trip_command(cmd text,target uuid,p jsonb)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
 cid uuid:=dispatch.workspace(); uid uuid:=dispatch.actor();
 tid uuid:=target; bid uuid:=(p->>'booking_id')::uuid; jid uuid:=(p->>'internal_job_id')::uuid;
 vid uuid:=(p->>'vehicle_id')::uuid; did uuid:=(p->>'driver_id')::uuid;
 starts timestamptz:=(p->>'start_at')::timestamptz; ends timestamptz:=(p->>'end_at')::timestamptz;
 day_pk date:=(starts AT TIME ZONE 'Asia/Karachi')::date;
 span tstzrange; t dispatch.trips; j dispatch.internal_jobs; b dispatch.bookings;
 a dispatch.assignments; v dispatch.vehicles; d dispatch.drivers; e dispatch.trip_events;
 m dispatch.company_members; kg numeric; cat uuid; step text; stamp timestamptz;
 note text:=p->>'reason'; notice uuid; old_driver uuid; next_state text;
BEGIN
 IF NOT dispatch.active_principals() THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 SELECT * INTO m FROM dispatch.company_members WHERE company_id=cid AND user_id=uid AND status='active' FOR SHARE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 IF cmd IN ('ack','event') THEN
   IF NOT m.is_driver THEN RAISE EXCEPTION 'Driver required' USING ERRCODE='P0403'; END IF;
   IF NOT EXISTS (SELECT FROM dispatch_auth.my_driving_work() own
     WHERE (cmd='ack' AND own.id=target) OR (cmd='event' AND own.trip_id=target
      AND own.status IN ('reserved','acknowledged','working','completed')))
   THEN RAISE EXCEPTION 'Unknown driving work' USING ERRCODE='P0404'; END IF;
 ELSIF NOT (m.is_owner OR m.is_dispatcher) OR (cmd IN ('certify','reopen') AND NOT m.is_owner)
 THEN RAISE EXCEPTION 'Staff required' USING ERRCODE='P0403'; END IF;

 IF cmd='job' THEN
   IF (p->>'pickup_date')::date < (now() AT TIME ZONE 'Asia/Karachi')::date
    OR (SELECT count(*) FROM dispatch.locations WHERE status='active' AND id IN
     ((p->>'pickup_id')::uuid,(p->>'destination_id')::uuid))<>2
    OR NOT EXISTS(SELECT FROM dispatch.vehicle_categories WHERE id=(p->>'category_id')::uuid AND status='active')
   THEN RAISE EXCEPTION 'Invalid job' USING ERRCODE='P0422'; END IF;
   INSERT INTO dispatch.internal_jobs(company_id,pickup_id,destination_id,category_id,pickup_date,goods_type,weight_kg,revenue_pkr,status)
    VALUES(cid,(p->>'pickup_id')::uuid,(p->>'destination_id')::uuid,(p->>'category_id')::uuid,
     (p->>'pickup_date')::date,p->>'goods_type',(p->>'weight_kg')::numeric,(p->>'revenue_pkr')::numeric,'open')
    RETURNING * INTO j;
   RETURN jsonb_build_object('id',j.id);
 END IF;

 -- Resolve immutable references first. Booking cancellation uses booking -> trip -> assignment.
 IF cmd IN ('replace','ack') THEN
   SELECT trip_id INTO tid FROM dispatch.assignments WHERE id=target AND company_id=cid;
 END IF;
 IF cmd<>'plan' THEN
   SELECT booking_id,internal_job_id INTO bid,jid FROM dispatch.trips WHERE company_id=cid AND id=tid;
   IF NOT FOUND THEN RAISE EXCEPTION 'Unknown trip' USING ERRCODE='P0404'; END IF;
 END IF;
 IF bid IS NOT NULL THEN
   SELECT x.* INTO b FROM dispatch.bookings x JOIN dispatch.carriers c ON x.carrier_id=c.id
    WHERE x.id=bid AND c.company_id=cid FOR UPDATE OF x;
   IF NOT FOUND THEN RAISE EXCEPTION 'Unknown booking' USING ERRCODE='P0404'; END IF;
   IF b.status='cancelled' OR (cmd='plan' AND b.status<>'confirmed') OR
    (SELECT event FROM dispatch.booking_events WHERE booking_id=bid AND track='cancellation' ORDER BY seq DESC LIMIT 1)='requested'
   THEN RAISE EXCEPTION 'Blocked booking' USING ERRCODE='P0409'; END IF;
   kg:=(b.terms->>'weight_kg')::numeric; cat:=(b.terms->>'category_id')::uuid;
 ELSE
   SELECT * INTO j FROM dispatch.internal_jobs WHERE company_id=cid AND id=jid FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Unknown job' USING ERRCODE='P0404'; END IF;
   IF cmd='plan' AND j.status<>'open' THEN RAISE EXCEPTION 'Already planned' USING ERRCODE='P0409'; END IF;
   kg:=j.weight_kg; cat:=j.category_id;
 END IF;
 IF cmd IN ('plan','reschedule','reserve','replace') THEN
   IF starts IS NULL OR ends IS NULL OR starts>=ends OR starts<=clock_timestamp()
    OR (jid IS NOT NULL AND day_pk<>j.pickup_date)
    OR (bid IS NOT NULL AND NOT coalesce(starts>=(b.terms->>'pickup_start')::timestamptz AND starts<(b.terms->>'pickup_end')::timestamptz,false))
   THEN RAISE EXCEPTION 'Invalid pickup' USING ERRCODE='P0422'; END IF;
   span:=tstzrange(starts,ends,'[)');
 END IF;
 IF cmd='plan' THEN
   INSERT INTO dispatch.trips(company_id,booking_id,carrier_id,internal_job_id,window_,status)
    VALUES(cid,bid,b.carrier_id,jid,span,'planned') RETURNING * INTO t;
   UPDATE dispatch.internal_jobs SET status='planned' WHERE company_id=cid AND id=jid;
   tid:=t.id;
 ELSE
   SELECT * INTO t FROM dispatch.trips WHERE id=tid AND company_id=cid FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Unknown trip' USING ERRCODE='P0404'; END IF;
   SELECT * INTO a FROM dispatch.assignments WHERE company_id=cid AND trip_id=tid
    AND status IN ('reserved','acknowledged','working') FOR UPDATE;
   IF cmd IN ('replace','ack') AND a.id IS DISTINCT FROM target THEN RAISE EXCEPTION 'Stale assignment' USING ERRCODE='P0409'; END IF;
 END IF;
 IF cmd IN ('plan','reschedule') THEN
   IF t.status<>'planned' THEN RAISE EXCEPTION 'Assigned' USING ERRCODE='P0409'; END IF;
   IF cmd='reschedule' THEN UPDATE dispatch.trips SET window_=span WHERE id=tid AND company_id=cid; END IF;
   step:='planned';
 ELSIF cmd IN ('reserve','replace') THEN
   IF (cmd='reserve' AND (t.status<>'planned' OR t.window_<>span))
    OR (cmd='replace' AND t.status NOT IN ('assigned','acknowledged'))
   THEN RAISE EXCEPTION 'Stale plan' USING ERRCODE='P0409'; END IF;
   SELECT * INTO v FROM dispatch.vehicles WHERE company_id=cid AND id=vid AND deleted_at IS NULL FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Unknown truck' USING ERRCODE='P0404'; END IF;
   SELECT * INTO d FROM dispatch.drivers WHERE company_id=cid AND id=did AND deleted_at IS NULL FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Unknown driver' USING ERRCODE='P0404'; END IF;
   PERFORM 1 FROM dispatch.company_members cm JOIN dispatch.users u ON cm.user_id=u.id
    WHERE cm.company_id=cid AND cm.user_id=d.user_id AND cm.status='active' AND cm.is_driver
    AND u.status='active' AND u.deleted_at IS NULL FOR SHARE OF cm,u;
   IF NOT FOUND OR d.status<>'available' OR d.license_status='rejected'
    OR v.status<>'available' OR v.verification_status='rejected'
    OR NOT (v.available_dates @> day_pk AND v.available_dates @> ((ends-interval '1 microsecond') AT TIME ZONE 'Asia/Karachi')::date)
    OR EXISTS(SELECT FROM dispatch.resource_blocks WHERE company_id=cid AND (vehicle_id=vid OR driver_id=did)
        AND status='active' AND window_ && span)
    OR EXISTS(SELECT FROM dispatch.assignments WHERE company_id=cid AND (vehicle_id=vid OR driver_id=did)
        AND status='working' AND upper(window_)<=clock_timestamp())
   THEN RAISE EXCEPTION 'Unavailable resource' USING ERRCODE='P0409'; END IF;
   IF cat IS DISTINCT FROM v.category_id OR kg IS NULL OR kg>v.capacity_kg
    OR NOT EXISTS(SELECT FROM dispatch.vehicle_categories WHERE id=cat AND status='active')
   THEN RAISE EXCEPTION 'Incompatible truck' USING ERRCODE='P0422'; END IF;
   IF cmd='replace' THEN
     old_driver:=a.driver_id;
     UPDATE dispatch.assignments SET status='released' WHERE company_id=cid AND id=a.id;
     INSERT INTO dispatch.outbox_events(company_id,event_type,resource_id,status)
      VALUES(cid,'assignment.released',a.id,'pending') RETURNING id INTO notice;
     INSERT INTO dispatch.notifications(company_id,user_id,event_id,message)
      SELECT cid,user_id,notice,'Your previous assignment was released.' FROM dispatch.drivers WHERE company_id=cid AND id=old_driver;
   END IF;
   INSERT INTO dispatch.assignments(company_id,trip_id,vehicle_id,driver_id,assigned_by,window_,status)
    VALUES(cid,tid,vid,did,uid,span,'reserved') RETURNING * INTO a;
   INSERT INTO dispatch.outbox_events(company_id,event_type,resource_id,status)
    VALUES(cid,'assignment.reserved',a.id,'pending') RETURNING id INTO notice;
   INSERT INTO dispatch.notifications(company_id,user_id,event_id,message)
    VALUES(cid,d.user_id,notice,'A new driving assignment is ready for review.');
   step:='assigned'; next_state:=step;
 ELSIF cmd IN ('ack','event') THEN
   PERFORM 1 FROM dispatch.vehicles WHERE company_id=cid AND id=a.vehicle_id FOR UPDATE;
   PERFORM 1 FROM dispatch.drivers WHERE company_id=cid AND id=a.driver_id AND user_id=uid
    AND status='available' AND deleted_at IS NULL FOR UPDATE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Not assigned' USING ERRCODE='P0404'; END IF;
   IF cmd='ack' THEN
     IF a.status<>'reserved' OR t.status<>'assigned' THEN RAISE EXCEPTION 'Already acknowledged' USING ERRCODE='P0409'; END IF;
     step:='acknowledged';
     UPDATE dispatch.assignments SET status=step WHERE company_id=cid AND id=a.id;
   ELSE
     step:=p->>'event'; stamp:=(p->>'occurred_at')::timestamptz; note:=p->>'notes';
     IF stamp IS NULL OR stamp>clock_timestamp() OR stamp<(SELECT max(occurred_at) FROM dispatch.trip_events WHERE company_id=cid AND trip_id=tid)
     THEN RAISE EXCEPTION 'Invalid timestamp' USING ERRCODE='P0422'; END IF;
     IF step='pickup_started' AND t.status='acknowledged' THEN
       IF EXISTS(SELECT FROM dispatch.assignments WHERE company_id=cid AND status='working'
          AND (driver_id=a.driver_id OR vehicle_id=a.vehicle_id))
       THEN RAISE EXCEPTION 'Resource still working' USING ERRCODE='P0409'; END IF;
       UPDATE dispatch.assignments SET status='working' WHERE company_id=cid AND id=a.id;
     ELSIF step='delivered' AND t.status='in_transit' THEN
       UPDATE dispatch.assignments SET status='completed' WHERE company_id=cid AND id=a.id;
       UPDATE dispatch.internal_jobs SET status='completed' WHERE company_id=cid AND id=jid;
     ELSIF NOT ((step='picked_up' AND t.status='pickup_started') OR (step='in_transit' AND t.status='picked_up') OR
         (step IN ('delay','issue_reported') AND t.status IN ('acknowledged','pickup_started','picked_up','in_transit')))
     THEN RAISE EXCEPTION 'Invalid transition' USING ERRCODE='P0409'; END IF;
   END IF;
   IF step NOT IN ('delay','issue_reported') THEN next_state:=step; END IF;
 ELSIF cmd='cancel' AND jid IS NOT NULL AND t.status IN ('planned','assigned','acknowledged','pickup_started') THEN
   UPDATE dispatch.assignments SET status='cancelled' WHERE company_id=cid AND id=a.id;
   UPDATE dispatch.internal_jobs SET status='cancelled' WHERE company_id=cid AND id=jid;
   step:='cancelled'; next_state:=step;
 ELSIF cmd IN ('certify','close') AND t.status='delivered' THEN
   IF EXISTS(SELECT FROM dispatch.expenses WHERE company_id=cid AND trip_id=tid AND status='pending')
   THEN RAISE EXCEPTION 'Pending expenses' USING ERRCODE='P0409'; END IF;
   IF cmd='certify' THEN
     IF t.certified_at IS NOT NULL THEN RAISE EXCEPTION 'Already certified' USING ERRCODE='P0409'; END IF;
     UPDATE dispatch.trips SET certified_by=uid,certified_at=clock_timestamp() WHERE id=tid AND company_id=cid RETURNING certified_at INTO stamp;
     RETURN jsonb_build_object('trip_id',tid,'certified_at',stamp);
   END IF;
   IF t.certified_at IS NULL OR (jid IS NOT NULL AND j.revenue_pkr IS NULL)
   THEN RAISE EXCEPTION 'Incomplete accounts' USING ERRCODE='P0409'; END IF;
   step:='closed'; next_state:=step;
 ELSIF cmd='reopen' AND t.status='closed' THEN
   UPDATE dispatch.trips SET status='delivered',certified_at=NULL,certified_by=NULL WHERE id=tid AND company_id=cid;
   step:='reopened';
 ELSE RAISE EXCEPTION 'Invalid transition' USING ERRCODE='P0409'; END IF;

 IF next_state IS NOT NULL THEN
   UPDATE dispatch.trips SET status=next_state,window_=coalesce(span,t.window_) WHERE id=tid AND company_id=cid;
 END IF;
 INSERT INTO dispatch.trip_events(company_id,trip_id,actor_id,event,occurred_at,notes,proof)
 VALUES(cid,tid,uid,step,coalesce(stamp,clock_timestamp()),note,NULLIF(p->'proof','null'::jsonb)) RETURNING * INTO e;
 IF cmd='event' THEN
   RETURN jsonb_build_object('id',e.id,'trip_id',tid,'event',step,'occurred_at',stamp,'notes',note,'proof',e.proof);
 END IF;
 RETURN jsonb_build_object('id',CASE WHEN cmd IN ('reserve','replace','ack') THEN a.id ELSE tid END);
END $$;
REVOKE EXECUTE ON FUNCTION dispatch_auth.trip_command,dispatch_auth.my_trip,dispatch_auth.my_driving_work FROM PUBLIC;
