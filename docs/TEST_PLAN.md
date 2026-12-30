# Dispatch AI test plan and execution record

## 1. Scope and release criteria

Protect marketplace booking integrity and company privacy from shipment creation to final accounts. Verify mobile and web use of the same contract. No payment gateway is in scope. AI suggestions require human review. All amounts, addresses, identities and receipts used here are fictional.

Start with installed locked project dependencies, configured local PostgreSQL and separate migration/runtime credentials, a configured backend environment, Node.js, Edge and available dev ports. Use an isolated QA database for manual work. Never run these scenarios against production. The automated backend runner creates a disposable loopback database, migrates it, checks schema drift, applies grants, seeds fictional data and drops the database. Plain unittest discovery alone can skip database cases.

Block release on cross-tenant disclosure, unauthorized writes, duplicate winning offers, invalid assignments, incorrect finalized finances or data loss. Stop the affected run, preserve sanitized evidence, fix the smallest cause, rerun the failed case and the relevant suite. Require all critical automated and manual journeys to pass on the candidate build. Unexecuted checks remain open. Log build SHA, platform, case ID, role, steps, expected and observed result, severity, owner and retest result. Omit credentials, tokens, private documents and real customer data. Clear fictional uploads, accounts and test sessions using the isolated QA environment's reset procedure.

## 2. Automated coverage

Paths in this table are relative to backend/tests unless otherwise indicated.

