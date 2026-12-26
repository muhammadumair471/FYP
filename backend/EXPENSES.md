# Trip expenses and profit

## Financial rules

Revenue is the accepted booking's frozen agreed_pkr or the internal job's revenue_pkr. This measures contract profitability. Dispatch AI does not collect money or infer whether the customer paid.

For each trip, sum current pending and approved costs once. Exclude rejected and superseded entries. Subtract that total from revenue for net_profit_pkr. Divide net profit by positive revenue and multiply by 100 for margin_percent. PKR arithmetic uses decimals. Only the displayed percentage is rounded, half up to two decimal places. Losses are allowed. Zero revenue produces a null margin.

| Report status | Interpretation |
| --- | --- |
| incomplete | Treat any numeric profit as provisional. Read warnings and the approved and pending amounts. Unknown revenue or cancelled work gives null profit. No active entries and no owner certification gives null expenses, profit and margin. |
| certified | On a delivered trip, an owner has confirmed all costs, including any intentional zero. All pending entries must be resolved. Missing revenue still makes the report incomplete. |
| final | A certified trip with known revenue is closed. Reopen before changing costs. Any new cost, correction or decision clears certification. |

The breakdown lists only categories with active entries. An absent category means no entry was recorded. The software cannot tell whether an unreported cost occurred. Completeness relies on explicit owner review. Fleet totals use closed, certified trips only. The incomplete count includes other delivered trips in the selection. Empty selections have null totals. The fleet margin uses total profit divided by total revenue.

## API and roles

Use bearer authentication and the prefix /api/v1/companies/{company_id}. Send a fresh UUID Idempotency-Key per write. Reuse the same key and body only for a retry within 24 hours.

| Method and path | Access and behaviour |
| --- | --- |
| POST /trips/{trip_id}/expenses | Owner, dispatcher or assigned driver. Creates pending cost and records the authenticated user as submitted_by. |
| GET /expenses | Staff see company entries. Drivers see their own entries on current or completed assignments only. Filter by trip_id, kind, status and inclusive incurred dates from and to. Use limit 1–100 and next_cursor as cursor. |
| GET /expenses/{id} | Same visibility. Includes notes, receipt metadata, recorder, decision, and any revision link. |
| POST /expenses/{id}/corrections | Same visibility. Send replacement fields and reason. The new pending row links to the old row. The superseded row retains its earlier status, reviewer and reason. Resend notes to carry them forward. Missing or null receipt keeps the previous receipt. |
| POST /expenses/{id}/decision | Owner only. Send decision approved or rejected with reason. |
| GET /trips/{trip_id}/profit | Owner only. Includes revenue source, category breakdown, pending and approved totals, net profit, margin, certification and warnings. |
| GET /fleet/profit | Owner only. Optional inclusive delivery dates from and to in Asia/Karachi, driver_id and vehicle_id on the completed assignment. |
| POST /trips/{trip_id}/certify, /close, /reopen | Existing [financial review controls](TRIPS.md). Owners certify and reopen. Owners or dispatchers close. |

Use fuel, driver (driver payment), tolls, maintenance, handling (loading/unloading), lodging, other or empty_return. Amounts must be positive PKR with at most two decimal places. incurred_on is a YYYY-MM-DD date through today in Pakistan. Notes allow 1–1000 characters and reasons 1–500.

Optional receipt metadata accepts content_type (JPEG, PNG, WebP or PDF MIME type), size_bytes (1–5242880) and a lowercase SHA-256 digest of 64 hexadecimal characters. The digest is client supplied. No file bytes are stored or independently verified. One digest can identify at most one pending or approved entry per company across all trips. Rejected and superseded records remain readable. A conflicting correction rolls back entirely.

Expect 401 for missing authentication, 403 for insufficient role, 404 for hidden records, 409 for duplicate receipts, stale revisions or locked trips and 422 for invalid input. Successful mutations, audit records and replay snapshots share one transaction.

## Windows setup and verification

Use the existing [development PostgreSQL cluster](POSTGRESQL.md) and [authentication configuration](AUTH.md). No additional packages. Stop the old API before launching a second instance.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
& $py -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Review isolated test failures' }
& $py -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $py -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Permission setup failed' }
& $py -m alembic current
& $py -m alembic check
if ($LASTEXITCODE) { throw 'Inspect schema drift' }
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Expect 0011 (head). Back up before upgrading. With the API stopped, an unused test database can run & $py -m alembic downgrade 0009. The migration refuses to discard populated new fields or lodging records. Prefer a forward fix after use.

## Fictional example

Use a fictional owner and an editable test trip from [dispatch setup](TRIPS.md). These calls write demo records. The example amount is synthetic and has no market meaning.

~~~powershell
$base = 'http://127.0.0.1:8000/api/v1'
$login = Get-Credential -Message 'Fictional fleet owner email and password'
$credentials = @{email=$login.UserName;password=$login.GetNetworkCredential().Password} | ConvertTo-Json
$session = Invoke-RestMethod "$base/auth/login" -Method Post -ContentType 'application/json' -Body $credentials -ErrorAction Stop
$headers = @{Authorization="Bearer $($session.access_token)"}
$company = [guid](Read-Host 'Company UUID')
$trip = [guid](Read-Host 'Fictional editable trip UUID')
$root = "$base/companies/$company"
$cost = @{kind='fuel';amount_pkr='20.10';incurred_on='2025-01-02';notes='Fictional demo only'}
$write = $headers + @{'Idempotency-Key'=[guid]::NewGuid().ToString()}
$row = Invoke-RestMethod "$root/trips/$trip/expenses" -Method Post -Headers $write -ContentType 'application/json' -Body ($cost | ConvertTo-Json) -ErrorAction Stop
Invoke-RestMethod "$root/trips/$trip/profit" -Headers $headers
$review = @{decision='approved';reason='Reviewed fictional demo'} | ConvertTo-Json
$decisionHeaders = $headers + @{'Idempotency-Key'=[guid]::NewGuid().ToString()}
Invoke-RestMethod "$root/expenses/$($row.id)/decision" -Method Post -Headers $decisionHeaders -ContentType 'application/json' -Body $review
Invoke-RestMethod "$root/expenses?trip_id=$trip" -Headers $headers
Invoke-RestMethod "$root/fleet/profit" -Headers $headers
~~~

## Implementation map

- [Package](app/expenses/) contains __init__.py, schemas.py, router.py and service.py. [API registration](app/api/v1/router.py) mounts the endpoints.
- [Expense model](app/models/expenses.py), [migration](migrations/versions/0010_expenses.py) and [database commands](migrations/sql/0010_expenses.sql) define the ledger.
- [Expense tests](tests/test_expenses.py) and [dispatch tests](tests/test_trips.py) share [fictional setup](tests/trip_case.py).
