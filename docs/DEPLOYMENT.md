# Dispatch AI deployment runbook

## 1. First local start

Use [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/) with Linux containers and Compose v2.20 or later. This local configuration starts PostgreSQL 17, a one-shot Alembic migration job and the FastAPI modular monolith. Web and Expo run separately. No hosting account, domain or public deployment is provisioned.

The named pgdata volume starts empty and is separate from native Windows PostgreSQL on 55432. Never mount a PostgreSQL 19 data directory in this image. Run from PowerShell.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai'
docker version
if ($LASTEXITCODE) { throw 'Start the Docker engine' }
docker compose version
.\deploy\New-LocalSecrets.ps1
docker compose config --quiet
if ($LASTEXITCODE) { throw 'Invalid Compose configuration' }
docker compose build --pull
if ($LASTEXITCODE) { throw 'Build failed' }
docker compose up -d --wait --wait-timeout 240
if ($LASTEXITCODE) { docker compose ps -a; throw 'Review migration and database logs' }
docker compose ps -a
docker compose run --rm --no-deps migrate catalog
if ($LASTEXITCODE) { throw 'Catalog initialization failed' }
.\deploy\Test-Stack.ps1
```

Expect healthy db and backend services, with migrate exited successfully. PostgreSQL checks TCP readiness with pg_isready. The API starts after migrations and grants complete. Check http://127.0.0.1:18000/health for liveness and /api/v1/health/db for readiness. Test-Stack also checks schema drift, role restrictions and mount isolation. Health failures alone do not restart a process.

The explicit local catalog step adds seven Pakistani city references and seven configurable vehicle labels. It preserves existing or retired labels and existing coordinates. No capacity defaults, user accounts, offers or loads are inserted. For a managed catalog skip that step and use your approved import instead. Use `docker compose run --rm --no-deps migrate cities` for just the cities. Pricing and routing are disabled by default. See [routing](../backend/ROUTING.md) before enabling an approved provider.

### Configuration and secrets

The PowerShell generator creates four independent local secrets in Git-ignored deploy/secrets, preserves existing files and refuses partial sets. Keep the files private, backed up and readable by Docker. File mounts depend on host permissions. Never print connection URLs or share environment dumps.

The database reads POSTGRES_PASSWORD_FILE and initializes restricted dispatch_owner and dispatch_app roles on first creation. The migration container reads only owner_password and builds MIGRATION_DATABASE_URL. The API reads only runtime_password and jwt_secret and builds DATABASE_URL and JWT_SECRET during startup. No admin credentials or host .env files are required inside the API.

| Variable | Meaning |
| --- | --- |
| DISPATCH_BIND_IP | Host address, default 127.0.0.1 |
| DISPATCH_API_PORT | Host port, default 18000 to avoid the native API |
| DISPATCH_CORS_ORIGINS | JSON array of exact web origins, default localhost and 127.0.0.1 on Vite port 5173 |
| DISPATCH_OSRM_BASE_URL | Optional trusted routing service, empty disables requests |
| DB_HOST, DB_PORT, DB_NAME | Internal values db, 5432 and dispatch_ai. Keep aligned with provisioning. |

Set overrides in the same PowerShell session before starting Compose. PostgreSQL has no published host port. Within the API container localhost points to the API container itself.

## 2. Client URLs

| Client | Local Docker | Staging | Production |
| --- | --- | --- | --- |
| Browser | Vite proxies /api/v1 to 127.0.0.1:18000 | /api/v1 through staging HTTPS ingress | /api/v1 through production HTTPS ingress |
| Android emulator | http://10.0.2.2:18000/api/v1 | Absolute staging HTTPS URL ending /api/v1 | Absolute production HTTPS URL ending /api/v1 |
| Physical phone | PC private IPv4 on port 18000 after LAN binding | Reachable staging HTTPS endpoint | Public HTTPS API endpoint |

In a second terminal use the existing Vite development proxy. Stop any previous Vite session first.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd ci
if ($LASTEXITCODE) { throw 'Dependency install failed' }
$env:VITE_API_BASE_URL = '/api/v1'
$env:DISPATCH_API_TARGET = 'http://127.0.0.1:18000'
npm.cmd run dev -- --host localhost --port 5173 --strictPort
```

