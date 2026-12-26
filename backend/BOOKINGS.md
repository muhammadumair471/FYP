# Accepting an offer and managing a booking

## Windows development

Use the existing [database](POSTGRESQL.md) and [authentication](AUTH.md) configuration. Stop the old API before starting a second copy. The test runner uses a disposable PostgreSQL database with fictional fixtures. No dependencies changed.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Tests failed' }
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Upgrade failed' }
& $python -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Grant failed' }
& $python -m alembic current
& $python -m alembic check
if ($LASTEXITCODE) { throw 'Inspect schema drift' }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Expect revision 0008 and no drift. Back up before upgrading. On an unused test database, run & $python -m alembic downgrade 0007 with the API stopped. The downgrade refuses to discard confirmation events. Prefer a forward fix after use.

## API under /api/v1

Use bearer authentication. The owning customer omits X-Carrier-Id. The winning transporter supplies their personal carrier UUID or an authorized company carrier UUID. Other users cannot read the booking or its events. Each POST needs a UUID Idempotency-Key. Retry an uncertain result with the same key, actor, route, carrier and body within 24 hours. Read the current state separately after replay.

| Method and path | Behaviour |
| --- | --- |
| POST /offers/{offer_id}/accept | Customer confirms the reviewed load, price and revision. Returns 201 with the booking. |
| GET /bookings | Newest first. Filter by load_id or status. |
| GET /bookings/{id} | Current terms, progress, payment mode, arrangement and cancellation status. |
| GET /bookings/{id}/events | Increasing sequence. Optional track of progress, arrangement or cancellation. Both lists accept limit 1–100 and cursor from next_cursor. |
| POST /bookings/{id}/arrangements | Either party proposes, the other agrees or rejects. Returns a 201 event. Allowed event values are proposed, agreed and rejected. Optional summary is Direct arrangement, Direct at pickup or Direct at delivery. |
| POST /bookings/{id}/personal-service | Winning independent carrier provides vehicle_id and offset timestamps start_at and end_at. Returns 200 with the scheduled booking. |
| POST /bookings/{id}/progress | Independent carrier sends event in_transit, delayed or delivered and optional summary up to 500 characters. Delay preserves status. |
| POST /bookings/{id}/cancellation | Either party sends requested, the other sends approved or rejected. Include reason of 1–500 characters on every action. Returns 200 with the booking. |

Acceptance locks the load before its active offers and rechecks ownership, open window, revision, price, transporter authority and compatible registered capacity. Database uniqueness protects both the accepted offer per load and the booking per load. Competing submitted offers become declined. Historical withdrawals and superseded quotes remain intact. The confirmed booking, frozen terms, audit, ordered event, outbox entry and replay result commit together. No exact addresses, driver details or expense records appear in shared terms. Keep sensitive data out of shared reasons and summaries.

Expect 401 for missing authentication, 403 for forbidden actions, 404 for hidden records, 422 for invalid input and 409 for conflicting states or reservations. Refresh quotes after OFFER_STALE. After LOAD_ALREADY_BOOKED, read the existing booking. A failed database write rolls back the operation.

Booking status moves from confirmed to scheduled to in_transit to delivered. Quotes name a carrier. Acceptance checks availability without holding a particular truck. Scheduling reserves a compatible personal vehicle for a non-overlapping interval starting inside the pickup window. A confirmed booking can therefore still need another vehicle. Company dispatch controls its own assignments. A database trigger shares only milestones from linked trips. Company trip HTTP commands remain future work.

Before transit, a pending cancellation blocks progress. Rejection resumes the previous state. Approval cancels the load and booking, releases scheduled service or linked trip assignments and retains the winning offer as history. Repost as a new shipment if needed. Payment mode is always offline_direct. Arrangements start unarranged, become proposed and then agreed or revert to unarranged on rejection. Agreement records neither payment nor proof of settlement.

## Fictional PowerShell walkthrough

Continue the first [offer example](OFFERS.md) before revising or withdrawing. Review the displayed offer before executing the acceptance block. These requests change the selected local fictional shipment.

~~~powershell
$review = Invoke-RestMethod "$base/offers/$($offer.id)" -Headers $customer
$review | Select-Object id,load_id,price_pkr,revision,estimated_pickup,estimated_delivery
~~~

~~~powershell
$acceptHeaders = $customer + @{'Idempotency-Key'=[guid]::NewGuid().ToString()}
$body = @{load_id=$review.load_id;expected_revision=$review.revision;expected_price_pkr=$review.price_pkr} | ConvertTo-Json
$uri = "$base/offers/$($review.id)/accept"
$booking = Invoke-RestMethod -Method Post -Uri $uri -Headers $acceptHeaders -ContentType 'application/json' -Body $body -ErrorAction Stop
$retry = Invoke-RestMethod -Method Post -Uri $uri -Headers $acceptHeaders -ContentType 'application/json' -Body $body -ErrorAction Stop
if ($retry.id -ne $booking.id) { throw 'Replay mismatch' }
$url = "$base/bookings/$($booking.id)"
function Send-DispatchBookingEvent($Headers, $Track, $Payload) {
    $write = $Headers + @{'Idempotency-Key'=[guid]::NewGuid().ToString()}
    Invoke-RestMethod -Method Post -Uri "$url/$Track" -Headers $write -ContentType 'application/json' -Body ($Payload | ConvertTo-Json) -ErrorAction Stop
}
Send-DispatchBookingEvent $customer 'arrangements' @{event='proposed';summary='Direct at delivery'}
Send-DispatchBookingEvent $carrier 'arrangements' @{event='agreed'}
Invoke-RestMethod "$url/events" -Headers $customer
~~~

Optional cancellation on that same fictional booking before pickup:

~~~powershell
Send-DispatchBookingEvent $customer 'cancellation' @{event='requested';reason='Fictional schedule change'}
Send-DispatchBookingEvent $carrier 'cancellation' @{event='approved';reason='Fictional mutual agreement'}
Invoke-RestMethod $url -Headers $customer
~~~

## Implementation map

- [Booking package](app/bookings/) contains the router, schemas and transaction commands. [API registration](app/api/v1/router.py), [pagination](app/api/pagination.py), [errors](app/auth/errors.py) and [database error mapping](app/onboarding/service.py) integrate it.
- [Booking](app/models/bookings.py) and [event](app/models/booking_events.py) match [revision 0008](migrations/versions/0008_bookings.py) and its [SQL functions](migrations/sql/0008_bookings.sql).
- [Booking tests](tests/test_bookings.py) and [offer tests](tests/test_offers.py) share [fictional fixtures](tests/offer_case.py).
