-- Internal helper. Never grant the API arbitrary message creation.
CREATE FUNCTION dispatch.notify_users(scope_id uuid, recipients uuid[], kind text, subject uuid, body text, existing uuid DEFAULT NULL)
RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE eid uuid := existing;
BEGIN
 IF eid IS NULL THEN
   INSERT INTO dispatch.outbox_events(company_id,event_type,resource_id,status)
     VALUES(scope_id,kind,subject,'delivered') RETURNING id INTO eid;
 END IF;
 INSERT INTO dispatch.notifications(company_id,user_id,event_id,message)
 SELECT scope_id,u.id,eid,body FROM dispatch.users u
 WHERE u.id=ANY(recipients) AND u.status='active' AND u.deleted_at IS NULL
 AND (scope_id IS NULL OR EXISTS(SELECT FROM dispatch.company_members m
      WHERE m.company_id=scope_id AND m.user_id=u.id AND m.status='active'))
 ON CONFLICT(event_id,user_id) DO NOTHING;
END $$;
REVOKE EXECUTE ON FUNCTION dispatch.notify_users FROM PUBLIC;

CREATE FUNCTION dispatch.inbox_event() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE cid uuid; uid uuid; buyer uuid; recipients uuid[]; kind text; body text; result text;
BEGIN
 IF TG_TABLE_NAME='offers' THEN
   IF NEW.status='submitted' THEN
     SELECT customer_id INTO buyer FROM dispatch.loads WHERE id=NEW.load_id;
     PERFORM dispatch.notify_users(NULL,ARRAY[buyer],'offer.new',NEW.id,'A transporter submitted an offer for your shipment.');
   ELSIF NEW.status IN ('accepted','declined','cancelled') THEN
     SELECT company_id,user_id INTO cid,uid FROM dispatch.carriers WHERE id=NEW.carrier_id;
     PERFORM dispatch.notify_users(cid,ARRAY[coalesce(uid,NEW.submitted_by)],
       CASE WHEN NEW.status='accepted' THEN 'offer.accepted' ELSE 'offer.rejected' END,NEW.id,
       CASE WHEN NEW.status='accepted' THEN 'Your offer was accepted.'
            WHEN NEW.status='declined' THEN 'Another offer was selected for this shipment.'
            ELSE 'The customer cancelled the shipment. Your offer is closed.' END);
   END IF;
 ELSIF TG_TABLE_NAME='outbox_events' THEN
   SELECT b.customer_id,c.company_id,c.user_id INTO buyer,cid,uid
   FROM dispatch.bookings b JOIN dispatch.carriers c ON c.id=b.carrier_id WHERE b.id=NEW.resource_id;
   IF NOT FOUND THEN RETURN NEW; END IF;
   body:=CASE NEW.event_type
     WHEN 'booking.confirmed' THEN 'Your booking is confirmed.'
     WHEN 'booking.cancellation.approved' THEN 'Your booking was cancelled.'
     WHEN 'booking.cancellation.requested' THEN 'A booking cancellation was requested.'
     WHEN 'booking.cancellation.rejected' THEN 'The booking cancellation request was declined.'
     WHEN 'booking.progress.scheduled' THEN 'A vehicle has been scheduled for your shipment.'
     WHEN 'booking.progress.picked_up' THEN 'Your shipment was picked up.'
     WHEN 'booking.progress.in_transit' THEN 'Your shipment is in transit.'
     WHEN 'booking.progress.delayed' THEN 'Your shipment was delayed.'
     WHEN 'booking.progress.delivered' THEN 'Delivery of your shipment was confirmed.' END;
   IF body IS NULL THEN RETURN NEW; END IF;
   PERFORM dispatch.notify_users(NULL,ARRAY[buyer,uid],NEW.event_type,NEW.resource_id,body,NEW.id);
   IF cid IS NOT NULL AND NEW.event_type NOT LIKE 'booking.progress.%' THEN
     SELECT array_agg(user_id) INTO recipients FROM dispatch.company_members
       WHERE company_id=cid AND status='active' AND (is_owner OR is_dispatcher OR can_bid);
     PERFORM dispatch.notify_users(cid,recipients,NEW.event_type,NEW.id,body);
   END IF;
 ELSIF TG_TABLE_NAME='trip_events' THEN
   cid:=NEW.company_id;
   IF NEW.event='assigned' THEN RETURN NEW; END IF;
   IF NEW.event IN ('in_transit','delay') THEN
     SELECT b.customer_id INTO buyer FROM dispatch.trips t JOIN dispatch.bookings b
       ON b.id=t.booking_id AND b.carrier_id=t.carrier_id
       WHERE t.company_id=cid AND t.id=NEW.trip_id;
     IF buyer IS NOT NULL THEN
       PERFORM dispatch.notify_users(NULL,ARRAY[buyer],'trip.'||NEW.event,NEW.id,
         CASE WHEN NEW.event='delay' THEN 'Your shipment was delayed.' ELSE 'Your shipment is in transit.' END);
     END IF;
   END IF;
   SELECT array_agg(user_id) INTO recipients FROM dispatch.company_members
    WHERE company_id=cid AND status='active' AND (is_owner OR is_dispatcher);
   body:=CASE NEW.event WHEN 'delivered' THEN 'Trip delivery was confirmed.'
          WHEN 'issue_reported' THEN 'A driver reported a trip issue.'
          WHEN 'delay' THEN 'A driver reported a delay.'
          ELSE 'Trip status changed to '||replace(NEW.event,'_',' ')||'.' END;
   PERFORM dispatch.notify_users(cid,recipients,'trip.'||NEW.event,NEW.trip_id,body);
 ELSIF TG_TABLE_NAME='assignments' THEN
   cid:=NEW.company_id;
   SELECT user_id INTO uid FROM dispatch.drivers WHERE company_id=cid AND id=NEW.driver_id;
   SELECT array_agg(user_id) INTO recipients FROM dispatch.company_members
    WHERE company_id=cid AND status='active' AND (is_owner OR is_dispatcher);
   IF NEW.status='reserved' THEN
     -- The existing trip command already notifies the driver.
     PERFORM dispatch.notify_users(cid,array_remove(recipients,uid),'assignment.created',NEW.id,'A vehicle and driver were assigned to a trip.');
   ELSIF NEW.status='cancelled' THEN
     PERFORM dispatch.notify_users(cid,ARRAY[uid],'assignment.cancelled',NEW.id,'Your trip assignment was cancelled.');
   END IF;
 ELSE
   IF TG_TABLE_NAME='drivers' THEN
     cid:=NEW.company_id; uid:=NEW.user_id; result:=NEW.license_status; kind:='driver licence';
   ELSE
     result:=NEW.verification_status;
     IF TG_TABLE_NAME='companies' THEN cid:=NEW.id; kind:='company';
     ELSIF TG_TABLE_NAME='personal_vehicles' THEN uid:=NEW.user_id; kind:='vehicle';
     ELSE cid:=NEW.company_id; kind:='vehicle'; END IF;
   END IF;
   IF result IN ('verified','rejected') THEN
     SELECT array_agg(user_id) INTO recipients FROM dispatch.company_members
        WHERE company_id=cid AND status='active' AND is_owner;
     PERFORM dispatch.notify_users(cid,array_append(recipients,uid),'verification.'||result,NEW.id,
        'Review result for your '||kind||' · '||result||'.');
   END IF;
 END IF;
 RETURN NEW;
