# Web maps and fleet reports

## Road preview

Choose **Show road route** on a customer shipment, booking or progress page, a transporter load detail or trip status, or a fleet trip linked to an internal job. Fleet booking IDs alone contain no stops. The browser sends a request to POST /api/v1/routes/estimate on demand. Previews prefer city IDs. The [Pakistan demo](../backend/ROUTING.md#pakistan-city-previews-on-windows) only routes public catalog points. Coordinate-only shipments require a trusted private routing deployment. Catalog coordinates are validated by the API. Use a trusted OSRM service because the backend sends coordinates to the configured provider.

The map draws the returned GeoJSON road line locally, north up, with A and B at the first and last road points. There are no background tiles or guessed connecting lines. Distance and time are provider estimates. Missing coordinates, invalid geometry, disabled routing and outages leave the rest of the page usable. Textual shipment details remain available.

## Company scope

Overview shows counts across the current company. Availability reflects recorded status, independent of calendar conflicts. Pending loads are open internal jobs. Active trips include planned through in-transit work. Completed includes delivered and closed trips. Cancelled trips are excluded from both counts.

Owners see all-time financial actuals in Overview. In Reports select inclusive delivery dates in Pakistan time and choose **Apply dates**. Blank limits are unbounded. The displayed range applies to the CSV. Trip estimates can include pending expenses. Final totals count only closed, certified trips with known revenue and no pending expenses. They include approved recorded expenses. Unknown totals stay unknown.

GET /api/v1/companies/{company_id}/fleet/profit.csv checks active owner access on every request. It accepts the same from, to, driver_id and vehicle_id filters as /fleet/profit. Each row contains company and trip IDs, delivery date, revenue, approved expenses and net profit in PKR. Free text and private documents are excluded. More than 10,000 rows returns 409. Narrow the dates and retry. Keep downloaded reports private.

## Windows PowerShell

Use the configured local development database and existing dependencies. No migration or new packages are required. In the first terminal, run the backend tests and start the API if stopped. The optional OSRM line assumes a real, independently provisioned local instance with Pakistan coverage on port 5000. Leave it commented when unavailable.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Backend tests failed' }
# $env:OSRM_BASE_URL = 'http://127.0.0.1:5000'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, run the build and browser tests. Skip the final command if Vite is already running.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd run build
if ($LASTEXITCODE) { throw 'Build failed' }
npm.cmd test -- --workers=2 --reporter=list
if ($LASTEXITCODE) { throw 'Browser tests failed' }
npm.cmd run dev
```

## Verification

The backend suite passed 118 tests including owner CSV access, role and cross-company denial, incomplete trip exclusion and date boundaries. The web build and 24 Edge tests passed. Browser checks use fictional fixtures and include 360 px overflow checks, keyboard activation, accessible names, invalid coordinates, malformed geometry, failed exports and independent dashboard failures.

The subsequent Pakistan live check rendered Lahore to Faisalabad in six Edge views. Manual checks still pending include screen reader announcements, 200% zoom and comparison of a downloaded report with a live QA ledger. No mobile client changes.