| ID | Layer and test files | Expected result |
| --- | --- | --- |
| A01 | Unit and request boundaries, test_security.py, test_database.py | Invalid bodies are rejected without echoing secrets, exact CORS policy and throttling apply, failed DB checks hide credentials. |
| A02 | Database, test_models.py, scripts.test_auth | Migrations agree with the models. Invalid constraints fail. Tenant context clears between transactions. Revocation preserves history. |
| A03 | Authorization, test_auth.py, test_onboarding.py, test_admin.py | Reject expired tokens, refresh replay, ungranted roles, unauthorized membership changes and non-admin decisions. |
| A04 | Tenant isolation, test_security_access.py, test_fleet.py | Confirm valid owner access first. Two company URL variants deny foreign vehicle, driver, trip, profit, expense, document list and byte access, plus expense writes. |
| A05 | Marketplace, test_loads.py, test_offers.py, test_bookings.py | Enforce ownership, photo validation, eligibility and revision checks. Concurrent competing acceptance gives one 201 and one 409, one persisted booking, one accepted and one declined offer. Audit failure rolls back. |
| A06 | Dispatch, test_trips.py, test_journey.py | Reject 2500.001 kg against 2500 kg, accept 2500.000 with the same resources. Reject conflicting assignments and skipped milestones. Check customer-visible progress. |
| A07 | Accounting, test_expenses.py, test_journey.py | Missing costs leave net profit unknown. Check receipt duplicates, corrections, rounding, losses, approvals and final totals against booking revenue. |
| A08 | Matching, test_matching.py, test_matching_api.py, test_returns.py, test_routing.py | Hard filters precede ranking. Missing route information stays explicit. No private cross-company recommendations. |
| A09 | OR-Tools, test_optimization.py, test_optimization_api.py | Exclude conflicts, wrong company and missing costs. Synthetic counterexample gives 12.02 versus greedy 9.99. Unknown solver status uses fallback without an optimality claim. |
| A10 | Other regressions, test_pricing.py, test_price_api.py, test_notifications.py, test_health.py | Check pricing artifacts and limitations, recipient privacy and health. No claim of real pricing accuracy. |
| A11 | Browser, frontend-web/*.spec.js | Exercise role navigation, shipment, booking, fleet permissions, admin, inbox and responsive views using Edge with fixtures and demo data. |
| A12 | Mobile, mobile-app/tests/*.test.mjs | Check PKT windows, quote validation, scoped reads, exact acceptance terms, photo retry, cancellation of pending work, booking progress, session expiry and distinct upload/JSON errors. Mocked fetch does not render native views. |

## 3. Manual acceptance cases — all pending

Use separate browser profiles for customer C, company A transporter T with bidding rights, dispatcher D, linked driver R, owner O and unrelated owner B. Use the same active category ID throughout. Use a future PKT date with an available vehicle and driver, no conflicting reservations and a vehicle registered for 2500 kg. Record generated IDs for comparison. Use the authenticated portal outside the demo activity area.

### M01. Marketplace to final profit

1. C posts 2000.125 kg of fictional textiles from Lahore to Faisalabad, pickup 09:00–12:00 PKT, with fictional stop addresses and optional JPEG. Verify one published load in My loads.
2. T selects company A, filters by route, category, date and capacity and opens the same load. Check no private address or phone appears. Submit a fictional PKR 1.25 offer with pickup 09:30 and delivery 17:30. Confirm it appears in My offers.
3. C compares identity, verification state, price, timing and notes. Dismiss confirmation once and verify no booking. Accept the displayed revision once. Both parties should see one confirmed booking with direct payment arrangements. No money moves.
4. D opens Dispatch board, chooses Plan from booking, enters the booking ID and matching times, assigns the available truck and R, and confirms. Verify scheduled status. Check D cannot edit company membership. B must have no access to A's trip or expenses.
5. Use the driver API steps below. Refresh C's booking after in_transit and delivered. Check the milestone appears without private notes or driver identifiers.
6. O checks profit before costs. Expect incomplete totals and unknown net profit. D records fictional fuel 0.30 and tolls 0.05 PKR with today's date. Verify pending status. O reviews and approves both with reasons, certifies expenses and closes the delivered trip.
7. O checks the trip report and a report filtered to this isolated run. Revenue 1.25 minus 0.35 gives 0.90 PKR net and 72.00% margin. Check the breakdown, final status and persistence after reload. C must have no private profit view.

**Driver step for M01.** Use local Swagger at http://127.0.0.1:8000/docs in a separate session. Driver milestone controls were not identified in the web or Expo screens. Log in as R through POST /api/v1/auth/login and authorize with the returned access token. Use /api/v1/companies/{company_id} as the prefix. GET /my-assignments, find the assigned trip and verify GET /my-trips/{trip_id}. POST /assignments/{assignment_id}/acknowledge. POST /trips/{trip_id}/events once for each of pickup_started, picked_up, in_transit and delivered. Supply event and occurred_at with the current ISO timestamp on each call. Generate a fresh Idempotency-Key with [guid]::NewGuid() for each distinct write. Reuse the same key only for a retry of the same request. Expect 200 on acknowledgement and 201 on each event. Clear authorization afterward.

### M02. Negative cases with separate fictional records

- Repeat M01 with a stale quote, a conflicting resource reservation and an unrelated driver. Expect refusal and unchanged prior state in each case. Try delivery before pickup and confirm the trip remains unchanged.
- Use a second unstarted booking to request cancellation. Verify a single party cannot finalize it, then have the other approve and verify resources become available.
- Compare a matching recommendation with a truck one gram under capacity. The incompatible truck must be absent. Remove a required cost from an optimization proposal. Expect incomplete information and no automatic assignment.

### M03. Mobile customer

Sign in as C on Android, select Customer and Post. Try a zero weight and reversed window. Correct both. Deny camera access, verify the form survives, then attach a fictional gallery image. Interrupt the upload, reconnect and retry. Verify one load and one saved photo. Open Loads, compare T's offer from M04, dismiss and then confirm acceptance. Verify Trips shows the same booking and subsequent status updates. Sign out and check private screens cannot be reopened.

### M04. Mobile transporter

Use another session as T with company A selected. Browse the M03 route, test an empty filter and clear it. Confirm private stop details are absent. Reject zero PKR and a pickup at the exclusive window end. Submit the valid fictional M01 quote and check Offers. After C accepts, verify the active booking in Trips, then delivery in history. Switch to personal carrier and check company records disappear. Test expired session and offline retry without duplicate offers. Check accessible labels, touch targets, keyboard scrolling and small-screen layout on device.

## 4. Windows PowerShell reproduction

Run from the existing checkout. Stop on any nonzero exit code. No new dependencies are required.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Backend tests failed' }
Set-Location ..\frontend-web
npm.cmd run build
if ($LASTEXITCODE) { throw 'Web build failed' }
npm.cmd test -- --workers=2 --reporter=list
if ($LASTEXITCODE) { throw 'Edge tests failed' }
Set-Location ..\mobile-app
npm.cmd test
if ($LASTEXITCODE) { throw 'Mobile tests failed' }
npm.cmd run bundle -- --max-workers 2 --output-dir "dist/test-$([guid]::NewGuid())"
if ($LASTEXITCODE) { throw 'Android export failed' }
```

For manual checks run each server in a separate PowerShell terminal with QA settings. Use a trusted private Wi-Fi network and fictional accounts only. Replace the prompted IP with the PC's Wi-Fi IPv4 address from ipconfig. A phone's localhost refers to the phone. Use an Expo Go version compatible with this project. End the servers with Ctrl+C.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd run dev
```

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\mobile-app'
$pc = Read-Host 'PC Wi-Fi IPv4 address'
$env:EXPO_PUBLIC_API_URL = "http://${pc}:8000/api/v1"
npm.cmd start
```

## 5. Live marketplace browser regression

Run on the configured Windows development machine with the local PostgreSQL cluster running, the backend virtual environment, frontend dependencies, Node and Microsoft Edge installed. Keep loopback port 15173 free. No shared login or running web server is needed.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m scripts.test_auth --live-market
if ($LASTEXITCODE) { throw 'Live marketplace workflow failed' }
Get-ChildItem ..\frontend-web\test-results\live-market\*.png
~~~

The [runner](../backend/scripts/test_auth.py) creates a unique scratch database, applies migrations and grants, and seeds reference data and two fictional loads. [The API launcher](../backend/scripts/browser_market.py) uses an ephemeral loopback port. [The Edge test](../frontend-web/live-market.mjs) starts a dedicated Vite proxy and two isolated browser sessions. Both accounts register through the website and sign in through the real API. No login or marketplace response is mocked.

1. Publish a fictional 500 kg shipment from Lahore to Faisalabad. Only the new shipment should appear. Its private address must stay hidden.
2. Draft a price and loading requirements without a vehicle. Verify that submission is disabled. Register an available 600 kg Mazda on the offer page and verify the price and requirements survive. The backend suite separately verifies a direct request without a vehicle returns 403.
3. Submit fictional PKR 1.25, revise to PKR 1.35 and check only the current offer is shown for approval. Confirm the requirements appear in comparison, confirmation and booking details. These small values test arithmetic and do not represent commercial rates.
4. Dismiss the confirmation without a write. Confirm exactly once, reload both accounts and compare the accepted price and booking ID. Verify the shipment leaves the feed.

The runner removes the scratch database on exit. Screenshots in the ignored test-results folder are local evidence and may be overwritten by the next test run. This automated test covers personal transport through booking. The company dispatch, delivery and accounting steps of M01 remain separate.

## 6. Historical execution record

| Executed | Result |
| --- | --- |
| Two new PostgreSQL journey cases | Both passed and are included in the full suite below. |
| Backend including AI and database | 117 passed in 130.264 s. Alembic reported no drift. Ruff passed on test_journey.py. |
| Web | Vite production build succeeded. First Edge run had 17 passes and 2 failures. After fixing the dialog selector and event fixture, all 19 passed in 35.6 s. |
| Mobile | 14 Node tests passed. Offline Android JavaScript export succeeded. Fixed the misleading photo-specific 413 message for non-photo writes. |

Total of 150 passing automated tests across the final suites. The targeted run is counted once. The backend uses ASGI and PostgreSQL. Browser and mobile checks use simulated responses. No manual case above was executed. No physical device, emulator, Expo Go, iOS, live provider, sustained load or production environment was tested. Android device tooling was unavailable. The pricing test emitted a joblib/NumPy deprecation warning. Node reported conflicting console color settings. Neither warning failed a suite.
