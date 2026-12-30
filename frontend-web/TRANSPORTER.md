# Transporter portal

Use [the web setup](README.md), [database guide](../backend/POSTGRESQL.md) and [marketplace API](../backend/OFFERS.md) to configure a checkout. The existing authenticated Axios client defaults to the Vite proxy at /api/v1. Keep secrets outside Vite. Apply migration 0016 and refresh runtime grants before using the updated feed.

## Find customer shipments

Sign in with a transporter account separate from the posting customer. Browse first without a vehicle. To submit an offer as a personal carrier open **Quote a price → Vehicle for this offer → Add vehicle**, enter the real registration, category, capacity in kg, current city and availability. Set status to available and the exclusive end date after the pickup day. For company work, use the authorized company carrier and have the fleet owner manage vehicles.

Open **Available loads → Refresh loads**. Clear any filters. Published, open, unexpired customer shipments appear regardless of vehicle registration, category or capacity unless you apply filters. Self and own-company listings remain excluded. A customer or their own carrier company cannot bid on that shipment. Old browser samples and demo activity are disconnected. No browser-only data is uploaded or deleted.

## Send a price to the customer

Choose **Available loads → Quote a price**. Enter your own total in PKR, pickup inside the published window and a later delivery time in Pakistan time. Enter optional **Requirements for the customer**, such as loading staff, without contact details. On the personal offer page you can register or edit your truck without leaving the form. The price, estimates and requirements stay in the form while you do so. Reloading or leaving the page discards unsent entries. Select **Submit offer** once the vehicle matches. The server still checks reservations and permissions. A matching vehicle is required. The pending price appears in **My offers** under **Awaiting customer approval**.

To change a pending price choose **Revise offer**, check the prefilled times, enter the new amount and select **Send revised offer**. The server checks the revision and vehicle again. Refresh if the offer changed or the customer already booked. A submitted price does not create a booking or take payment.

After approval, reopen **My offers** to see the accepted status and open **Bookings**. The customer approves one price and competing offers close.

## Windows PowerShell

With the configured local database running, start each missing server in a separate terminal. Skip processes already serving these ports.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
.\.venv\Scripts\python.exe -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Grant failed' }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd run dev
~~~

Run checks in a third terminal with Microsoft Edge installed.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/db
npm.cmd run build
npm.cmd test -- --workers=1 --timeout=35000
~~~

## Manual acceptance

Use fictional accounts in a disposable test environment. Use the [fleet examples](../backend/FLEET.md) to register an available vehicle with actual capacity and a separate customer to publish a compatible future load. Find loads opens the authenticated board. If multiple carriers are available, select the intended one. Within a transporter workspace Find loads preserves its scope.

1. Open [the dashboard](http://localhost:5173/dashboard). Sign in as a transporter. Open the personal transporter dashboard and check the scope name. Repeat for a company that grants bidding authority. An account with only the customer role must be denied on /dashboard/transporter/personal/overview.
2. Open Available loads. Select both cities, the Pakistan pickup date, vehicle category and equal minimum and maximum weights matching the shipment. Verify the inclusive result. Reverse the weight range and check the validation message. Exclude the shipment, check the empty state, then clear filters. With over 12 matches try Next page and First page.
3. Verify an overweight load or incompatible category is visible but the server rejects its offer. Repeat with no vehicle. Open a listing and check its window and dimensions. Check that no private address, customer phone, driver, registration or fleet list appears. Register an available matching vehicle and retry the offer.
4. Try a zero price, pickup at the window end and delivery before pickup. Each must prevent submission. Use a fictional test amount of PKR 1.25 and valid future PKT times. Label notes as fictional. Confirm My offers shows submitted. Reopen the load and verify a second quote is blocked. For an interrupted request retry unchanged without leaving the form to reuse its request key.
5. Accept as the separate customer. Reopen My offers and filter accepted. Check Active bookings, select the confirmed booking and refresh Trip status. Compare the event times to the customer history. Payment stays offline. A completed booking should appear under delivered and disappear from active results.
6. Switch to another carrier. Paste the earlier booking URL with the new scope and verify access is denied. Try an unauthorized company UUID and verify no marketplace requests. Check X-Carrier-Id follows the authorized membership or personal carrier. No fleet endpoints are used by these pages.
7. Simulate an offline read after sign-in and restore connectivity. Retry should reload the section. Repeat at 360 px and desktop width and check for horizontal scrolling and keyboard access.

## Source map

- [Route selection](src/routes/AppRoutes.jsx) and [workspace links](src/routes/workspaces.js) choose the authorized scope.
- [Carrier context](src/transporter/carrier.js) and [portal](src/transporter/Portal.jsx) provide scoped reads, dashboard, offers, bookings and event history.
- [Load views](src/transporter/Loads.jsx) provide discovery, detail and quotation. Shared customer portal controls and responsive styles are reused.
- [Playwright tests](transporter.spec.js) use fictional API fixtures. They test browser behavior separately from backend authorization.

Trip status is a read-only view of booking milestones. Active includes confirmed, scheduled and in transit. Each status has independent pagination. The overview previews up to three rows per list or booking status. Refresh to see external updates. The submission form supports one active offer per carrier and load. Revisions, withdrawal and scheduling are separate API operations outside these pages.
