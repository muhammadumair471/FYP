# Private fleet dispatch

[API routes](app/trips/router.py) use the prefix /api/v1/companies/{company_id}. Sign in with a bearer token. Send a UUID Idempotency-Key on every write. Retry an uncertain request with the same actor, route, body and key within 24 hours. Reuse with a different body returns 409. Lists use limit (1–100), cursor and next_cursor.

## Windows setup

Use the existing [local cluster](POSTGRESQL.md) and [secret configuration](AUTH.md). No new dependencies. Stop any old API instance before starting Uvicorn.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
$homePg = Join-Path $env:LOCALAPPDATA 'DispatchAI'
$ctl = Join-Path $homePg 'pgsql\bin\pg_ctl.exe'
& $ctl -D "$homePg\data" status
if ($LASTEXITCODE -eq 3) { & $ctl -D "$homePg\data" -l "$homePg\postgres.log" -w start }
if ($LASTEXITCODE) { throw 'PostgreSQL unavailable' }
& $py -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Review disposable database tests' }
& $py -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $py -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Grant failed' }
& $py -m alembic current
& $py -m alembic check
if ($LASTEXITCODE) { throw 'Inspect schema drift' }
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Expect 0010 (head). See [expense review](EXPENSES.md) before certification. Back up before upgrading. On unused test databases run & $py -m alembic downgrade 0008 with the API stopped. The transaction fails safely if newer event types or delivery metadata would be lost. Use a forward fix on populated systems.

## Roles and transitions

| Actor | Operation | Effect |
| --- | --- | --- |
| Owner or dispatcher | POST /jobs | Create an open, company-only job. Supply distinct active pickup_id and destination_id, category_id, goods_type, weight_kg, pickup_date and optional revenue_pkr. |
| Owner or dispatcher | POST /trips | Plan exactly one open internal_job_id or confirmed booking_id won by this company. |
| Owner or dispatcher | PATCH /trips/{id} | Change start_at and end_at while planned. Pickup must remain on the job date or in the booked window. |
| Owner or dispatcher | POST /trips/{id}/assignments | Move planned to assigned. Reserve a driver and vehicle for the exact planned interval. |
| Owner or dispatcher | POST /assignments/{id}/replacements | While assigned or acknowledged, send a replacement pair, interval and reason. Release the old pair atomically. Require a new acknowledgement. |
| Assigned driver | GET /my-assignments and GET /my-trips/{id} | List own assignments and see active or completed trip details without financial data. |
| Assigned driver | POST /assignments/{id}/acknowledge | Move assigned to acknowledged. |
| Assigned driver | POST /trips/{id}/events | After acknowledgement, send pickup_started, picked_up, in_transit and delivered in that order. Each event needs occurred_at with a UTC offset. Notes are optional. |
| Assigned driver | Same event endpoint | delay and issue_reported preserve the current stage from acknowledgement until delivery. |
| Owner or dispatcher | POST /trips/{id}/cancel | Internal jobs only, with reason before picked_up. Release the pair. For marketplace bookings use [mutual cancellation](BOOKINGS.md). |
| Owner | POST /trips/{id}/certify | Confirm expense completeness after delivery with no pending expenses. |
| Owner or dispatcher | POST /trips/{id}/close | Move certified delivery with known revenue and no pending costs to closed. |
| Owner | POST /trips/{id}/reopen | Supply reason to return to delivered and clear certification. |

Staff can GET /jobs, /trips, /trips/{id}, /assignments and /trips/{id}/events. Lists support status where applicable. Filter trips by from, to, driver_id and vehicle_id. Events sort chronologically. Invalid intervals, future or out-of-order timestamps and incompatible payloads return 422. State and availability conflicts return 409. Inaccessible resources return 404 and forbidden roles return 403.

Times use half-open intervals. Availability dates follow Asia/Karachi with an exclusive end date. The truck must cover every service day. Active driver membership, vehicle category, registered kilograms, active blocks and both resource calendars are checked. Pending verification is allowed in development. Rejected documents on the driver licence or vehicle status block assignment. The system trusts the driver's actual event time even for an early pickup. An unfinished working assignment blocks another departure.

