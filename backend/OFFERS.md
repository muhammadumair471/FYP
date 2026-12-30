# Marketplace discovery and transporter offers

## Run on Windows

Use the [database](POSTGRESQL.md) and [authentication](AUTH.md) setup first. No new dependencies are required. Stop any running development server before binding the same port.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Inspect the disposable database test output' }
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Upgrade failed' }
& $python -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Runtime grant failed' }
& $python -m alembic current
& $python -m alembic check
if ($LASTEXITCODE) { throw 'Check for schema drift' }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Revision 0007 keeps old prices in PKR and leaves missing historical estimates null. The downgrade refuses to drop populated estimate fields. Prefer forward fixes after use. The test runner migrates, seeds and removes a disposable database without adding prices or accounts to development data.

## Routes under /api/v1

Every operation needs a bearer token. Carrier operations also require X-Carrier-Id. Select personal_carrier_id from GET /users/me or an authorized membership carrier_id from GET /users/me/roles. Active transporter authority is required even for company owners. The company mandate is can_bid. Each write needs a UUID Idempotency-Key. Reuse it only when retrying the same logical request within 24 hours.

| Route | Operation |
| --- | --- |
| GET /loads | Browse public shipments even with no registered vehicle. Filter by pickup_id, destination_id, pickup_date in Pakistan, category_id, min_weight_kg and max_weight_kg. Sort by newest (default), pickup_asc, weight_asc or weight_desc. |
| GET /marketplace/loads/{load_id} | Read an eligible listing without private shipment details. |
| POST /loads/{load_id}/offers | Submit one PKR quote as a carrier. Returns 201. |
| GET /loads/{load_id}/offers | Only that load's customer can compare all carriers. Default price_asc. Use status=submitted to hide old revisions. |
| GET /offers | Acting carrier's own offers only. Optional load_id. Default newest. |
| GET /offers/{offer_id} | Customer owning the load without a carrier header, or the submitting carrier with its header. |
| POST /offers/{offer_id}/revisions | Replace an active quote with a new ID. Include expected_revision and all new quote fields. Returns 201. |
| POST /offers/{offer_id}/withdraw | Withdraw the current submitted revision on an open load. No request body. |

Both quote lists support sort=price_asc, price_desc or newest, and status=submitted, superseded, withdrawn, cancelled, expired, declined or accepted. Omit status to include history. Expiry follows the load pickup window. All lists support limit 1–100 (default 25) and cursor. Pass next_cursor unchanged with the same identity, carrier, filters and sorting. Signed cursors expire after 15 minutes. UUID breaks ties. Restart older pagination sessions after upgrading.

The amount field is price_pkr with up to 14 whole digits and two decimal places. Currency defaults to PKR and no other currency is accepted. estimated_pickup and estimated_delivery require timezone offsets. Pickup must be in the future and within the load's window, excluding its end. Delivery must follow pickup. The optional message field holds notes of up to 1,000 characters. Keep private contact information out of notes.

Discovery requires carrier authority but no vehicle. Submission and revision check available registered capacity, category, pickup date and overlapping reservations or vehicle blocks. Weight filters are inclusive and cannot override eligibility. A quote does not reserve a vehicle. Neither the customer nor a carrier company that includes that customer can bid on the shipment. A company shares one active quote across authorized representatives. A fresh bid after withdrawal continues revision numbering. Customer cancellation closes submitted offers. Continue with [offer acceptance and offline arrangements](BOOKINGS.md). Notification delivery and online payment processing are outside this increment.

Expect 401 for missing authentication, 403 for insufficient carrier authority or eligibility, 404 for inaccessible quotes or shipments, 409 for duplicate or stale submissions and closed loads, and 422 for invalid request data. Database-backed audit entries, replay snapshots and outbox events commit with changes.

## PowerShell examples with fictional data

Use two separate local test accounts. The customer needs an open future shipment from the [load posting guide](LOADS.md). The transporter needs an [available vehicle](FLEET.md) matching the shipment category, weight and pickup date. Only run the write example against fictional data on your own test server. It creates a quote and locks further edits to that load. No online payment takes place.

