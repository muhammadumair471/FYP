# Customer portal

Open [Customer dashboard](http://localhost:5173/dashboard/customer/personal/overview) after signing in as a customer. The shared /dashboard remains the role chooser. Post a load opens registration for guests and the API form for customers. Use Workspace → Customer dashboard after login.

| Path under /dashboard/customer/personal | Purpose |
| --- | --- |
| /overview | Recent customer shipments and bookings |
| /new | Validate, save draft, upload optional images, publish |
| /loads | Filter owned shipments by status and page through results |
| /loads/{id} | Review private details and photos, publish a saved draft, cancel or follow the booking |
| /loads/{id}/offers | Compare submitted offers by price or recency and confirm a reviewed quote |
| /bookings | Browse and filter bookings |
| /bookings/{id} | Review the winning terms and manage pre-pickup cancellation |
| /bookings/{id}/status | Read ordered shared milestones and refresh on demand |

## Windows setup

Use the existing [database and secret setup](README.md). On a fresh installation follow the [PostgreSQL guide](../backend/POSTGRESQL.md) first. These commands use the configured local cluster and virtual environment. Stop an older Uvicorn instance before replacing it. Skip startup commands for servers already running on the latest version.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$pg = Join-Path $env:LOCALAPPDATA 'DispatchAI'
$ctl = Join-Path $pg 'pgsql\bin\pg_ctl.exe'
& $ctl -D "$pg\data" status
if ($LASTEXITCODE -eq 3) { & $ctl -D "$pg\data" -l "$pg\postgres.log" -w start }
if ($LASTEXITCODE) { throw 'Check local PostgreSQL' }
$py = '.\.venv\Scripts\python.exe'
& $py -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $py -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Runtime grant failed' }
& $py -m alembic current
& $py -m alembic check
if ($LASTEXITCODE) { throw 'Schema drift' }
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Expect revision 0011. It adds a scoped function for verification without granting company reads. To revert on a test database, stop the new backend, restore the prior API code and run & $py -m alembic downgrade 0010. No shipment rows are changed by this revision.

In a second PowerShell terminal run the web client.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
if (!(Test-Path .\node_modules\.bin\vite.cmd)) { npm.cmd ci }
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
~~~

The default proxy uses /api/v1. No additional npm dependencies are needed. Use [the login page](http://localhost:5173/login) and an API account. Seeded accounts have locked passwords. Only the two deterministic shipment IDs from scripts/seed_demo.py receive seed badges. No fallback shipments, prices or identities are generated in the customer portal. The local development catalog had two active cities and one vehicle category when tested. Provision active locations and categories through your database setup before creating shipments. Never run the demo seeder against an existing business database.

## Manual checks

1. Visit the protected dashboard signed out, then sign in as a customer. Verify an empty account shows no sample records. Try the same URL with a transporter-only account and check that access is refused.
2. Select Create shipment. Use two configured stops and a future window in Pakistan time. Try empty required fields, identical stops, zero kg, an end before start and partial dimensions. Confirm no publish takes place. Use a valid category, description and positive weight. Optional images are limited to five JPEG/PNG files of at most 5,000,000 bytes and 12 million pixels each.
3. Submit a fictional test shipment. Verify private photos on detail and the record in My loads after reload. If an upload fails, retry in the same tab. The form retains the draft ID and remaining upload keys until navigation. After leaving the page the selected files are lost. Review the draft before publishing it with only successful uploads, or cancel and start over.
4. In a separate browser profile use [the transporter API walkthrough](../backend/OFFERS.md) with a compatible vehicle to submit a fictional offer. Find loads opens the live transporter feed. The customer cannot bid on their own shipment.
5. Open **My loads → Review offers** or choose **Compare offers** in shipment details. Check price ordering, transporter name, company verification, timing and notes. Independent carrier verification is unavailable. The offer schema masks common email, URL and phone patterns. Free text cannot guarantee removal of every private detail. Never enter contact or payment credentials in notes. Exact customer stops and photos are owner-only.
6. Select **Approve offer** and review the carrier, PKR total, pickup, delivery and transporter requirements. The agreed requirements remain visible on the booking. Choose **Go back** to dismiss without booking. Select **Confirm approval** to create the booking, then reload Trip status. The API verifies the reviewed price and revision. Stale offers require a refresh. Payment is offline and direct. Trip status shows reported events, without GPS or private fleet information.
7. Request cancellation before pickup. The opposite party decides. For a separate open shipment dismiss cancellation first, then confirm with a reason. Verify Cancelled in My loads.
8. Repeat on mobile, test a failed GET and retry, and confirm a second customer cannot open another customer's detail URL.

## Automated checks

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
Invoke-RestMethod http://localhost:5173/api/v1/health/db
npm.cmd run build
if ($LASTEXITCODE) { throw 'Build failed' }
npm.cmd test -- --workers=1
if ($LASTEXITCODE) { throw 'Browser regression failed' }
Set-Location '..\backend'
.\.venv\Scripts\python.exe -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Backend tests failed' }
~~~

The Playwright tests use mocked fictional responses. The backend suite uses disposable PostgreSQL. A separate integrated check used temporary Vite and FastAPI instances with a disposable database, two fictional accounts, an uploaded PNG, a transporter API bid, browser acceptance, reload, trip history and a cancellation request.

## Changed files

All paths below are relative to C:\Users\umair\Desktop\FYP\dispatch-ai.

| File | Responsibility |
| --- | --- |
| frontend-web/src/customer/Portal.jsx | Customer access, dashboard, catalog and lists |
| frontend-web/src/customer/CreateShipment.jsx | Validation, upload and retry workflow |
| frontend-web/src/customer/Details.jsx | Shipment, comparisons, booking and status pages |
| frontend-web/src/customer/shared.jsx | API helpers, seed labels, confirmations and error handling |
| frontend-web/src/customer/portal.css | Desktop and phone layouts |
| frontend-web/src/routes/AppRoutes.jsx, frontend-web/src/routes/workspaces.js | Protected routing and role navigation |
| frontend-web/src/pages/LoadBoard.jsx | Direct eligible carriers to the live marketplace |
| backend/app/offers/schemas.py, backend/app/offers/service.py | Safe comparison fields and scoped lookup |
| backend/migrations/versions/0011_quote_verification.py | Owner-only company verification lookup |
| frontend-web/customer.spec.js, frontend-web/market.spec.js, backend/tests/test_offers.py | Browser and API regression tests |
| README.md, frontend-web/README.md, frontend-web/CUSTOMER.md, backend/BOOKINGS.md, backend/EXPENSES.md, backend/MODELS.md, backend/POSTGRESQL.md, backend/TRIPS.md | Navigation, setup and migration guidance |
