# Customer shipments and eligible freight

## Windows setup

Use the [PostgreSQL](POSTGRESQL.md) and [authentication](AUTH.md) setup first. Keep the two connection strings and signing key private. Stop an existing development server before restarting it.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Install failed' }
& $python -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Check the isolated tests' }
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $python -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Runtime grant failed' }
& $python -m alembic current
& $python -m alembic check
if ($LASTEXITCODE) { throw 'Check schema drift' }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Revision 0006 retains preexisting records with a legacy marker. They remain accessible to the customer but are excluded from matching until completed and validated. Existing open loads with bid history cannot be edited. Cancel and repost if appropriate. The fictional seed now includes complete stops and windows on fresh databases. No private locations or dates are guessed for previous customers. Downgrade refuses to discard populated shipment details and photos. Prefer a forward migration after use.

## HTTP rules

All calls use /api/v1 and a bearer token. Each write requires a UUID Idempotency-Key. Retry the same action with the same key and input within 24 hours. Use a new key for any change. Successful writes include the audit entry, event and replay snapshot in one transaction. Delivery of event notifications is separate.

| Method and route | Access and purpose |
| --- | --- |
| POST /loads | Customer saves a draft, including an empty draft. Only supplied fields are validated at this stage. |
| GET /users/me/loads | Customer's own drafts, open shipments and history |
| GET /loads/{id} | Customer's private detail |
| PATCH /loads/{id} | Owner edits a draft or open load without bid history. Null clears optional fields. |
| POST /loads/{id}/publish | Owner publishes a complete draft. Send no body. |
| POST /loads/{id}/cancel | Owner sends reason for an unbooked draft or open load. Submitted bids are cancelled atomically. |
| POST /loads/{id}/images | Owner adds one multipart file to a draft. |
| GET /loads/{id}/images | Owner lists private metadata. |
| GET /loads/{id}/images/{image_id} | Owner downloads a private attachment. |
| DELETE /loads/{id}/images/{image_id} | Owner removes a draft image and releases its slot. |
| GET /loads | Eligible transporter searches listings using X-Carrier-Id. |
| GET /marketplace/loads/{id} | Same eligibility and public fields as search |

Lists accept limit (1–100, default 25) and cursor. Pass next_cursor unchanged with the same actor, carrier, parent and filters. Cursors expire in 15 minutes. Shipments support pickup_id, destination_id, category_id and pickup_date (YYYY-MM-DD). My loads also accepts status (draft, open, booked, expired, cancelled). Once the pickup window ends, an open listing disappears from search and reads as expired in customer history. Results default to descending creation time and UUID. [Carrier discovery](OFFERS.md) also supports min_weight_kg, max_weight_kg, sort=pickup_asc, sort=weight_asc and sort=weight_desc.

## Validation and privacy

- Supply a city UUID plus a nonblank address, or numeric lat and lon coordinates, independently for each stop. Same-city deliveries require distinct stops. Use GET /locations and GET /vehicle-categories for active IDs.
- Use offset-aware ISO pickup_start and pickup_end. The start must be in the future within 365 days, with a positive window of at most seven days. These are product defaults. pickup_date is derived using Asia/Karachi. If supplied, it must agree.
- Supply goods_category, goods_type (private description), positive weight_kg with up to three decimal places and category_id for the required vehicle. Categories are general, food, agriculture, textiles, machinery, construction, furniture, electronics or other. Optional dimensions_cm require positive length, width and height. Use notes for private handling instructions and budget_pkr for an optional indicative amount. There is no payment processing.
- Upload up to five PNG or JPEG photos, each up to 5,000,000 bytes and 12 million pixels. Images are decoded, re-encoded and stored privately without original filenames or metadata. Photos stay owner-only because visible labels may include contact details. No pre-booking image access or post-booking handoff is implemented.
- The two deterministic sample shipments created by scripts.seed_demo are omitted from carrier discovery before pagination. Their public detail and new offer endpoints return 404. Existing records are preserved. Marketplace responses omit identity, contacts, exact stops, photos, budget and all customer-written text. They include city IDs or a coordinate area rounded to one decimal place when no city is supplied, times, category, weight and dimensions. This privacy rule supersedes the earlier design examples showing notes or ready photos to carriers.
- An authorized transporter can browse open shipments and details without registering a vehicle. Only submitting or revising a quote requires an available matching vehicle of sufficient registered capacity for the pickup date. Conflicting assignments, services and vehicle blocks exclude that vehicle. Self and own-company listings are excluded. Discovery does not reserve a vehicle or guarantee travel feasibility.
- Expect 400 for invalid cursors, 401 for missing authentication, 403 for missing authority, 404 for inaccessible records, 409 for state or retry conflicts, 413 for oversized images, 415 for invalid image types and 422 for invalid fields.

