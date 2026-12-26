# Dispatch AI web client

The [customer portal](CUSTOMER.md) connects Post a load, My loads, offer comparison, bookings and trip status to FastAPI. Other role workspaces remain read-only. Sample cards on the homepage, /loads and /demo/activity still use a separate local **Demo** marketplace. Use only fictional freight there. Existing email-only demo profiles cannot authenticate. The older dispatch-demo-v1 storage key is left untouched.

## Windows PowerShell

For a fresh machine follow [database setup](../backend/POSTGRESQL.md), [backend installation](../backend/README.md) and [auth configuration](../backend/AUTH.md) first. The commands below use the existing local cluster and Python environment. Skip servers already running. No new dependencies are required.

### Terminal 1 — database and API

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$pg = Join-Path $env:LOCALAPPDATA 'DispatchAI'
$ctl = Join-Path $pg 'pgsql\bin\pg_ctl.exe'
& $ctl -D "$pg\data" status
if ($LASTEXITCODE -eq 3) { & $ctl -D "$pg\data" -l "$pg\postgres.log" -w start }
if ($LASTEXITCODE) { throw 'Database unavailable' }
$py = '.\.venv\Scripts\python.exe'
& $py -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $py -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Permission setup failed' }
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

### Terminal 2 — React

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
if (!(Test-Path .\node_modules\.bin\vite.cmd)) { npm.cmd ci }
if (!(Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
~~~

Open http://localhost:5173/login. Keep both terminals running. Vite proxies /api/v1 to http://127.0.0.1:8000. The optional DISPATCH_API_TARGET environment variable changes the development proxy target. VITE_API_BASE_URL defaults to /api/v1. Use only a trusted public URL in Vite configuration. Never include a signing key, database URL, password or other secret. Restart Vite after changing environment files.

The backend CORS_ORIGINS must include the precise browser origin, e.g. http://localhost:5173. Keep the same hostname when testing. In production use HTTPS and route /api/v1 to FastAPI before the React index.html fallback. Preserve Origin, Set-Cookie, Authorization and X-CSRF-Token. For separate hosts use credentialed, same-site HTTPS with explicit origins. The refresh cookie path is /api/v1/auth. If a browser rejects Secure cookies over loopback HTTP, use local HTTPS and configure that origin.

### Terminal 3 — verification

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
Invoke-RestMethod http://localhost:5173/api/v1/health/db
npm.cmd run build
if ($LASTEXITCODE) { throw 'Build failed' }
npm.cmd test -- --workers=1
if ($LASTEXITCODE) { throw 'Browser tests failed' }
~~~

Playwright uses installed Microsoft Edge. Browser regression tests use fictional API responses. They never create accounts on the configured API. Use the manual checks below against a development database for an integrated test.

## Manual checks

1. Open /profile while signed out. Expect /login. Try incorrect credentials and verify a generic error. Use Create an account with a fresh test email, a full name and a unique 12–128 character passphrase containing at least four distinct characters. Only Customer and Transporter are public registration choices.
2. Confirm the original protected page opens after sign-in. Open the profile menu, select Workspace, then My loads as a customer. The empty state is expected for a new account. Visit /dashboard on a transporter account and check available loads, offers, carrier bookings and personal vehicles.
3. Reload a protected page. Expect POST /auth/refresh followed by profile and grant requests. Check cookie attributes in browser tools without copying credentials. Access JWTs live in memory. The rotating refresh cookie is Secure, HttpOnly and SameSite Strict. Only the separate CSRF proof uses sessionStorage. A new tab without that proof requires login. Login and logout signal other open tabs to clear their session. Web Locks serialize rotation where available. Reauthenticate if a duplicated tab loses its proof.
4. With existing test memberships select Refresh roles. Verify each company has separate navigation for owner, dispatcher or driver. Only authorized company transporters see company bidding links. Owners can read fleet profit. Drivers can read their assignments. Admin access displays current grant information only. Admin verification endpoints are pending. The backend enforces authorization on every data request.
5. As a customer enter /dashboard/admin/personal/roles. Expect an unavailable section. Try a different company's workspace URL and verify no records appear. At phone width check the menu, keyboard navigation, Escape and profile dropdown.
6. Stop the API temporarily. Check login errors and section retry. Successful logout revokes the session. If the server is unavailable the app clears local access and warns that revocation could not be confirmed. An expired or rejected refresh returns to login. Concurrent 401s share one refresh. Only GET requests are automatically retried once.
7. In Demo activity, keep sample information fictional. The demo stores only sample activity and account identifiers for attribution. Clearing demo storage never deletes a backend account.

## Changed files

| Files | Purpose |
| --- | --- |
| [.env.example](.env.example), [Vite config](vite.config.js), [ignore rules](../.gitignore) | Public configuration and local API proxy |
| [Axios and session state](src/services/api.js), [React hook](src/hooks/useSession.js) | Login, refresh, authenticated requests, role loading and logout |
| [Auth page](src/pages/AuthPage.jsx), [profile menu](src/components/ProfileMenu.jsx), [navigation](src/components/Navigation.jsx), [styles](src/shell.css) | Forms, errors, responsive layout and account actions |
| [Routes](src/routes/AppRoutes.jsx), [role groups](src/routes/workspaces.js), [workspace](src/layouts/Workspace.jsx) | Protected routes, company scopes, profile and live views |
| [Demo context](src/context/DemoContext.jsx), [fixtures](src/market.js) | Preserve fictional freight without local authentication |
| [Auth fixture](auth.fixture.js), [auth tests](auth.spec.js), [shell tests](shell.spec.js), [market test](market.spec.js) | Session, mobile, keyboard and demo regression coverage |
| [Root README](../README.md), [API README](../backend/README.md), this guide | Setup and integration boundaries |
