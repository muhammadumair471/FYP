# Private fleet web dashboard

Open [Workspace](http://localhost:5173/dashboard) and choose **Companies and invitations** to create a company or accept an invitation. Return to Workspace and select the company and role. Every company page displays the name, shortened ID and active role. The server checks authorization for each request. Signing in as a dispatcher does not grant owner access. A dispatcher can create a separate company like any other account.

## Run locally

Use the existing [web setup](README.md) and [PostgreSQL configuration](../backend/POSTGRESQL.md). No new dependencies or migrations are needed. Run each server in a separate Windows PowerShell terminal if it is not already running.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd run dev
~~~

Verify from another terminal with Microsoft Edge installed and local test database access configured.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/db
npm.cmd run build
npm.cmd test -- --workers=1 --timeout=35000
Set-Location ..\backend
.\.venv\Scripts\python.exe -m scripts.test_auth
~~~

## Manual acceptance plan

Use separate fictional owner, dispatcher, driver and unrelated company accounts on a test server. Do not enter real licence or financial information.

1. Create two companies. Check the name, role and ID when switching. Invite existing dispatcher and driver accounts to the first company and accept in their own sessions. Check the owner can edit the dispatcher flags. The roster API identifies members by account UUID. Check that no role from one company carries into the other.
2. As owner, edit operating areas and verify the verification state resets. Register the active driver with a fictional licence and add a vehicle. Reject zero capacity and an inverted date window. Set maintenance and off duty, filter each list, then restore availability. Check overview counts against the lists. Counts use all cursor pages. Available means recorded status, independent of calendar commitments.
3. As dispatcher, open overview, vehicles and drivers. Verify no company or asset edit buttons, contacts for individual drivers, team management, profit or expense decisions. Try /dashboard/dispatcher/COMPANY_ID/members and /dashboard/owner/COMPANY_ID/profit using the company's UUID. Expect denial. Repeat with an unrelated company and a driver-only login. Verify API rejection separately with the backend tests.
4. Create an internal job with distinct cities and a future pickup. Plan on that date in PKT. Reschedule while planned. Check an undersized truck is excluded. Assign an available pair. Attempt another trip with an overlapping reservation and verify rejection. Refresh and check the original assignment remains. Verify the overview chart changes using real trip statuses.
5. For a marketplace trip, copy the confirmed company booking ID from the authorized carrier's Trip status page. Plan from booking within the agreed pickup window. Verify wrong-company IDs fail. The dispatcher does not need carrier bidding rights. The server checks booked category, capacity, time and conflicts.
6. Enter a fictional PKR 1.25 fuel expense from trip details. Add a second test cost from the company ledger, selecting the same trip. Verify both are pending. Correct an entry and verify the previous row is superseded. Review as owner. Open another trip without costs and verify unknown expenses and incomplete estimates.
7. After the assigned driver completes delivery using the [trip API](../backend/TRIPS.md), resolve pending costs, certify and close a trip with known revenue. Verify the [report](../backend/EXPENSES.md) shows finalized revenue minus recorded costs, and that a date range excluding it has unknown totals. Reopening should remove it from final totals.
8. Repeat at 360 px and desktop width. Check navigation, dialogs, scrolling, keyboard focus and empty states. Disconnect during a read and retry after reconnecting. Retry uncertain writes without editing or closing the dialog to reuse the request key.

## Files in frontend-web

- src/routes/AppRoutes.jsx, src/routes/workspaces.js and src/layouts/Workspace.jsx provide protected routes and role links.
- src/fleet/Fleet.jsx loads company-scoped records and renders the overview. src/fleet/shared.jsx provides form and request helpers. src/fleet/fleet.css defines responsive styling.
- src/fleet/Team.jsx handles setup, settings and permissions. src/fleet/Assets.jsx handles vehicles and drivers.
- src/fleet/Dispatch.jsx contains the board, planning, assignment and detail views. src/transporter/Portal.jsx displays the booking ID for handoff.
- src/fleet/Finance.jsx handles expenses and reports. fleet.spec.js uses fictional fixtures for browser access tests.

The UI fetches complete lists for the current page on demand. Large fleets may need server-side aggregate queries and virtualized lists. Refresh to see changes made by other users. Receipt file uploads, assignment replacements and driver milestone entry are outside these pages.