## Example API calls in PowerShell

This creates and cancels a fictional shipment. Use a local test account. Run in a separate terminal. Use an active customer login and a database with at least two cities and one category. No password or bearer value is printed.

~~~powershell
$base = 'http://127.0.0.1:8000/api/v1'
$login = Get-Credential -Message 'Enter the test customer email and password'
$body = @{email=$login.UserName; password=$login.GetNetworkCredential().Password} | ConvertTo-Json
$session = Invoke-RestMethod -Method Post -Uri "$base/auth/login" -ContentType 'application/json' -Body $body
Remove-Variable body,login
$auth = @{Authorization="Bearer $($session.access_token)"}
function Invoke-DispatchLoadWrite($Method,$Route,$Payload) {
    $options = @{Method=$Method;Uri="$base$Route";Headers=($auth + @{'Idempotency-Key'=[guid]::NewGuid().ToString()})}
    if ($null -ne $Payload) {
        $options.ContentType='application/json'
        $options.Body=$Payload | ConvertTo-Json -Depth 5
    }
    Invoke-RestMethod @options
}
$cities = (Invoke-RestMethod "$base/locations" -Headers $auth).items
$categories = (Invoke-RestMethod "$base/vehicle-categories" -Headers $auth).items
if ($cities.Count -lt 2 -or !$categories.Count) { throw 'Check the location and vehicle catalogs' }
$start = [DateTimeOffset]::UtcNow.AddDays(2).ToOffset([TimeSpan]::FromHours(5))
$shipment = Invoke-DispatchLoadWrite Post '/loads' @{
    pickup_id=$cities[0].id; pickup_address='Fictional pickup warehouse'
    destination_id=$cities[1].id; destination_address='Fictional receiving depot'
    pickup_start=$start.ToString('o'); pickup_end=$start.AddHours(3).ToString('o')
    goods_category='textiles'; goods_type='Fictional test cartons'
    weight_kg='1500.500'; category_id=$categories[0].id
    dimensions_cm=@{length=120;width=80;height=90}; notes='Keep dry'
}
$route = "/loads/$($shipment.id)"
Invoke-DispatchLoadWrite Patch $route @{notes='Keep dry and upright'}
# Optional PowerShell 7 upload before publishing. Use a fictional test image.
# $file = Get-Item -LiteralPath 'C:\demo\cartons.png'
# Invoke-RestMethod -Method Post -Uri "$base$route/images" -Headers ($auth + @{'Idempotency-Key'=[guid]::NewGuid().ToString()}) -Form @{file=$file}
Invoke-DispatchLoadWrite Post "$route/publish" $null
Invoke-RestMethod "$base/users/me/loads?status=open&limit=10" -Headers $auth
Invoke-RestMethod "$base$route" -Headers $auth
Invoke-DispatchLoadWrite Post "$route/cancel" @{reason='Fictional example completed'}
~~~

For transporter search use that transporter's own authenticated headers and the appropriate personal_carrier_id from GET /users/me or authorized membership carrier_id from GET /users/me/roles.

~~~powershell
$carrierHeaders = $transporterHeaders + @{'X-Carrier-Id'=$carrierId}
Invoke-RestMethod "$base/loads?limit=10" -Headers $carrierHeaders
~~~

## File map

[Router](app/loads/router.py), [schemas](app/loads/schemas.py) and [service](app/loads/service.py) implement HTTP handling and transactions. [Load](app/models/loads.py) and [LoadImage](app/models/load_images.py) map the updated fields. [Storage](app/fleet/storage.py) handles private uploads. [Revision 0006](migrations/versions/0006_loads.py) installs the [SQL policies and eligibility function](migrations/sql/0006_loads.sql). [Integration tests](tests/test_loads.py) run through the restricted runtime login. See [live Swagger](http://127.0.0.1:8000/docs) for the complete current request and response schemas.