Booking customers see scheduled, in transit and delivered milestones. Private notes, proof and company accounts stay private. Each successful command records an audit and retry result in the same transaction. Assignment notifications are stored in the database. External delivery is separate.

## Fictional walkthrough

In a second PowerShell window, use a fictional confirmed company booking with a future pickup. Select a matching [company truck and driver](FLEET.md). Use the driver's linked account for acknowledgement and progress.

~~~powershell
$base = 'http://127.0.0.1:8000/api/v1'
function Get-DispatchSession($Role) {
    $login = Get-Credential -Message "Fictional $Role email and password"
    $json = @{ email=$login.UserName; password=$login.GetNetworkCredential().Password } | ConvertTo-Json
    $session = Invoke-RestMethod "$base/auth/login" -Method Post -ContentType 'application/json' -Body $json -ErrorAction Stop
    return @{Authorization="Bearer $($session.access_token)"}
}
$staff = Get-DispatchSession 'owner or dispatcher'
$driver = Get-DispatchSession 'assigned driver'
$company = [guid](Read-Host 'Company UUID')
$root = "$base/companies/$company"
function Send-DispatchCommand($Headers,$Path,$Payload,$Key=[guid]::NewGuid()) {
    $argsHttp = @{Uri="$root/$Path"; Method='Post'; Headers=($Headers + @{'Idempotency-Key'=$Key.ToString()}); ErrorAction='Stop'}
    if ($null -ne $Payload) { $argsHttp.ContentType='application/json'; $argsHttp.Body=($Payload | ConvertTo-Json -Depth 4) }
    Invoke-RestMethod @argsHttp
}
$window = @{start_at=(Read-Host 'Pickup ISO timestamp with +05:00');end_at=(Read-Host 'End ISO timestamp with +05:00')}
$plan = $window + @{booking_id=[guid](Read-Host 'Confirmed company booking UUID')}
$trip = Send-DispatchCommand $staff 'trips' $plan
$pair = $window + @{vehicle_id=[guid](Read-Host 'Vehicle UUID');driver_id=[guid](Read-Host 'Driver record UUID')}
$retryKey = [guid]::NewGuid()
$assignment = Send-DispatchCommand $staff "trips/$($trip.id)/assignments" $pair $retryKey
Invoke-RestMethod "$root/my-trips/$($trip.id)" -Headers $driver
Send-DispatchCommand $driver "assignments/$($assignment.id)/acknowledge" $null
Send-DispatchCommand $driver "trips/$($trip.id)/events" @{event='pickup_started';occurred_at=[DateTimeOffset]::UtcNow.ToString('o')}
Invoke-RestMethod "$root/trips/$($trip.id)/events" -Headers $staff
~~~

For delivered only, optional proof accepts client-reported metadata such as this fictional example. The API accepts JPEG, PNG and WebP with a declared size of 1 byte to 5 MiB. It neither stores photo bytes nor verifies the supplied digest against a file.

~~~json
{"event":"delivered","occurred_at":"2032-03-11T18:00:00+05:00","proof":{"content_type":"image/jpeg","size_bytes":123,"sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}}
~~~

Replace the illustrative time with the actual delivery time. Never send a local path, URL or secret.

## Files

- [Package](app/trips/) contains __init__.py, router.py, schemas.py and service.py. [Registration](app/api/v1/router.py) and [pagination](app/api/pagination.py) connect it to FastAPI.
- [Trip](app/models/trips.py) and [event](app/models/trip_events.py) match [migration 0009](migrations/versions/0009_trips.py) and [PostgreSQL commands](migrations/sql/0009_trips.sql).
- [Tests](tests/test_trips.py) exercise booking sync, access boundaries, competing assignments, availability, replacement rollback, event order and financial review using the [fictional fixture](tests/offer_case.py).
