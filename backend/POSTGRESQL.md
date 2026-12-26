# PostgreSQL and Alembic on Windows

The web API uses SQLAlchemy 2.x with psycopg 3. Alembic owns schema changes. Revision 0001 creates the dispatch schema and its shared vehicle_categories table. The category has a UUID, label, active or retired status and timestamps. Revision 0002 adds the remaining 31 tables and requires the btree_gist extension. The database owner can install it during migration on this local server. Registered capacity belongs to each vehicle. See [models and fictional fixtures](MODELS.md) for access controls and tests. Revision 0003 installs [authentication functions](AUTH.md). Revision 0004 adds [company onboarding](ONBOARDING.md). Revision 0005 adds [private fleet operations](FLEET.md). Revision 0006 adds [customer loads and private stops](LOADS.md). Revision 0007 adds [offer fields and controlled quotation operations](OFFERS.md). Revision 0008 adds [atomic acceptance and booking operations](BOOKINGS.md). Revision 0009 adds [private dispatch](TRIPS.md). Revision 0010 adds [cost revision history and receipt uniqueness](EXPENSES.md). Revision 0011 adds a load-owner-only company verification lookup for quote comparison. Migrations do not insert sample records.

The [32-table design](../docs/database/README.md) is a separate reference. **Do not run docs/database/schema.sql and Alembic on the same database.** The first migration intentionally rejects an existing dispatch schema. Inspect an existing database and plan reconciliation instead of stamping it or deleting data.

## 1 Existing development machine

The local PostgreSQL 19.0 binaries were copied from the previously downloaded PostgreSQL test bundle to %LOCALAPPDATA%\DispatchAI\pgsql. This user-local installation listens only on 127.0.0.1:55432. It has no Windows service and requires a manual start after reboot. It does not include psql. No Docker installation is needed. The database is dispatch_ai. The local administrator credential lives in the private admin.env in that directory. Keep it private, outside Git and separate from API configuration. This local build is intended only for development.

Start or inspect this existing cluster from the Windows account that created it. Do not run initdb again.

~~~powershell
$pgHome = Join-Path $env:LOCALAPPDATA 'DispatchAI'
$pgCtl = Join-Path $pgHome 'pgsql\bin\pg_ctl.exe'
$data = Join-Path $pgHome 'data'
& $pgCtl -D $data status
if ($LASTEXITCODE -eq 3) {
    & $pgCtl -D $data -l "$pgHome\postgres.log" -w start
}
if ($LASTEXITCODE) { throw 'Check PostgreSQL status and the server log' }
Test-NetConnection 127.0.0.1 -Port 55432
~~~

To stop this cluster after shutting down Uvicorn and other clients, use the same terminal.

~~~powershell
& $pgCtl -D $data -m fast -w stop
~~~

On the configured machine **skip sections 2 and 3**. The runtime and migration connections already use separate local files. Go to section 4.

## 2 Fresh Windows installation on another machine