END $$;
REVOKE EXECUTE ON FUNCTION dispatch.inbox_event FROM PUBLIC;

CREATE TRIGGER notify_offer AFTER INSERT ON dispatch.offers FOR EACH ROW EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_decision AFTER UPDATE OF status ON dispatch.offers FOR EACH ROW
 WHEN (NEW.status IS DISTINCT FROM OLD.status) EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_booking AFTER INSERT ON dispatch.outbox_events FOR EACH ROW
 WHEN (NEW.company_id IS NULL AND NEW.event_type LIKE 'booking.%') EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_trip AFTER INSERT ON dispatch.trip_events FOR EACH ROW EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_pair AFTER INSERT ON dispatch.assignments FOR EACH ROW EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_cancel AFTER UPDATE OF status ON dispatch.assignments FOR EACH ROW
 WHEN (NEW.status='cancelled' AND NEW.status<>OLD.status) EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_review AFTER UPDATE OF verification_status ON dispatch.companies FOR EACH ROW
 WHEN (NEW.verification_status<>OLD.verification_status) EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_review AFTER UPDATE OF verification_status ON dispatch.vehicles FOR EACH ROW
 WHEN (NEW.verification_status<>OLD.verification_status) EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_review AFTER UPDATE OF verification_status ON dispatch.personal_vehicles FOR EACH ROW
 WHEN (NEW.verification_status<>OLD.verification_status) EXECUTE FUNCTION dispatch.inbox_event();
CREATE TRIGGER notify_review AFTER UPDATE OF license_status ON dispatch.drivers FOR EACH ROW
 WHEN (NEW.license_status<>OLD.license_status) EXECUTE FUNCTION dispatch.inbox_event();

-- Read-only recipient projection and narrow idempotent write. No outbox grants.
CREATE FUNCTION dispatch_auth.my_notices(scope_id uuid)
RETURNS TABLE(id uuid,event_type text,message text,created_at timestamptz,read_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT n.id,e.event_type,n.message,n.created_at,n.read_at
 FROM dispatch.notifications n JOIN dispatch.outbox_events e ON e.id=n.event_id
 WHERE n.user_id=dispatch.actor() AND n.company_id IS NOT DISTINCT FROM scope_id
 AND (scope_id IS NULL OR EXISTS(SELECT FROM dispatch_auth.memberships(dispatch.actor()) m WHERE m.company_id=scope_id))
$$;
CREATE FUNCTION dispatch_auth.read_notice(target uuid) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE scope_id uuid;
BEGIN
 SELECT company_id INTO scope_id FROM dispatch.notifications WHERE id=target AND user_id=dispatch.actor() FOR UPDATE;
 IF NOT FOUND OR (scope_id IS NOT NULL AND NOT EXISTS(
   SELECT FROM dispatch_auth.memberships(dispatch.actor()) m WHERE m.company_id=scope_id))
 THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 UPDATE dispatch.notifications SET read_at=clock_timestamp() WHERE id=target AND user_id=dispatch.actor() AND read_at IS NULL;
 RETURN scope_id;
END $$;
REVOKE EXECUTE ON FUNCTION dispatch_auth.my_notices, dispatch_auth.read_notice FROM PUBLIC;
