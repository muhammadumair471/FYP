# Profiles and company onboarding

## Run on Windows

Use the existing [database](POSTGRESQL.md) and [authentication setup](AUTH.md) first. From PowerShell run the following. Stop the previous development server before launching a second instance.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $python -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Runtime grant failed' }
& $python -m alembic current
& $python -m alembic check
if ($LASTEXITCODE) { throw 'Review schema drift' }
& $python -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Integration tests failed' }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Revision 0004 extends two tables. Reapplying grants enables only the defined administrative functions for the trusted API connection. The test runner creates and removes its own local database. The downgrade refuses to discard populated contact, area, verification or retry data. Use forward migrations once in use.

## Rules and routes

All paths use /api/v1 and the access JWT. Each write requires a UUID Idempotency-Key. Reuse that same UUID and body only for a retry. Requests are scoped to actor, operation and target. A different body with the same key returns 409. The server keeps successful response snapshots for replay for 24 hours. Expired records are replaced on reuse. Schedule periodic cleanup before deployment. Every successful new write creates an audit entry in the same transaction.

| Method and path | Access and effect |
| --- | --- |
| GET /users/me | Current account, personal carrier and global grants |
| PATCH /users/me | Change full_name or phone. Null clears phone. |
| GET /users/me/roles | Active global and company grants |
| POST /users/me/roles | Add customer or transporter. Activating transporter creates a personal carrier if missing. |
| GET /users/me/invitations | Only pending invitations addressed to this account |
| GET /companies | Active memberships only |
| POST /companies | Any authenticated active user creates a company, its distinct carrier and its first owner together. No automatic global role. |
| GET /companies/{id} | Active members only |
| PATCH /companies/{id} | Owners only. Profile changes reset verification to pending. |
| GET /companies/{id}/members | Owners only. Optional role and status filters. |
| POST /companies/{id}/members | Owners invite an existing account by email. A revoked member can be invited again. |
| POST /companies/{id}/members/{member}/accept | Only the invited account, no body |
| PATCH /companies/{id}/members/{member} | Owners replace all four boolean flags. |
| DELETE /companies/{id}/members/{member} | Owners revoke access without deleting history. Returns 204. |

Use limit from 1 to 100 (default 25) and the returned next_cursor for company, roster and invitation pages. Cursors expire after 15 minutes and bind to the caller, resource and filters. The roster supports owner, driver or dispatcher and active, invited or revoked status. Company lists accept status=active.

Operating areas are up to 50 distinct trimmed names, each up to 100 characters. Contacts and address are optional and nullable. Profile editing excludes login email, passwords and grants. Verification is read-only here (pending, verified or rejected). No admin verification workflow or outbound email delivery is included. Invitations are in-app. Granting driver membership does not register a licensed driver record.

Existing owners can explicitly appoint another owner. An invitee cannot choose permissions. No endpoint assigns admin. A member can hold multiple roles. Global transporter and company can_bid are both required to bid for a company. Personal carrier access survives membership changes. Nonmembers get 404, members missing a permission get 403, and removing the last active owner or a driver with a live assignment returns 409. Future assignment writers must take the same company lock and recheck driver eligibility.

## Example API calls

The following example creates two fictional accounts and one company on your local development server. It changes that database. Run once in a separate PowerShell terminal with the server running. Generated credentials remain in memory. Use the automated test runner above instead for a disposable demonstration.

~~~powershell
$base = 'http://127.0.0.1:8000/api/v1'
$tag = [guid]::NewGuid().ToString('N')
function New-DispatchDemoAccount([string]$Name) {
    $login = @{ email="$Name-$tag@example.com"; password=[guid]::NewGuid().ToString('N') }
    $signup = $login + @{ full_name="Fictional $Name"; initial_role='transporter' }
    Invoke-RestMethod -Method Post -Uri "$base/auth/register" -ContentType 'application/json' -Body ($signup | ConvertTo-Json) | Out-Null
    $session = Invoke-RestMethod -Method Post -Uri "$base/auth/login" -ContentType 'application/json' -Body ($login | ConvertTo-Json)
    return @{ Authorization="Bearer $($session.access_token)" }
}
function Invoke-DispatchDemoWrite($Auth, $Method, $Path, $Data) {
    $headers = $Auth + @{ 'Idempotency-Key'=[guid]::NewGuid().ToString() }
    $options = @{ Method=$Method; Uri="$base$Path"; Headers=$headers }
    if ($null -ne $Data) {
        $options.ContentType = 'application/json'
        $options.Body = $Data | ConvertTo-Json
    }
    Invoke-RestMethod @options
}
$owner = New-DispatchDemoAccount 'owner'
$staff = New-DispatchDemoAccount 'staff'
Invoke-DispatchDemoWrite $owner Patch '/users/me' @{full_name='Fictional Fleet Owner'}
$company = Invoke-DispatchDemoWrite $owner Post '/companies' @{
    name='Fictional Logistics'; contact_email="owner-$tag@example.com"
    contact_phone='+920000000000'; address='Fictional depot'
    operating_areas=@('Lahore','Faisalabad')
}
$path = "/companies/$($company.id)"
Invoke-DispatchDemoWrite $owner Patch $path @{operating_areas=@('Lahore','Multan')}
$invite = Invoke-DispatchDemoWrite $owner Post "$path/members" @{
    email="staff-$tag@example.com"; is_dispatcher=$true; can_bid=$true
}
Invoke-RestMethod -Headers $staff -Uri "$base/users/me/invitations"
$member = "$path/members/$($invite.id)"
Invoke-DispatchDemoWrite $staff Post "$member/accept" $null
Invoke-RestMethod -Headers $staff -Uri "$base/users/me/roles"
Invoke-DispatchDemoWrite $owner Patch $member @{
    is_owner=$false; is_dispatcher=$false; is_driver=$true; can_bid=$false
}
Invoke-RestMethod -Headers $owner -Uri "$base$path/members"
Invoke-DispatchDemoWrite $owner Delete $member $null
~~~

## Files

[Router](app/onboarding/router.py), [schemas](app/onboarding/schemas.py) and [service](app/onboarding/service.py) define the HTTP contract, validation, pagination and transactions. [Migration](migrations/versions/0004_onboarding.py) installs the [PostgreSQL functions](migrations/sql/0004_onboarding.sql) and changes mirrored by [Company](app/models/companies.py) and [IdempotencyKey](app/models/idempotency_keys.py). [Tests](tests/test_onboarding.py) exercise the flows with the restricted login. Use [live Swagger](http://127.0.0.1:8000/docs) for the extended company fields.
