-- Never select customer text, exact stops, budget, images or other carrier quotes.
CREATE FUNCTION dispatch_auth.return_snapshot(tid uuid, deadline timestamptz, remaining numeric)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
WITH current_run AS (
 SELECT t.company_id AS cid,c.id AS carrier,a.id AS aid,v.id AS vid,d.id AS did,
        v.category_id AS cat,v.capacity_kg AS kg,v.available_dates AS dates,
        coalesce(j.pickup_id,(b.terms->>'pickup_id')::uuid) AS home,
        coalesce(j.destination_id,(b.terms->>'destination_id')::uuid) AS origin,
        greatest(statement_timestamp(),upper(a.window_),upper(t.window_)) AS ready
 FROM dispatch.trips t
 JOIN dispatch.carriers c ON c.company_id=t.company_id AND c.status='active'
 JOIN dispatch.assignments a ON a.trip_id=t.id AND a.company_id=t.company_id
 JOIN dispatch.vehicles v ON v.company_id=t.company_id AND v.id=a.vehicle_id
 JOIN dispatch.drivers d ON d.company_id=t.company_id AND d.id=a.driver_id
 JOIN dispatch.users u ON u.id=d.user_id AND u.status='active' AND u.deleted_at IS NULL
 JOIN dispatch.company_members m ON m.company_id=t.company_id AND m.user_id=u.id AND m.status='active' AND m.is_driver
 LEFT JOIN dispatch.internal_jobs j ON j.company_id=t.company_id AND j.id=t.internal_job_id
 LEFT JOIN dispatch.bookings b ON b.id=t.booking_id AND b.carrier_id=c.id
 WHERE t.id=tid AND t.company_id=dispatch.workspace() AND dispatch.active_principals()
 AND dispatch.staff(false) AND dispatch_auth.can_represent(c.id)
 AND ((t.status='in_transit' AND a.status='working') OR (t.status='delivered' AND a.status='completed'))
 AND NOT EXISTS (SELECT FROM dispatch.assignments newer
    WHERE newer.company_id=t.company_id AND newer.vehicle_id=v.id AND newer.status='completed'
      AND upper(newer.window_)>upper(a.window_))
 AND v.status='available' AND v.deleted_at IS NULL AND v.verification_status<>'rejected'
 AND d.status='available' AND d.deleted_at IS NULL AND d.license_status<>'rejected'
), plan AS (
 SELECT r.*,least(deadline, upper(dates)::timestamp AT TIME ZONE 'Asia/Karachi',
    (SELECT min(CASE WHEN a.status='working' THEN r.ready ELSE lower(a.window_) END)
     FROM dispatch.assignments a WHERE a.company_id=r.cid AND a.id<>r.aid
       AND (a.vehicle_id=r.vid OR a.driver_id=r.did)
       AND (a.status='working' OR (a.status IN ('reserved','acknowledged') AND upper(a.window_)>r.ready))),
    (SELECT min(lower(z.window_)) FROM dispatch.resource_blocks z WHERE z.company_id=r.cid
       AND (z.vehicle_id=r.vid OR z.driver_id=r.did) AND z.status='active' AND upper(z.window_)>r.ready)
 ) AS cutoff
 FROM current_run r WHERE dates @> (ready AT TIME ZONE 'Asia/Karachi')::date
)
SELECT jsonb_build_object('home',p.home,'origin',p.origin,'ready',p.ready,'cutoff',p.cutoff,
 'capacity',p.kg::text,'loads',coalesce((SELECT jsonb_agg(to_jsonb(f)) FROM (
 SELECT l.id,l.pickup_id,l.destination_id,l.pickup_start,l.pickup_end,l.weight_kg::text AS weight
 FROM dispatch_auth.freight(p.carrier) l
 JOIN dispatch.locations src ON src.id=l.pickup_id AND src.status='active'
 JOIN dispatch.locations dst ON dst.id=l.destination_id AND dst.status='active'
 WHERE l.category_id=p.cat AND l.weight_kg<=least(remaining,p.kg) AND l.pickup_id<>l.destination_id
 AND l.pickup_end>p.ready AND l.pickup_start<p.cutoff AND l.pickup_end>statement_timestamp()
 AND NOT EXISTS(SELECT FROM dispatch.bookings k WHERE k.load_id=l.id)
 AND NOT EXISTS(SELECT FROM dispatch.offers o WHERE o.load_id=l.id AND o.carrier_id=p.carrier AND o.status='submitted')
 ORDER BY (l.pickup_id=p.origin AND l.destination_id=p.home) DESC,
          (l.pickup_id=p.origin) DESC,l.pickup_start,l.id LIMIT 101
 ) f),'[]'::jsonb))
FROM plan p
$$;
REVOKE EXECUTE ON FUNCTION dispatch_auth.return_snapshot(uuid,timestamptz,numeric) FROM PUBLIC;
