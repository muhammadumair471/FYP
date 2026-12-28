# Dispatch AI • User manual

[Report](FYP-REPORT.md) · [Demo and viva](FYP-DEFENSE.md)

## 1. Open in a browser

Open [Dispatch AI](http://localhost:5173/) in Chrome or Edge. Choose Register for a new account or sign in to [Workspace](http://localhost:5173/dashboard). The [Swagger page](http://127.0.0.1:8000/docs) is for API operations. The landing page and demo activity alone do not establish that a database write succeeded.

After a restart use the following commands in separate PowerShell windows on the configured development PC. Skip processes already running. For a new machine follow [database](../backend/POSTGRESQL.md), [authentication](../backend/AUTH.md) and [web](../frontend-web/README.md) setup. Keep credentials out of screenshots and Git.

**Window 1** starts the existing database if stopped and runs the API.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$ErrorActionPreference='Stop'
$pgHome=Join-Path $env:LOCALAPPDATA 'DispatchAI'
$pgCtl=Join-Path $pgHome 'pgsql\bin\pg_ctl.exe'
$data=Join-Path $pgHome 'data'
& $pgCtl -D $data status
if ($LASTEXITCODE -eq 3) { & $pgCtl -D $data -l "$pgHome\postgres.log" -w start }
if ($LASTEXITCODE) {throw 'Database unavailable'}
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

**Window 2** starts the website after the API reports application startup complete.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
$health = Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/health/db'
if ($health.status -ne 'ok') { throw 'Check database readiness' }
$env:DISPATCH_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev -- --host localhost --port 5173 --strictPort --open
~~~

Leave both windows open while presenting. Check [database readiness through the web app](http://localhost:5173/api/v1/health/db) for status ok. A temporary 500 during startup warrants a retry after the API becomes ready. If the connection is refused, check both windows and ports. Use Ctrl+C to stop each foreground server you started. For the independent Compose database follow [Deployment](DEPLOYMENT.md) including catalog initialization and use API port 18000 instead. Container operation remains unverified.

## 2. Set up the demonstration

Use isolated fictional data and different browser profiles. Seed accounts are locked. Register separate accounts for the customer, bidding representative, owner, dispatcher and driver. Use Companies and invitations in Workspace to create a company. Invite existing members by email, grant appropriate bidding rights to the company representative and have invitees accept in their own sessions. Verify the selected role and company ID before acting.

The owner adds a vehicle with a unique test registration, active category, actual positive registered kilograms, city and availability. Link the driver to the accepted member. Check both calendars cover the planned period. Confirm active cities and categories are populated.

## 3. Public marketplace

1. **Customer** creates a shipment with both stops, future pickup window, goods category and description, kilograms and vehicle category. Add dimensions, handling notes and an allowed fictional photo as needed. Save and publish. Confirm the record in My loads.
2. **Transporter** selects the company carrier for this demo. Filter available loads by route, date, category and capacity. Check public detail hides private addresses. Submit a positive PKR amount, pickup within the window, later delivery and optional note. Verify My offers. Check existing offers before retrying a failed submission.
3. **Customer** compares verification, bidder identity, amount, timing and notes. Confirm the desired revision. Open booking details to verify the agreed amount and follow progress. Payment is arranged directly. Before transit a cancellation request requires the other party's decision.

## 4. Fleet operations

1. The authorized carrier supplies the confirmed company booking ID from Trip status. The dispatcher opens Dispatch board → Plan from booking, selects valid times and saves. Internal jobs can also originate private trips.
2. Before assignment, an authorized dispatcher can call POST /api/v1/companies/{company_id}/ai/matching in Swagger with the planned trip_id. Check reasons and missing inputs. Only the owner runs /ai/optimize with costed alternatives. These recommendations reserve nothing.
3. Select the available compatible truck and linked driver, confirm and inspect the reservation. If a conflict appears, reload the schedule and resolve it before retrying.
4. **Driver** logs in privately via POST /api/v1/auth/login in Swagger and selects Authorize using the access token. Hide authentication from projection. Under /api/v1/companies/{company_id} use GET /my-assignments and GET /my-trips/{trip_id}. Use the assignment ID for POST /assignments/{assignment_id}/acknowledge.
5. Use POST /trips/{trip_id}/events separately for pickup_started, picked_up, in_transit and delivered. Supply event and occurred_at with increasing actual offset timestamps. Delay and issue_reported preserve the current stage. Generate a fresh Idempotency-Key for each distinct write that requires one. Reuse a key only on an identical retry.

~~~powershell
[guid]::NewGuid().ToString()
[DateTimeOffset]::Now.ToString('o')
~~~

6. Refresh the customer's booking to see permitted milestones. Clear Swagger authorization when finished. For more detail see [trip operations](../backend/TRIPS.md).
7. Record expense category, PKR amount, date, optional notes and receipt metadata on the correct trip. Corrections supersede earlier entries. The owner decides pending items with reasons, certifies complete costs after delivery and closes the trip. Select a report range containing the trip and export permitted CSV records. Missing revenue or unresolved costs require review. Reopen closed work before corrections and recertify.

## 5. Admin, notification and mobile use

Open the notification bell in the intended scope, read an event and check the unread count. Existing admins can filter queues, inspect permitted case evidence, enter a decision reason and verify audit history. Ordinary registration cannot grant admin access.

For the Android emulator with the configured native backend use a third terminal.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\mobile-app'
$env:EXPO_PUBLIC_API_URL = 'http://10.0.2.2:8000/api/v1'
npm.cmd start
~~~

On a physical phone use the computer's reachable LAN address on trusted Wi-Fi with a suitably bound API and restricted firewall. Phone localhost means the phone. See [mobile setup](../mobile-app/README.md) and [build guide](../mobile-app/BUILD.md). Customers use Post, Loads and Trips. Transporters use the feed, Offers and Trips. Grant camera or gallery access only when attaching an image. Sign in again after expiry. Sign out of each profile after the demo.
