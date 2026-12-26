# Dispatch AI backend

This is the web-first FastAPI foundation. The [PostgreSQL guide](POSTGRESQL.md) covers server startup, roles, Alembic migrations and rollback. See [database models, tenant access and fictional demo data](MODELS.md). See [authentication and permissions](AUTH.md) for the signing key and integration tests. See [profile and company onboarding](ONBOARDING.md) for membership APIs. See [fleet setup and private documents](FLEET.md) for vehicle and driver APIs. See [shipment posting and private photos](LOADS.md) for customer and carrier examples. See [transporter offers](OFFERS.md) for discovery filters, quotation and comparison examples. See [offer acceptance and booking history](BOOKINGS.md) for direct arrangements and cancellations. See [private dispatch](TRIPS.md) for assignments and driver updates. See [trip costs and profit](EXPENSES.md) for expense review and reporting. The [business API contract](../docs/api/v1/README.md) describes future work. The [web shell](../frontend-web/README.md) uses API accounts. Demo freight actions remain browser-local.

## Windows PowerShell setup

Use the existing Python 3.13.5 Anaconda interpreter on this machine to create an isolated virtual environment. If Python is installed elsewhere, change only the bootstrap interpreter path. Activation is optional because the commands call the environment's interpreter directly.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
if (!(Test-Path '.\.venv\Scripts\python.exe')) {
    & "$HOME\anaconda3\python.exe" -m venv .venv
    if ($LASTEXITCODE) { throw 'Could not create backend virtual environment' }
}
$python = '.\.venv\Scripts\python.exe'
& $python --version
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& $python -m pip check
if ($LASTEXITCODE) { throw 'Dependency check failed' }
if (!(Test-Path '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
& $python -m unittest discover -s tests -v
if ($LASTEXITCODE) { throw 'Backend tests failed' }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
~~~

## Restart after setup

If port 8000 is already in use by this backend, use the running server or stop it with Ctrl+C before restarting.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
~~~

## Verify in a second PowerShell window

~~~powershell
$base = 'http://127.0.0.1:8000'
foreach ($path in '/health', '/api/v1/health') {
    $health = Invoke-RestMethod -Uri "$base$path"
    if ($health.status -ne 'ok') { throw "Unexpected result from $path" }
    Write-Output "$path OK"
}
$docs = Invoke-WebRequest -UseBasicParsing -Uri "$base/docs"
if ($docs.StatusCode -ne 200 -or $docs.Content -notmatch 'SwaggerUIBundle') { throw 'Swagger HTML missing' }
(Invoke-RestMethod -Uri "$base/openapi.json").paths.PSObject.Properties.Name
$headers = @{ Origin='http://localhost:5173'; 'Access-Control-Request-Method'='GET' }
(Invoke-WebRequest -UseBasicParsing -Method Options -Uri "$base/api/v1/health" -Headers $headers).Headers['Access-Control-Allow-Origin']
~~~

Both health paths return HTTP 200 with `{"status":"ok"}`. Open [Swagger UI](http://127.0.0.1:8000/docs) to see health and authentication operations. FastAPI's default interactive UI loads external browser assets. The [OpenAPI JSON](http://127.0.0.1:8000/openapi.json) is served locally. The two liveness checks stay independent of PostgreSQL. [Database health](http://127.0.0.1:8000/api/v1/health/db) runs SELECT 1 and returns 503 if unavailable.

## Configuration

- [app/core/config.py](app/core/config.py) uses pydantic-settings. Environment variables override backend/.env. Restart after editing settings. Never commit private configuration. [The example](.env.example) contains only development origins and a commented DSN template.
- CORS_ORIGINS is a JSON array of exact browser origins. The example covers Vite on port 5173 and Expo Web on 8081 for both localhost and 127.0.0.1. Replace entries if the dev server uses another port. Include the scheme and omit paths, query strings and credentials. Wildcards are rejected. With no setting the list is empty. Use only trusted HTTPS origins in deployment. GET, POST, PATCH and DELETE support credentialed requests from allowed origins.
- Native Expo clients do not rely on browser CORS. The loopback server is for this computer only. A physical phone would require a reachable development host and network configuration. No LAN listener is enabled here.
- DATABASE_URL is required for database health. MIGRATION_DATABASE_URL belongs only in .env.migrations or the migration environment. [app/database/session.py](app/database/session.py) constructs a SQLAlchemy session factory lazily using psycopg 3. Use postgresql+psycopg with credentials supplied privately. A database operation needs a real configured server. Future writes must open an explicit transaction and enforce authorization and tenant isolation before accessing records. No tables or migrations are applied at startup.

## Source map

- [app/main.py](app/main.py) creates the app, installs CORS, mounts the router and registers the liveness alias.
- [app/api/v1/router.py](app/api/v1/router.py) defines the shared health response. Package __init__.py files mark the app, core, database and versioned API packages.
- [requirements.txt](requirements.txt) pins direct dependencies for the app and tests.
- [tests/test_health.py](tests/test_health.py) checks both health URLs, documentation, allowed and rejected browser origins, configuration validation and lazy session creation without a live database.