~~~powershell
$base = 'http://127.0.0.1:8000/api/v1'
function Get-DispatchOfferHeaders([string]$Role) {
    $login = Get-Credential -Message "Enter the fictional $Role account email and password"
    $body = @{email=$login.UserName;password=$login.GetNetworkCredential().Password} | ConvertTo-Json
    $session = Invoke-RestMethod -Method Post -Uri "$base/auth/login" -ContentType 'application/json' -Body $body
    return @{Authorization="Bearer $($session.access_token)"}
}
$customer = Get-DispatchOfferHeaders 'customer'
$transporter = Get-DispatchOfferHeaders 'transporter'
$profile = Invoke-RestMethod "$base/users/me" -Headers $transporter
$carrier = $transporter + @{'X-Carrier-Id'=$profile.personal_carrier_id}
$loadId = [guid](Read-Host 'Enter the open fictional shipment UUID')
$load = Invoke-RestMethod "$base/marketplace/loads/$loadId" -Headers $carrier -ErrorAction Stop
$query = "pickup_id=$($load.pickup_id)&destination_id=$($load.destination_id)&category_id=$($load.category_id)"
# This route example assumes both city IDs were supplied.
Invoke-RestMethod "$base/loads?${query}&min_weight_kg=1&sort=pickup_asc&limit=10" -Headers $carrier
$pickup = ([DateTimeOffset]$load.pickup_start).AddMinutes(5)
if ($pickup -ge [DateTimeOffset]$load.pickup_end -or $pickup -le [DateTimeOffset]::UtcNow) {
    throw 'Choose a future fictional shipment with at least five minutes of pickup flexibility'
}
$quote = @{
    price_pkr='1.25'
    currency='PKR'
    estimated_pickup=$pickup.ToString('o')
    estimated_delivery=$pickup.AddHours(4).ToString('o')
    message='Fictional test amount and times only. No market rate implied.'
}
$writeHeaders = $carrier + @{'Idempotency-Key'=[guid]::NewGuid().ToString()}
$offer = Invoke-RestMethod -Method Post -Uri "$base/loads/$loadId/offers" -Headers $writeHeaders -ContentType 'application/json' -Body ($quote | ConvertTo-Json) -ErrorAction Stop
Invoke-RestMethod "$base/loads/$loadId/offers?status=submitted&sort=price_asc&limit=10" -Headers $customer
Invoke-RestMethod "$base/offers?load_id=$loadId" -Headers $carrier
Invoke-RestMethod "$base/offers/$($offer.id)" -Headers $customer
~~~

To revise that same fictional offer, then withdraw the revision, continue in the same terminal.

~~~powershell
$revision = $quote + @{expected_revision=$offer.revision}
$revision.price_pkr = '1.50'
$headers = $carrier + @{'Idempotency-Key'=[guid]::NewGuid().ToString()}
$changed = Invoke-RestMethod -Method Post -Uri "$base/offers/$($offer.id)/revisions" -Headers $headers -ContentType 'application/json' -Body ($revision | ConvertTo-Json) -ErrorAction Stop
$headers = $carrier + @{'Idempotency-Key'=[guid]::NewGuid().ToString()}
Invoke-RestMethod -Method Post -Uri "$base/offers/$($changed.id)/withdraw" -Headers $headers
~~~

## Implementation files

- [Offer routes](app/offers/router.py), [validation and responses](app/offers/schemas.py), [service](app/offers/service.py) and [model](app/models/offers.py) define the API and persisted quote fields.
- [Discovery](app/loads/service.py), [load schemas](app/loads/schemas.py) and [pagination](app/api/pagination.py) apply eligibility and filters before limiting the result.
- [Migration](migrations/versions/0007_offers.py) and [PostgreSQL functions](migrations/sql/0007_offers.sql) restrict comparisons and writes. The runtime login receives no direct offer table grants.
- [Integration tests](tests/test_offers.py) exercise isolated company and independent carrier accounts. The [seed](scripts/seed_demo.py) uses fictional values only. [Live Swagger](http://127.0.0.1:8000/docs) is the implemented request schema.
