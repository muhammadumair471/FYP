ALTER TABLE dispatch.bookings ADD COLUMN payment_mode text NOT NULL DEFAULT 'offline_direct'
 CONSTRAINT ck_bookings_payment_mode CHECK (payment_mode='offline_direct');

-- The trusted API login has execute access only. Read the current mandate on every request.
CREATE FUNCTION dispatch_auth.party_bookings(carrier uuid)
RETURNS TABLE(id uuid,load_id uuid,offer_id uuid,carrier_id uuid,agreed_pkr numeric,terms jsonb,
 status text,payment_mode text,arrangement text,cancellation text,created_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT b.id,b.load_id,b.offer_id,b.carrier_id,b.agreed_pkr::numeric,b.terms,b.status,b.payment_mode,
 CASE WHEN a.event IN ('proposed','agreed') THEN a.event ELSE 'unarranged' END,
 CASE WHEN c.event IN ('requested','approved') THEN c.event ELSE 'none' END,b.created_at
 FROM dispatch.bookings b
 LEFT JOIN LATERAL (SELECT event FROM dispatch.booking_events WHERE booking_id=b.id AND track='arrangement' ORDER BY seq DESC LIMIT 1) a ON true
 LEFT JOIN LATERAL (SELECT event FROM dispatch.booking_events WHERE booking_id=b.id AND track='cancellation' ORDER BY seq DESC LIMIT 1) c ON true
 WHERE (carrier IS NULL AND b.customer_id=dispatch.actor() AND dispatch_auth.load_customer())
    OR (carrier=b.carrier_id AND dispatch_auth.can_represent(carrier))
$$;

CREATE FUNCTION dispatch_auth.party_history(carrier uuid,bid uuid)
RETURNS TABLE(id uuid,seq integer,party text,track text,event text,summary text,created_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT e.id,e.seq,e.party,e.track,e.event,e.summary,e.created_at FROM dispatch.booking_events e
 WHERE e.booking_id=bid AND EXISTS(SELECT FROM dispatch_auth.party_bookings(carrier) b WHERE b.id=bid)
$$;

CREATE FUNCTION dispatch_auth.accept_offer(lid uuid,oid uuid,reviewed integer,price numeric)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE l dispatch.loads; o dispatch.offers; c dispatch.carriers; bid uuid; pickup_slot tstzrange;
BEGIN
 IF NOT dispatch_auth.load_customer() THEN RAISE EXCEPTION 'Denied' USING ERRCODE='P0403'; END IF;
 -- Same first lock as submit, revise, withdraw, update and cancel.
 SELECT * INTO l FROM dispatch.loads WHERE id=lid AND customer_id=dispatch.actor() FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 IF l.status='booked' OR EXISTS(SELECT FROM dispatch.bookings WHERE load_id=lid)
 THEN RAISE EXCEPTION 'Already booked' USING ERRCODE='P0410'; END IF;
 IF l.status<>'open' OR l.legacy_record OR l.pickup_end<=clock_timestamp()
 THEN RAISE EXCEPTION 'Closed' USING ERRCODE='P0409'; END IF;
 PERFORM 1 FROM dispatch.offers WHERE load_id=lid AND status='submitted' ORDER BY id FOR UPDATE;
 SELECT * INTO o FROM dispatch.offers WHERE id=oid AND load_id=lid;
 IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 IF o.status<>'submitted' OR o.revision IS DISTINCT FROM reviewed OR o.price_pkr IS DISTINCT FROM price
    OR o.estimated_pickup IS NULL OR o.estimated_pickup<l.pickup_start OR o.estimated_pickup>=l.pickup_end
 THEN RAISE EXCEPTION 'Stale quote' USING ERRCODE='P0411'; END IF;

 SELECT * INTO c FROM dispatch.carriers WHERE id=o.carrier_id AND status='active' FOR SHARE;
 IF NOT FOUND OR o.submitted_by=l.customer_id OR c.user_id=l.customer_id
 THEN RAISE EXCEPTION 'Invalid carrier' USING ERRCODE='P0409'; END IF;
 IF c.company_id IS NOT NULL THEN
   PERFORM 1 FROM dispatch.companies WHERE id=c.company_id AND status='active' AND deleted_at IS NULL FOR SHARE;
   IF NOT FOUND OR EXISTS(SELECT FROM dispatch.company_members m WHERE m.company_id=c.company_id AND m.user_id=l.customer_id AND m.status='active')
   THEN RAISE EXCEPTION 'Invalid company' USING ERRCODE='P0409'; END IF;
   PERFORM 1 FROM dispatch.company_members m WHERE m.user_id=o.submitted_by AND m.company_id=c.company_id
     AND m.can_bid AND m.status='active' FOR SHARE;
   IF NOT FOUND THEN RAISE EXCEPTION 'Mandate revoked' USING ERRCODE='P0409'; END IF;
 ELSIF c.user_id IS DISTINCT FROM o.submitted_by THEN RAISE EXCEPTION 'Wrong carrier' USING ERRCODE='P0409';
 END IF;
 PERFORM 1 FROM dispatch.users u JOIN dispatch.user_roles r ON u.id=r.user_id
 WHERE u.id=o.submitted_by AND u.status='active' AND u.deleted_at IS NULL AND r.role='transporter' AND r.revoked_at IS NULL FOR SHARE OF u,r;
 IF NOT FOUND OR NOT EXISTS(SELECT FROM dispatch.vehicle_categories WHERE id=l.category_id AND status='active')
 THEN RAISE EXCEPTION 'Ineligible' USING ERRCODE='P0409'; END IF;

 -- A quote specifies a carrier, not a truck. Lock one qualifying vehicle only until commit.
 pickup_slot:=tstzrange(l.pickup_start,l.pickup_end,'[)');
 IF c.user_id IS NOT NULL THEN
   PERFORM v.id FROM dispatch.personal_vehicles v WHERE v.user_id=c.user_id AND v.deleted_at IS NULL
    AND v.status='available' AND v.category_id=l.category_id AND v.capacity_kg>=l.weight_kg
    AND v.available_dates @> (o.estimated_pickup AT TIME ZONE 'Asia/Karachi')::date
    AND NOT EXISTS(SELECT FROM dispatch.personal_services s WHERE s.vehicle_id=v.id
     AND s.status IN ('scheduled','in_transit') AND s.window_ && pickup_slot)
    ORDER BY v.id LIMIT 1 FOR SHARE;
 ELSE
   PERFORM v.id FROM dispatch.vehicles v WHERE v.company_id=c.company_id AND v.deleted_at IS NULL
    AND v.status='available' AND v.category_id=l.category_id AND v.capacity_kg>=l.weight_kg
    AND v.available_dates @> (o.estimated_pickup AT TIME ZONE 'Asia/Karachi')::date
    AND NOT EXISTS(SELECT FROM dispatch.assignments a WHERE a.vehicle_id=v.id AND a.status IN ('reserved','acknowledged','working') AND a.window_ && pickup_slot)
    AND NOT EXISTS(SELECT FROM dispatch.resource_blocks r WHERE r.vehicle_id=v.id AND r.status='active' AND r.window_ && pickup_slot)
    ORDER BY v.id LIMIT 1 FOR SHARE;
 END IF;
 IF NOT FOUND OR o.estimated_pickup<=clock_timestamp() THEN RAISE EXCEPTION 'Availability changed' USING ERRCODE='P0409'; END IF;
 UPDATE dispatch.offers SET status=CASE WHEN id=oid THEN 'accepted' ELSE 'declined' END
   WHERE load_id=lid AND status='submitted';
 UPDATE dispatch.loads SET status='booked' WHERE id=lid;
 INSERT INTO dispatch.bookings(load_id,customer_id,offer_id,carrier_id,agreed_pkr,status,terms)
 VALUES(lid,l.customer_id,oid,c.id,o.price_pkr,'confirmed',jsonb_build_object(
   'pickup_id',l.pickup_id,'destination_id',l.destination_id,'pickup_date',l.pickup_date,
   'pickup_start',l.pickup_start,'pickup_end',l.pickup_end,'goods_category',l.goods_category,
   'weight_kg',l.weight_kg::text,'category_id',l.category_id,'dimensions_cm',l.dimensions_cm,
   'estimated_pickup',o.estimated_pickup,'estimated_delivery',o.estimated_delivery,
   'revision',o.revision,'currency',o.currency)) RETURNING id INTO bid;
 INSERT INTO dispatch.booking_events(booking_id,seq,actor_id,party,track,event)
   VALUES(bid,1,dispatch.actor(),'customer','progress','confirmed');
 INSERT INTO dispatch.outbox_events(event_type,resource_id,status) VALUES('booking.confirmed',bid,'pending');
 RETURN bid;
END $$;

CREATE FUNCTION dispatch_auth.booking_action(bid uuid,carrier uuid,channel text,step text,description text,
 vehicle uuid,starts timestamptz,ends timestamptz)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE b dispatch.bookings; last_cancel dispatch.booking_events; last_terms dispatch.booking_events;
 actor_party text; result uuid; next_seq integer; job dispatch.trips;
BEGIN
 SELECT * INTO b FROM dispatch.bookings WHERE id=bid AND
 ((carrier IS NULL AND customer_id=dispatch.actor() AND dispatch_auth.load_customer())
 OR (carrier_id=carrier AND dispatch_auth.can_represent(carrier))) FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 actor_party:=CASE WHEN carrier IS NULL THEN 'customer' ELSE 'carrier' END;
 SELECT * INTO last_cancel FROM dispatch.booking_events WHERE booking_id=bid AND track='cancellation' ORDER BY seq DESC LIMIT 1;
 IF b.status='cancelled' THEN RAISE EXCEPTION 'Cancelled' USING ERRCODE='P0409'; END IF;
 IF channel='arrangement' THEN
   SELECT * INTO last_terms FROM dispatch.booking_events WHERE booking_id=bid AND track='arrangement' ORDER BY seq DESC LIMIT 1;
   IF step='proposed' THEN
     IF last_terms.event IN ('agreed','proposed') THEN RAISE EXCEPTION 'Existing terms' USING ERRCODE='P0409'; END IF;
   ELSIF step IN ('agreed','rejected') THEN
     IF last_terms.event IS DISTINCT FROM 'proposed' THEN RAISE EXCEPTION 'No proposal' USING ERRCODE='P0409'; END IF;
     IF last_terms.party=actor_party THEN RAISE EXCEPTION 'Opposite party required' USING ERRCODE='P0403'; END IF;
   ELSE RAISE EXCEPTION 'Invalid event' USING ERRCODE='P0422'; END IF;
 ELSIF channel='cancellation' THEN
   SELECT * INTO job FROM dispatch.trips WHERE booking_id=bid FOR UPDATE;
   IF b.status NOT IN ('confirmed','scheduled') OR job.status IN ('picked_up','in_transit','delivered','closed')
    OR EXISTS(SELECT FROM dispatch.personal_services WHERE booking_id=bid AND status IN ('in_transit','delivered'))
   THEN RAISE EXCEPTION 'Already started' USING ERRCODE='P0409'; END IF;
   IF step='requested' THEN
     IF last_cancel.event='requested' THEN RAISE EXCEPTION 'Pending' USING ERRCODE='P0409'; END IF;
   ELSIF step IN ('approved','rejected') THEN
     IF last_cancel.event IS DISTINCT FROM 'requested' THEN RAISE EXCEPTION 'No request' USING ERRCODE='P0409'; END IF;
     IF last_cancel.party=actor_party THEN RAISE EXCEPTION 'Opposite party required' USING ERRCODE='P0403'; END IF;
     IF step='approved' THEN
       UPDATE dispatch.personal_services SET status='cancelled' WHERE booking_id=bid AND status='scheduled';
       UPDATE dispatch.assignments SET status='cancelled' WHERE trip_id=job.id AND company_id=job.company_id
         AND status IN ('reserved','acknowledged','working');
       UPDATE dispatch.trips SET status='cancelled' WHERE id=job.id;
       UPDATE dispatch.bookings SET status='cancelled' WHERE id=bid;
       UPDATE dispatch.loads SET status='cancelled' WHERE id=b.load_id;
     END IF;
   ELSE RAISE EXCEPTION 'Invalid event' USING ERRCODE='P0422'; END IF;
 ELSIF channel='progress' THEN
   IF carrier IS NULL OR NOT EXISTS(SELECT FROM dispatch.carriers WHERE id=carrier AND user_id=dispatch.actor())
   THEN RAISE EXCEPTION 'Personal carrier required' USING ERRCODE='P0403'; END IF;
   IF last_cancel.event='requested' OR b.status='delivered' THEN RAISE EXCEPTION 'Blocked' USING ERRCODE='P0409'; END IF;
   IF step='scheduled' AND b.status='confirmed' THEN
     IF starts IS NULL OR ends IS NULL OR starts>=ends OR starts<=clock_timestamp()
      OR starts<(b.terms->>'pickup_start')::timestamptz OR starts>=(b.terms->>'pickup_end')::timestamptz
     THEN RAISE EXCEPTION 'Invalid time' USING ERRCODE='P0422'; END IF;
     PERFORM 1 FROM dispatch.personal_vehicles v WHERE v.id=vehicle AND v.user_id=dispatch.actor()
       AND v.deleted_at IS NULL AND v.status='available' AND v.category_id=(b.terms->>'category_id')::uuid
       AND v.capacity_kg>=(b.terms->>'weight_kg')::numeric
       AND v.available_dates @> (starts AT TIME ZONE 'Asia/Karachi')::date
       AND v.available_dates @> ((ends-interval '1 microsecond') AT TIME ZONE 'Asia/Karachi')::date FOR UPDATE;
     IF NOT FOUND THEN RAISE EXCEPTION 'Vehicle unavailable' USING ERRCODE='P0409'; END IF;
     INSERT INTO dispatch.personal_services(booking_id,carrier_id,user_id,vehicle_id,window_,status)
       VALUES(bid,carrier,dispatch.actor(),vehicle,tstzrange(starts,ends,'[)'),'scheduled');
     UPDATE dispatch.bookings SET status='scheduled' WHERE id=bid;
   ELSIF (step='in_transit' AND b.status='scheduled') OR (step='delivered' AND b.status='in_transit') THEN
     UPDATE dispatch.personal_services SET status=step WHERE booking_id=bid AND status=b.status;
     IF NOT FOUND THEN RAISE EXCEPTION 'Missing reservation' USING ERRCODE='P0409'; END IF;
     UPDATE dispatch.bookings SET status=step WHERE id=bid;
   ELSIF step<>'delayed' OR b.status NOT IN ('scheduled','in_transit') THEN
     RAISE EXCEPTION 'Invalid transition' USING ERRCODE='P0409';
   END IF;
 ELSE RAISE EXCEPTION 'Unknown track' USING ERRCODE='P0422'; END IF;
 SELECT coalesce(max(seq),0)+1 INTO next_seq FROM dispatch.booking_events WHERE booking_id=bid;
 INSERT INTO dispatch.booking_events(booking_id,seq,actor_id,party,track,event,summary)
   VALUES(bid,next_seq,dispatch.actor(),actor_party,channel,step,description) RETURNING id INTO result;
 INSERT INTO dispatch.outbox_events(event_type,resource_id,status) VALUES('booking.'||channel||'.'||step,bid,'pending');
 RETURN result;
END $$;

-- Private dispatch owns company progress. Only coarse milestones cross into the shared history.
CREATE FUNCTION dispatch.sync_booked_trip() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE b dispatch.bookings; milestone text; next_status text;
BEGIN
 IF NEW.booking_id IS NULL OR NEW.status='cancelled' THEN RETURN NEW; END IF;
 SELECT * INTO b FROM dispatch.bookings WHERE id=NEW.booking_id AND carrier_id=NEW.carrier_id FOR UPDATE;
 IF NOT FOUND OR b.status='cancelled' OR EXISTS(
   SELECT FROM (SELECT event FROM dispatch.booking_events WHERE booking_id=b.id AND track='cancellation'
     ORDER BY seq DESC LIMIT 1) pending WHERE event='requested')
 THEN RAISE EXCEPTION 'Booking blocked' USING ERRCODE='P0409'; END IF;
 IF NEW.status='assigned' AND b.status='confirmed' THEN milestone:='scheduled'; next_status:='scheduled';
 ELSIF NEW.status IN ('picked_up','in_transit') AND b.status='scheduled' THEN milestone:=NEW.status; next_status:='in_transit';
 ELSIF NEW.status='delivered' AND b.status='in_transit' THEN milestone:='delivered'; next_status:='delivered';
 ELSIF NEW.status IN ('picked_up','in_transit','delivered') AND b.status NOT IN ('in_transit','delivered')
 THEN RAISE EXCEPTION 'Invalid trip transition' USING ERRCODE='P0409';
 ELSE RETURN NEW; END IF;
 UPDATE dispatch.bookings SET status=next_status WHERE id=b.id;
 INSERT INTO dispatch.booking_events(booking_id,seq,actor_id,party,track,event)
 SELECT b.id,coalesce(max(seq),0)+1,dispatch.actor(),'carrier','progress',milestone
 FROM dispatch.booking_events WHERE booking_id=b.id;
 INSERT INTO dispatch.outbox_events(event_type,resource_id,status) VALUES('booking.progress.'||milestone,b.id,'pending');
 RETURN NEW;
END $$;
CREATE TRIGGER sync_booked_trip AFTER INSERT OR UPDATE OF status ON dispatch.trips
 FOR EACH ROW EXECUTE FUNCTION dispatch.sync_booked_trip();
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA dispatch_auth FROM PUBLIC;
