# Read-only checks for the running local stack.
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    docker compose config --quiet
    if ($LASTEXITCODE) { throw 'Invalid Compose configuration' }
    docker compose run --rm --no-deps migrate check
    if ($LASTEXITCODE) { throw 'Review schema drift or owner connection' }
    $port = if ($env:DISPATCH_API_PORT) { $env:DISPATCH_API_PORT } else { '18000' }
    $ip = if ($env:DISPATCH_BIND_IP) { $env:DISPATCH_BIND_IP } else { '127.0.0.1' }
    foreach ($path in '/health','/api/v1/health','/api/v1/health/db') {
        $result = Invoke-RestMethod "http://${ip}:$port$path" -TimeoutSec 10
        if ($result.status -ne 'ok') { throw "Unhealthy endpoint $path" }
    }
    $check = @"
from pathlib import Path
from scripts.container import dsn, secret
from sqlalchemy import create_engine, text
assert not Path('/run/secrets/owner_password').exists()
assert not Path('/run/secrets/postgres_password').exists()
assert not Path('.env').exists()
engine = create_engine(dsn('dispatch_app', secret('runtime_password')))
with engine.connect() as db:
    assert db.scalar(text('''
        SELECT NOT rolsuper AND NOT rolbypassrls AND NOT rolcreaterole
            AND NOT pg_has_role(current_user, 'dispatch_owner', 'MEMBER')
            AND NOT has_schema_privilege('dispatch','CREATE')
            AND has_schema_privilege('dispatch_auth','USAGE')
            AND has_table_privilege('dispatch.locations','SELECT')
        FROM pg_roles WHERE rolname=current_user
    '''))
"@
    $check | docker compose exec -T backend python -
    if ($LASTEXITCODE) { throw 'Runtime role or mount check failed' }
    Write-Output 'Health, schema and runtime isolation checks passed.'
} finally {
    Pop-Location
}