For staging and production set VITE_API_BASE_URL to /api/v1 and run `npm.cmd run build`. Serve dist over HTTPS, proxy the API path unchanged and use index.html fallback only for frontend paths. The development proxy is absent from dist. Prefer same-origin hosting for secure refresh cookies. For separate hosts use same-site HTTPS, an absolute API URL and an exact browser origin allowlist. Test CSRF, login, refresh and logout. Keep staging and production databases, URLs and secrets separate. [Expo instructions](../mobile-app/BUILD.md) cover mobile builds.

## 3. Migration and recovery

The owner creates the Alembic version table, dispatch schemas and btree_gist. Check extension permissions on managed PostgreSQL. The job runs upgrade head and reapplies runtime grants. Create revisions in backend against a disposable development database using `.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe schema change"`. Review both directions and commit the revision. Never autogenerate against production.

Before upgrading, back up and rehearse restore. Keep the database running. Use one migration runner and stop writers for incompatible changes.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai'
docker compose build backend migrate
if ($LASTEXITCODE) { throw 'Build failed' }
docker compose stop backend
docker compose run --rm --no-deps migrate migrate
if ($LASTEXITCODE) { throw 'Migration failed. Keep writers stopped.' }
docker compose run --rm --no-deps migrate current
docker compose run --rm --no-deps migrate check
if ($LASTEXITCODE) { throw 'Review schema drift' }
docker compose up -d --no-deps --wait backend
.\deploy\Test-Stack.ps1
```

Inspect `docker compose logs --tail 80 migrate` locally. Redact output before sharing. Failed authentication on an existing volume can mean the files no longer match stored passwords. Restore the correct files or rotate the roles through a DBA. Initialization scripts run only on empty volumes. Inspect partially initialized databases before repair. Never stamp over a failed revision. Revert the application only if compatible with the schema, otherwise use a reviewed forward fix or restore into a separate database before cutover.

Use `docker compose down` to stop while retaining pgdata. Avoid volume removal. Rehearse logical restore or pg_upgrade before a major database upgrade.

## 4. Production checklist

- [ ] Terminate HTTPS at a trusted ingress, redirect HTTP, renew certificates and verify Secure, HttpOnly and SameSite cookies. Set exact DISPATCH_CORS_ORIGINS without paths, wildcards or development origins. Keep DB private and require verified database TLS across hosts. The local API ignores proxy headers. Configure trusted proxy addresses explicitly before using them.
- [ ] Use managed secret mounts and separate administrator, owner and runtime identities. Rotate credentials with coordinated database and service updates. Plan session invalidation for JWT rotation. Exclude secrets from Git, images and client build variables.
- [ ] Schedule encrypted off-host backups, define retention and recovery objectives and configure point-in-time recovery where needed. Include roles and grants in recovery planning. Test isolated restores. Volume persistence alone provides no recovery history.
- [ ] Collect structured logs with request IDs. Redact authorization, cookies, SQL parameters, URL queries and personal data. Restrict audit access and configure retention. Raw API access logs are disabled locally.
- [ ] Alert on failed health checks, failed migrations, latency, 5xx, disk usage, database connections and backup age. Set resource limits, ingress timeouts, upload limits and shared rate limiting before public traffic.
- [ ] Pin reviewed image digests, scan dependencies and test migrations on clean and upgraded staging databases. Verify tenant isolation, protected documents, direct-payment status and rollback.
- [ ] PostgreSQL stores uploaded image bytes. Include them in capacity planning and backup tests. Never rely on the container filesystem for persistent files. For object storage use private buckets, tenant checks, encryption, retention and recovery tests.
- [ ] Verify both clients with fictional staging accounts. Keep optional pricing disabled until compatible dependencies and a trusted model with a verified digest are available.