Use the [official PostgreSQL Windows installer page](https://www.postgresql.org/download/windows/). Choose the EDB installer and install the server and command-line tools. Use a supported release with PostgreSQL 15 or newer. Choose a unique administrator password in the installer. Record the port and service name. The example below assumes default port 5432. Use the actual service if several installations exist.

~~~powershell
Get-Service -Name 'postgresql*'
$service = Read-Host 'Enter the PostgreSQL service Name shown above'
if ((Get-Service -Name $service).Status -ne 'Running') {
    Start-Service -Name $service
}
Get-Service -Name $service
$major = Read-Host 'Installed PostgreSQL major version'
$pgBin = "C:\Program Files\PostgreSQL\$major\bin"
$env:Path = "$pgBin;$env:Path"
$port = 5432
pg_isready -h 127.0.0.1 -p $port
psql --version
~~~

Starting a Windows service may require an elevated terminal. Keep this shell open for section 3. Docker is optional and unnecessary for this workflow.

## 3 Create a fresh database and private configuration

Only for a new installation. Run the following from PowerShell against an empty server where these names are unused. PostgreSQL prompts for passwords. Use distinct generated passwords and store them privately. The owner creates the schema. The API login may connect and read explicitly granted data, without role creation, schema ownership or administrator privileges.

~~~powershell
$ErrorActionPreference = 'Stop'
$server = @('-h','127.0.0.1','-p',"$port",'-U','postgres')
createuser @server --login --no-superuser --no-createdb --no-createrole --pwprompt dispatch_owner
if ($LASTEXITCODE) { throw 'Owner creation failed' }
createuser @server --login --no-superuser --no-createdb --no-createrole --pwprompt dispatch_app
if ($LASTEXITCODE) { throw 'Runtime role creation failed' }
createdb @server --owner=dispatch_owner dispatch_ai
if ($LASTEXITCODE) { throw 'Database creation failed' }
psql @server -X -v ON_ERROR_STOP=1 -d postgres -c 'REVOKE ALL ON DATABASE dispatch_ai FROM PUBLIC; GRANT CONNECT ON DATABASE dispatch_ai TO dispatch_app;'
if ($LASTEXITCODE) { throw 'Database permissions failed' }
~~~

Create local settings from [the template](.env.example). Existing files are preserved. Edit each privately in VS Code. Do not use the administrator account in either URL.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
if (!(Test-Path .env)) { Copy-Item .env.example .env }
if (!(Test-Path .env.migrations)) { New-Item -ItemType File .env.migrations | Out-Null }
code .env .env.migrations
~~~

- In backend/.env set DATABASE_URL using the dispatch_app login.
- In backend/.env.migrations set MIGRATION_DATABASE_URL using dispatch_owner. Only administrative commands and explicit integration tests should load this file.
- Use the format postgresql+psycopg://<role>:<encoded_password>@127.0.0.1:<port>/dispatch_ai with the placeholders replaced. Percent-encode reserved characters in the password exactly once. Keep the actual URL out of shell history, logs, issue reports and Git.
- OS environment variables override these files. Keep the migration credential out of the API process environment. Restart Uvicorn after changing settings. The backend does not create tables automatically.

## 4 Install, migrate and verify

Use the existing Python environment or bootstrap one as in [the backend guide](README.md). Run from backend so Alembic finds alembic.ini.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
if (!(Test-Path '.\.venv\Scripts\python.exe')) {
    & "$HOME\anaconda3\python.exe" -m venv .venv
    if ($LASTEXITCODE) { throw 'Virtual environment creation failed' }
}
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
& $python -m pip check
if ($LASTEXITCODE) { throw 'Dependency check failed' }
& $python -m alembic history
& $python -m alembic current
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $python -m alembic current
& $python -m alembic check
if ($LASTEXITCODE) { throw 'Schema differs from model metadata' }
~~~

Expected for the current release: 0011 (head) and no new upgrade operations. The version table lives in public. Application tables live in dispatch. Apply migrations once per release, never per web worker.

Grant the runtime role access after creating the catalog for the first time or recreating it after an empty rollback. This uses the migration credentials and works without psql. Already applied on this machine.

~~~powershell
& $python -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Runtime grants failed' }
~~~

Do not give the application broad access to future tenant tables. Add composite ownership keys, row-level policies, role-specific grants and company-isolation tests with each private module.

## 5 Start and test

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m unittest discover -s tests -v
if ($LASTEXITCODE) { throw 'Backend tests failed' }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
~~~

In a second PowerShell window run the checks below. If port 8000 already serves this version, skip starting another server.

~~~powershell
$base = 'http://127.0.0.1:8000'
foreach ($path in '/health','/api/v1/health','/api/v1/health/db') {
    $result = Invoke-RestMethod -Uri "$base$path"
    if ($result.status -ne 'ok') { throw "Unexpected status on $path" }
    Write-Output "$path OK"
}
~~~

The first two paths measure liveness without PostgreSQL. [Database health](http://127.0.0.1:8000/api/v1/health/db) executes SELECT 1 with the runtime account on every request. Expect HTTP 200 and {"status":"ok"} or HTTP 503 and {"status":"unavailable"}. It does not disclose the DSN, exception or server version. A connection check alone does not guarantee that migrations were applied or that access to a specific table works. Check the runtime catalog query separately.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
@'
from sqlalchemy import select
from app.database.session import get_session_factory
from app.models import VehicleCategory

factory = get_session_factory()
with factory() as session:
    print("Category rows", len(session.scalars(select(VehicleCategory.id)).all()))
'@ | & .\.venv\Scripts\python.exe -
if ($LASTEXITCODE) { throw 'Catalog lookup failed' }
~~~

A zero count means the catalog is empty. The process exit code indicates query success.

## 6 Author future revisions

Do not generate a second initial revision. After changing a model, import it in app/models/__init__.py and run the commands below on a development database already at the previous head. Change the message to describe that model change.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m alembic current
& $python -m alembic heads
& $python -m alembic revision --autogenerate -m "add registered vehicles"
if ($LASTEXITCODE) { throw 'Revision generation failed' }
Get-ChildItem .\migrations\versions\*.py | Sort-Object LastWriteTime -Descending | Select-Object -First 1 | Get-Content
~~~

Review both functions before applying. [Alembic autogenerate](https://alembic.sqlalchemy.org/en/latest/autogenerate.html) produces candidates. Inspect renames, casts, non-null backfills, schema creation, check constraints, grants, triggers, RLS and data loss manually. The environment limits comparisons to dispatch. Never apply unexplained drops or commit an empty revision.

~~~powershell
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Upgrade failed' }
& $python -m alembic check
& $python -m alembic current
~~~

## 7 Rollback policy

Back up and verify a restore before any destructive change. Test rollback on a disposable copy with the same privileges. Stop writers first. Preview the specific revision range without connecting to a database.

~~~powershell
& $python -m alembic downgrade 0001:base --sql
~~~

Only on an empty disposable database at 0001, run this rehearsal. First confirm the migration URL targets that copy. Do not use it as a troubleshooting shortcut on the development database.

~~~powershell
& $python -m alembic downgrade -1
if ($LASTEXITCODE) { throw 'Downgrade refused or failed. Inspect before continuing.' }
& $python -m alembic current
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Re-upgrade failed' }
& $python -m alembic check
~~~

Revision 0001 locks the category table and refuses to drop it when populated. It drops the schema without CASCADE so unrelated objects also prevent removal. An error rolls back the transaction. Do not disable the guard, clear data or stamp a revision to hide a problem. Prefer a corrective forward migration for real data. Reapply the narrow grants if the table was recreated.

## 8 Troubleshooting

| Symptom | Check and fix |
|---|---|
| Connection refused | Run Test-NetConnection 127.0.0.1 -Port 55432 on this machine. Start the cluster from section 1 and inspect postgres.log. For an installer-based service use its actual port, commonly 5432. Verify host and port for both URLs. |
| Password authentication failed | Check which role failed, the stored password and URL encoding. Check for stale OS environment overrides without printing them. If a reset is needed, use a database administrator and the interactive psql command \password dispatch_app or \password dispatch_owner. Update only the matching private setting and restart the relevant process. Do not enable trust authentication. |
| Database does not exist | Check the database name after the last slash and the cluster port. As administrator connect to postgres and list databases with \l in psql. Create dispatch_ai with the correct owner only if genuinely missing, then migrate and grant access. |
| Permission denied | Confirm Alembic uses dispatch_owner and API uses dispatch_app. Verify the runtime grants in section 4. Do not run FastAPI as a superuser. |
| Existing dispatch schema or Alembic drift | Stop and compare the migration history, database and model imports. Keep the design SQL in a separate test database. Never force adoption of unknown tables. |
| HTTP 503 but liveness is OK | Confirm DATABASE_URL is defined in backend/.env for the runtime. Check PostgreSQL status and restart the API after configuration changes. The API intentionally omits diagnostic details. |
