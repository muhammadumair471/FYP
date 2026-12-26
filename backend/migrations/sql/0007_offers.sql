-- Keep pre-existing quotations intact. Only new submissions require both estimates.
ALTER TABLE dispatch.offers
 ADD COLUMN currency text NOT NULL DEFAULT 'PKR',
 ADD COLUMN estimated_pickup timestamptz,
 ADD COLUMN estimated_delivery timestamptz,
 ADD CONSTRAINT ck_offers_currency CHECK (currency='PKR'),
 ADD CONSTRAINT ck_offers_estimates CHECK (
    num_nonnulls(estimated_pickup,estimated_delivery)=0 OR
    (num_nonnulls(estimated_pickup,estimated_delivery)=2 AND estimated_pickup < estimated_delivery));
CREATE INDEX offers_compare ON dispatch.offers(load_id,price_pkr,id);

-- An explicit party projection. The API login gets no direct offer table privileges.
CREATE FUNCTION dispatch_auth.quotes(carrier uuid)
RETURNS TABLE(id uuid,load_id uuid,carrier_id uuid,carrier_name text,price_pkr numeric,
 currency text,estimated_pickup timestamptz,estimated_delivery timestamptz,message text,
 revision integer,status text,created_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT o.id,o.load_id,o.carrier_id,coalesce(f.name,u.full_name),o.price_pkr::numeric,
 o.currency,o.estimated_pickup,o.estimated_delivery,o.message,o.revision,
 CASE WHEN o.status='submitted' AND (l.status='expired' OR l.pickup_end<=now())
 THEN 'expired' ELSE o.status END,o.created_at
 FROM dispatch.offers o JOIN dispatch.loads l ON l.id=o.load_id
 JOIN dispatch.carriers c ON c.id=o.carrier_id
 LEFT JOIN dispatch.users u ON u.id=c.user_id
 LEFT JOIN dispatch.companies f ON f.id=c.company_id
 WHERE (carrier IS NULL AND l.customer_id=dispatch.actor() AND dispatch_auth.load_customer())
    OR (carrier IS NOT NULL AND o.carrier_id=carrier AND dispatch_auth.can_represent(carrier))
$$;

CREATE FUNCTION dispatch_auth.write_offer(
 operation text, carrier uuid, shipment uuid, previous uuid, expected integer,
 amount numeric, pickup timestamptz, delivery timestamptz, note text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
 parent dispatch.loads;
 prior dispatch.offers;
 result uuid;
 next_revision integer;
 company uuid;
BEGIN
 IF NOT dispatch_auth.can_represent(carrier) THEN
   RAISE EXCEPTION 'Forbidden' USING ERRCODE='P0403';
 END IF;
 IF operation IN ('revise','withdraw') THEN
    SELECT load_id INTO shipment FROM dispatch.offers WHERE id=previous AND carrier_id=carrier;
    IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404'; END IF;
 ELSIF operation IS DISTINCT FROM 'submit' THEN
    RAISE EXCEPTION 'Invalid action' USING ERRCODE='P0422';
 END IF;

 -- Use the same parent-first order as shipment changes and cancellation.
 SELECT * INTO parent FROM dispatch.loads WHERE id=shipment FOR UPDATE;
 IF NOT FOUND OR parent.status='draft' THEN
    RAISE EXCEPTION 'Unavailable' USING ERRCODE='P0404';
 END IF;
 SELECT company_id INTO company FROM dispatch.carriers WHERE id=carrier;
 IF company IS NOT NULL THEN
    PERFORM 1 FROM dispatch.companies WHERE id=company FOR SHARE;
 END IF;
 IF NOT dispatch_auth.can_represent(carrier) OR parent.customer_id=dispatch.actor() OR EXISTS(
    SELECT FROM dispatch.company_members WHERE company_id=company AND user_id=parent.customer_id AND status='active')
 THEN RAISE EXCEPTION 'Forbidden' USING ERRCODE='P0403'; END IF;
 IF parent.status<>'open' OR parent.pickup_end<=clock_timestamp() OR parent.legacy_record
    OR EXISTS(SELECT FROM dispatch.bookings WHERE load_id=shipment)
 THEN RAISE EXCEPTION 'Load closed' USING ERRCODE='P0409'; END IF;

 SELECT * INTO prior FROM dispatch.offers WHERE load_id=shipment AND carrier_id=carrier
   AND status='submitted' FOR UPDATE;
 IF (operation='submit' AND prior.id IS NOT NULL)
   OR (operation<>'submit' AND (prior.id IS NULL OR prior.id IS DISTINCT FROM previous))
   OR (operation='revise' AND prior.revision IS DISTINCT FROM expected)
 THEN RAISE EXCEPTION 'Duplicate or stale quote' USING ERRCODE='P0409'; END IF;
 IF operation='withdraw' THEN
    UPDATE dispatch.offers SET status='withdrawn' WHERE id=prior.id RETURNING id INTO result;
 ELSE
    -- Reuse discovery eligibility, including actual kg, category and conflicting reservations.
    IF NOT EXISTS(SELECT FROM dispatch_auth.freight(carrier) f WHERE f.id=shipment)
    THEN RAISE EXCEPTION 'Carrier unavailable' USING ERRCODE='P0403'; END IF;
    IF amount IS NULL OR amount<=0 OR amount>=100000000000000 OR amount<>round(amount,2)
       OR pickup IS NULL OR delivery IS NULL OR NOT isfinite(pickup) OR NOT isfinite(delivery)
       OR pickup<parent.pickup_start OR pickup>=parent.pickup_end OR pickup<=clock_timestamp()
       OR delivery<=pickup OR length(note)>1000
    THEN RAISE EXCEPTION 'Invalid quote' USING ERRCODE='P0422'; END IF;
    IF operation='revise' THEN UPDATE dispatch.offers SET status='superseded' WHERE id=prior.id; END IF;
    SELECT coalesce(max(revision),0)+1 INTO next_revision FROM dispatch.offers WHERE load_id=shipment AND carrier_id=carrier;
    INSERT INTO dispatch.offers(load_id,carrier_id,submitted_by,revision,price_pkr,estimated_pickup,estimated_delivery,message,status)
      VALUES(shipment,carrier,dispatch.actor(),next_revision,amount,pickup,delivery,note,'submitted')
      RETURNING id INTO result;
 END IF;
 INSERT INTO dispatch.outbox_events(event_type,resource_id,status)
 VALUES ('offer.'||operation,result,'pending');
 RETURN result;
END $$;
REVOKE EXECUTE ON FUNCTION dispatch_auth.write_offer, dispatch_auth.quotes FROM PUBLIC;
