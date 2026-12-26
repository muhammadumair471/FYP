-- A single statement snapshot. No new table grants or private contact fields.
CREATE FUNCTION dispatch_auth.match_snapshot(tid uuid) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
WITH plan AS (
 SELECT t.company_id AS cid, lower(t.window_) AS starts, upper(t.window_) AS ends,
        t.window_ AS span, statement_timestamp() AS checked,
        coalesce(j.category_id,(b.terms->>'category_id')::uuid) AS cat,
        coalesce(j.pickup_id,(b.terms->>'pickup_id')::uuid) AS origin,
        coalesce(j.destination_id,(b.terms->>'destination_id')::uuid) AS dest,
        coalesce(j.weight_kg::text,b.terms->>'weight_kg') AS kg
 FROM dispatch.trips t
 JOIN dispatch.carriers c ON c.company_id=t.company_id AND c.status='active'
 LEFT JOIN dispatch.internal_jobs j ON j.company_id=t.company_id AND j.id=t.internal_job_id
 LEFT JOIN dispatch.bookings b ON b.id=t.booking_id AND b.carrier_id=c.id
 WHERE t.company_id=dispatch.workspace() AND t.id=tid AND t.status='planned'
   AND dispatch.active_principals() AND dispatch.staff(false)
   AND NOT EXISTS (SELECT FROM dispatch.assignments a WHERE a.company_id=t.company_id
                   AND a.trip_id=t.id AND a.status IN ('reserved','acknowledged','working'))
   AND ((j.status='planned' AND (lower(t.window_) AT TIME ZONE 'Asia/Karachi')::date=j.pickup_date)
     OR (b.status='confirmed' AND lower(t.window_) >= (b.terms->>'pickup_start')::timestamptz
         AND lower(t.window_) < (b.terms->>'pickup_end')::timestamptz
         AND (SELECT e.event FROM dispatch.booking_events e WHERE e.booking_id=b.id
              AND e.track='cancellation' ORDER BY seq DESC LIMIT 1) IS DISTINCT FROM 'requested'))
), busy AS (
 SELECT a.vehicle_id,a.driver_id,a.window_ AS slot,a.status='working' AS working
 FROM dispatch.assignments a JOIN plan p ON p.cid=a.company_id
 WHERE a.status IN ('reserved','acknowledged','working')
 UNION ALL
 SELECT r.vehicle_id,r.driver_id,r.window_,false
 FROM dispatch.resource_blocks r JOIN plan p ON p.cid=r.company_id WHERE r.status='active'
), trucks AS (
 SELECT v.id, v.capacity_kg::text AS capacity, v.category_id AS category, v.city_id AS city,
   greatest(p.checked,lower(v.available_dates)::timestamp AT TIME ZONE 'Asia/Karachi',
     (SELECT max(upper(slot)) FROM busy WHERE vehicle_id=v.id AND upper(slot)<=p.starts)) AS ready
 FROM plan p JOIN dispatch.vehicles v ON v.company_id=p.cid
 JOIN dispatch.locations l ON l.id=v.city_id AND l.status='active'
 WHERE v.status='available' AND v.deleted_at IS NULL AND v.verification_status<>'rejected'
   AND v.available_dates @> (p.starts AT TIME ZONE 'Asia/Karachi')::date
   AND v.available_dates @> ((p.ends-interval '1 microsecond') AT TIME ZONE 'Asia/Karachi')::date
   AND NOT EXISTS (SELECT FROM busy WHERE vehicle_id=v.id AND (working OR slot && p.span))
), drivers AS (
 SELECT d.id, greatest(p.checked,
    (SELECT max(upper(slot)) FROM busy WHERE driver_id=d.id AND upper(slot)<=p.starts)) AS ready
 FROM plan p JOIN dispatch.drivers d ON d.company_id=p.cid
 JOIN dispatch.company_members m ON m.company_id=p.cid AND m.user_id=d.user_id
 JOIN dispatch.users u ON u.id=d.user_id
 WHERE d.status='available' AND d.deleted_at IS NULL AND d.license_status<>'rejected'
   AND m.status='active' AND m.is_driver AND u.status='active' AND u.deleted_at IS NULL
   AND NOT EXISTS (SELECT FROM busy WHERE driver_id=d.id AND (working OR slot && p.span))
)
SELECT jsonb_build_object(
 'start',p.starts,'end',p.ends,'checked_at',p.checked,
 'pickup',src.id,'destination',dst.id,'weight',p.kg,'category',cat.id,
 'trucks',coalesce((SELECT jsonb_agg(to_jsonb(t)) FROM trucks t),'[]'::jsonb),
 'drivers',coalesce((SELECT jsonb_agg(to_jsonb(d)) FROM drivers d),'[]'::jsonb))
FROM plan p
LEFT JOIN dispatch.locations src ON src.id=p.origin AND src.status='active'
LEFT JOIN dispatch.locations dst ON dst.id=p.dest AND dst.status='active'
LEFT JOIN dispatch.vehicle_categories cat ON cat.id=p.cat AND cat.status='active'
$$;
REVOKE EXECUTE ON FUNCTION dispatch_auth.match_snapshot(uuid) FROM PUBLIC;
