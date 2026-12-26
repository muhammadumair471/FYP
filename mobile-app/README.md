# Dispatch AI mobile

React Native and Expo SDK 58 for Android and iOS. Mobile and web use the same FastAPI /api/v1 endpoints and database. This client has its own native views. The only public environment value is EXPO_PUBLIC_API_URL. Never put passwords, JWT secrets or database credentials into Expo variables.

## Windows setup

Use Node 22.13 or newer within 22.x, or a supported recent LTS. This checkout was tested with Node 22.20 and npm 10.9.3. Install [Expo Go](https://expo.dev/go) compatible with SDK 58 on the target. For an emulator, install [Android Studio](https://developer.android.com/studio) and start a virtual device in Device Manager.

Use the existing [database](../backend/POSTGRESQL.md) and [authentication](../backend/AUTH.md) settings. A working database with active locations and vehicle categories is required. No new database migration is needed. Use fictional accounts on a local test instance. Seed accounts are locked.

### Android Studio emulator

In terminal 1 start FastAPI if port 8000 is free. Skip startup if the configured API is already running.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

In terminal 2 install once, verify the API and start Expo Go on the running emulator.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\mobile-app'
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/db
npm.cmd ci
$env:EXPO_PUBLIC_API_URL = 'http://10.0.2.2:8000/api/v1'
npm.cmd run android
~~~

Android Emulator maps 10.0.2.2 to the development computer's loopback. localhost on the emulator or phone refers to that device. The emulator must be visible to adb. Check with the standard Windows SDK location.

~~~powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" devices
~~~

### Physical phone on trusted private Wi-Fi

Use only fictional credentials over development HTTP. Use trusted HTTPS for real data, release builds or devices blocking cleartext. Keep PostgreSQL on loopback. Never expose the database or forward ports on the router. In terminal 1 find the PC's active Wi-Fi IPv4 address and start a separate API on that interface, leaving the web server on port 8000 unchanged.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
Get-NetIPConfiguration | Where-Object IPv4DefaultGateway | Select-Object InterfaceAlias,IPv4Address
$ip = (Read-Host 'Enter the PC Wi-Fi IPv4 address').Trim()
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host $ip --port 8001
~~~

In terminal 2 use the same address. Run npm.cmd ci once here if the emulator setup was skipped.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\mobile-app'
$ip = (Read-Host 'Enter the same PC Wi-Fi IPv4 address').Trim()
$env:EXPO_PUBLIC_API_URL = "http://${ip}:8001/api/v1"
Write-Output "$env:EXPO_PUBLIC_API_URL/health/db"
npm.cmd start -- --lan --clear
~~~

Open the printed health URL in the phone browser. Expect status ok. Scan Metro's QR code in Expo Go on Android or Camera on iOS. Allow private-network access only for the development services if prompted. If the health check fails, check Wi-Fi client isolation, VPN, firewall and the listening IP. The QR server and API are separate. Metro tunneling alone cannot expose the API. Restart Metro after changing the environment or switching devices. Stop temporary services with Ctrl+C.

## Session and navigation

- App.js registers and signs in through the existing auth endpoints. SecureStore holds only the short-lived bearer token, API address and expiry. Local sign-out removes the record. Access expiry (currently 15 minutes), an API 401 or an API URL change requires login. The web refresh and revocation flow requires its secure cookie and CSRF proof. This client omits cookies and does not revoke a copied token on the server. A native refresh and revocation contract is future work.
- src/Navigation.js handles tabs, details, role selection and Android back. Personal carriers and companies with bidding permission have distinct workspaces. Users with multiple roles can switch via Account. Fleet and administration features remain on the web.
- src/api.mjs contains request timeouts, scoped headers, cursor pagination, idempotent retries and PKT validation. The server enforces permissions, load eligibility, capacity, reservations and offer acceptance.
- src/Screens.js, src/Forms.js, src/Vehicles.js and src/ui.js implement the native journeys. Shipment entry uses city and address, date and time in Pakistan, and optional notes. Optional shipment photos use camera or system gallery selection. Map selection, notifications, offline queues and GPS are outside this increment. Trip status shows booking events. Payments remain direct.
- index.js, app.json, package.json and package-lock.json define startup, Expo settings and dependencies. The Android and iOS identifiers are provisional for development.

## Verification

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\mobile-app'
npm.cmd test
npx.cmd expo install --check
$env:EXPO_PUBLIC_API_URL = 'https://example.invalid/api/v1'
npx.cmd expo export --platform all --max-workers 2
~~~

The example.invalid address is deliberately inert for bundle verification. Set the emulator or phone address again before starting development. tests/api.test.mjs and tests/market.test.mjs use Node's test runner and fictional inputs.

1. Register two fictional accounts, customer and transporter. Check wrong-password handling, cold restart within expiry, sign-out, and login after expiry.
2. As customer, post a future load from one catalog city to another. Test invalid weight and window. Verify a published load appears and that a saved draft can be published after an interruption.
3. As the separate personal carrier, open Account → Personal vehicles. Register a fictional available vehicle with the matching category and sufficient registered kilograms covering the pickup date. Check that an overweight load is excluded. Browse, open the shipment and verify private addresses are absent.
4. Submit a fictional PKR 1.25 quote marked fictional in notes. Verify the pickup end is excluded, delivery must be later and a second active quote is blocked. Refresh Offers.
5. Sign in as customer, open the shipment, compare offers and confirm acceptance. Verify Trips and event history on both accounts. Check offline payment status. No money moves.
6. With a multi-role account, switch carrier scopes. Verify no other carrier's offers or bookings are visible. Turn Wi-Fi off during a read and refresh after reconnecting. Test Android hardware Back and keyboard scrolling on a narrow screen.

## Shipment and booking acceptance checklist for Android

Use the physical phone setup above. Keep both the LAN API and Metro running throughout. If dependencies are already installed from an earlier checkout, run npm.cmd ci again in mobile-app before launching Expo. Test with fictional records, including non-sensitive test images.

- **Customer photos.** Open Post. There should be no camera prompt on startup or when opening the form. Tap Gallery to select a single image with the system picker. Cancel and verify the form survives. Tap Camera and deny permission. Confirm the settings shortcut appears, then use Gallery instead or allow camera access. Select up to five photos and check that the sixth cannot be added. Remove a pending photo. Check preview thumbnails. The client creates JPEG copies with a longest side of at most 1,800 pixels for images with known dimensions. Each processed photo must be within 5,000,000 bytes and 12 million pixels. The API validates uploads again.
- **Interrupted upload.** After draft creation, interrupt Wi-Fi. Do not publish until the remaining photos upload successfully. Reconnect and retry in the same form. Confirm the number of already uploaded images stays constant and the draft is published only once. A retry reuses the photo request key. If you leave the form, reopen the draft in Loads and reselect any unsent images. Pending selections live only in memory. Previously uploaded images are represented by their count. Only the customer uses the shipment image API.
- **Transporter discovery.** On Browse, filter by pickup, destination, PKT pickup date, category and minimum/maximum kilograms. Reject an inverted range and invalid dates. Test an exact-weight match, sorting, a zero-result search and Clear all. Open a result and return with Android Back. Filters should persist until the workspace changes. Check no private description, address, photos or phone number appears. Submit a fictional quote, then inspect Offers.
- **Compare and accept.** Use two eligible test carriers for different offers. In Loads, open the shipment and compare by price, earliest pickup or earliest delivery. Cancel confirmation once. Then accept and verify the agreed price, carrier, booking ID and direct arrangement. No payment is collected.
- **Bookings.** On both devices open Trips, then Booking details and Trip status. Refresh after an authorized milestone. Transporters initially see confirmed, scheduled and in-transit bookings. Switch to history to include delivered and cancelled work.
- **Accessibility.** With TalkBack and increased font size, verify selectable fields announce purpose and value, tabs announce selection and individual load buttons identify the record. Check keyboard scrolling, errors and the 48-unit minimum button size.

The screens use the existing FastAPI contracts in [Loads](../backend/LOADS.md), [Offers](../backend/OFFERS.md) and [Bookings](../backend/BOOKINGS.md). src/Filters.js and src/Photos.js implement the native controls. src/market.mjs handles query construction, active booking selection, validation and upload sequencing. Expo Go uses its own permission descriptions. Custom permission text from app.json applies to a new native build.
