# Transporter portal

Use [the web setup](README.md), [database guide](../backend/POSTGRESQL.md) and [marketplace API](../backend/OFFERS.md) to configure a checkout. The existing authenticated Axios client defaults to the Vite proxy at /api/v1. Keep secrets outside Vite. Apply migration 0016 and refresh runtime grants before using the updated feed.

## Find customer shipments

Sign in with a transporter account separate from the posting customer. You can browse, submit and revise offers without registering a vehicle. Company representatives still need bidding permission.

Open **Available loads → Refresh loads**. Clear any filters. Published, open, unexpired customer shipments appear regardless of vehicle registration, category or capacity unless you apply filters. Self and own-company listings remain excluded. A customer or their own carrier company cannot bid on that shipment. Old browser samples and demo activity are disconnected. No browser-only data is uploaded or deleted.

## Send a price to the customer

Choose **Available loads → Quote a price**. Enter your own total in PKR, pickup inside the published window and a later delivery time in Pakistan time. Enter optional **Requirements for the customer**, such as loading staff, without contact details. Select **Submit offer**. The pending price appears in **My offers** under **Awaiting customer approval**.

To change a pending price choose **Revise offer**, check the prefilled times, enter the new amount and select **Send revised offer**. The server checks the revision and your bidding permission. Refresh if the offer changed or the customer already booked. A submitted price does not create a booking or take payment.

After approval, reopen **My offers** to see the accepted status and open **Bookings**. The customer approves one price and competing offers close.

Open **Bookings → Select vehicle · Trip status**. Choose an available personal vehicle or use **Add vehicle**. Enter its registration, actual capacity, category, city and dates covering pickup through delivery. Availability ends at the start of the end date. Select the registration, review the approved times and choose **Schedule pickup**. The server checks compatibility and conflicting reservations. For company bookings the fleet owner or dispatcher assigns a truck and driver on the dispatch board.

## Truck profiles

An independent driver who carries loads personally uses the Transporter workspace. Open **Manage trucks → Add vehicle** from the personal overview, or use **My vehicles**. Save each registration separately. Choose or type a body style, enter usable cargo length in feet and enter the registered maximum payload in kg. Set unavailable while busy. Review and edit each record from My vehicles. Company drivers retain their existing permissions.

Try two fictional trucks with different body types and lengths, then reload. Verify the saved details and mark one unavailable before scheduling. Only matching available trucks should be selectable. No vehicle registration is needed to send a quote.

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

Use fictional accounts in a disposable test environment. Use a separate customer to publish a future load. Find loads opens the authenticated board. If multiple carriers are available, select the intended one. Within a transporter workspace Find loads preserves its scope.

1. Open [the dashboard](http://localhost:5173/dashboard). Sign in as a transporter. Open the personal transporter dashboard and check the scope name. Repeat for a company that grants bidding authority. An account with only the customer role must be denied on /dashboard/transporter/personal/overview.
2. Open Available loads. Select both cities, the Pakistan pickup date, vehicle category and equal minimum and maximum weights matching the shipment. Verify the inclusive result. Reverse the weight range and check the validation message. Exclude the shipment, check the empty state, then clear filters. With over 12 matches try Next page and First page.
3. Submit a price and requirements with no vehicle. Verify the customer can approve. Check that scheduling excludes under-capacity and incompatible trucks. Register a matching vehicle, select it and schedule. Verify both accounts see scheduled and private fleet records stay hidden.
4. On a new shipment try a zero price, pickup at the window end and delivery before pickup. Each must prevent submission. Use a fictional test amount of PKR 1.25 and valid future PKT times. Label notes as fictional. Confirm My offers shows submitted. Reopen the load and verify a second quote is blocked. For an interrupted request retry unchanged without leaving the form to reuse its request key.
5. Accept as the separate customer. Reopen My offers and filter accepted. Check Active bookings, select the confirmed booking and refresh Trip status. Compare the event times to the customer history. Payment stays offline. A completed booking should appear under delivered and disappear from active results.
6. Switch to another carrier. Paste the earlier booking URL with the new scope and verify access is denied. Try an unauthorized company UUID and verify no marketplace requests. Check X-Carrier-Id follows the authorized membership or personal carrier. Personal vehicle requests must stay in the signed-in user’s scope.
7. Simulate an offline read after sign-in and restore connectivity. Retry should reload the section. Repeat at 360 px and desktop width and check for horizontal scrolling and keyboard access.

## Source map

- [Route selection](src/routes/AppRoutes.jsx) and [workspace links](src/routes/workspaces.js) choose the authorized scope.
- [Carrier context](src/transporter/carrier.js) and [portal](src/transporter/Portal.jsx) provide scoped reads, dashboard, offers, bookings and event history.
- [Load views](src/transporter/Loads.jsx) provide discovery, detail and quotation. Shared customer portal controls and responsive styles are reused.
- [Playwright tests](transporter.spec.js) use fictional API fixtures. They test browser behavior separately from backend authorization.

Trip status shows booking milestones and supports scheduling confirmed personal bookings. Active includes confirmed, scheduled and in transit. Each status has independent pagination. The overview previews up to three rows per list or booking status. Refresh to see external updates. The submission form supports one active offer per carrier and load. Revise a pending quote from My offers. Withdrawal is a separate API operation.
