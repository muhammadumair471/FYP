# Dispatch AI authentication

## Windows setup

Follow [PostgreSQL setup](POSTGRESQL.md) for the separate connection URLs. The commands below generate the signing key only if absent. Keep it in the ignored .env or deployment secret manager. Never put it in Git or a Vite variable. Replacing the key invalidates existing tokens.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
@'
from pathlib import Path
import secrets
from dotenv import dotenv_values
file=Path(".env")
if not dotenv_values(file).get("JWT_SECRET"):
    with file.open("a",encoding="utf-8") as out:
        out.write("\nJWT_SECRET="+secrets.token_urlsafe(48)+"\n")
'@ | & $python -
if ($LASTEXITCODE) { throw 'Key configuration failed' }
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $python -m alembic current
& $python -m alembic check
if ($LASTEXITCODE) { throw 'Review schema drift' }
& $python -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Grant failed' }
& $python -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Check failed' }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

Only start Uvicorn if the port is free. [Swagger](http://127.0.0.1:8000/docs) shows the live schemas. The [test runner](scripts/test_auth.py) uses the local 127.0.0.1 cluster and the postgres password from the private DispatchAI admin.env or DISPATCH_TEST_ADMIN_PASSWORD. It creates a randomly named database, migrates, grants access, seeds fictional fixtures, runs the full test suite and drops only that copy. Standard unittest discovery skips live tests unless enabled. Never supply administrator credentials to FastAPI.

## HTTP contract under /api/v1

| Endpoint | Behavior |
| --- | --- |
| POST /auth/register | Send JSON with email, full_name, password and initial_role (customer or transporter). Returns a profile with HTTP 201. A transporter gets a personal carrier in the same transaction. |
| POST /auth/login | Send email and password. Returns access_token, token_type, expires_in and csrf_token. Sets dispatch_refresh. |
| GET /users/me | Use Authorization with Bearer and the access JWT. Returns the current profile. |
| GET /users/me/roles | Returns current global_roles and memberships including company ID, carrier ID, local roles and can_bid. |
| POST /auth/refresh | Send cookie, allowed Origin and X-CSRF-Token. Rotates cookie and CSRF value. |
| POST /auth/logout | Same proof as refresh. Revokes this session and expires the cookie. Returns 204. |

Registration normalizes email, trims names and rejects unexpected fields. Use 12–128 characters with at least 12 after trimming and four distinct characters. Passwords are preserved exactly and salted with Argon2id. Fictional seed users have unusable password markers. Invalid login, suspension and expired credentials return 401. A missing permission gives 403. An inaccessible workspace gives 404. Duplicate email gives 409. Invalid fields give 422.

## Session lifecycle

[Security helpers](app/auth/security.py) sign HS256 tokens with distinct purposes, issuer, audience, subject, session ID, token ID and expiry. Access lasts up to 15 minutes within a seven-day absolute session. The database stores a refresh digest. [Database functions](migrations/sql/0003_auth.sql) lock sessions during rotation. Replaying a previously rotated token with its matching CSRF proof revokes that session. Serialize refreshes across tabs. Successful logout invalidates even unexpired access JWTs for that session. Other sessions stay active.

- Web clients should keep access JWTs in memory. Use Axios withCredentials for login, refresh and logout. The host-only Secure, HttpOnly, SameSite=Strict cookie is scoped to /api/v1/auth. Keep only the separate CSRF value in memory or sessionStorage for reloads. Send it as X-CSRF-Token and replace it after refresh. If lost, sign in again. Clear client state even if logout fails. A failed logout may leave a server session active. Avoid JWTs in localStorage because injected JavaScript could read them.
- Configure CORS_ORIGINS with trusted exact origins. Keep site and API same-site over HTTPS. Plain loopback HTTP is for API development. Browsers may reject Secure cookies there. Use HTTPS for browser testing.
- Future Expo apps should keep access tokens in memory and use OS-backed Expo SecureStore for refresh credentials. Clear on logout. Implement native transport separately and preserve the browser origin checks.

## Permissions

[Dependencies](app/auth/dependencies.py) resolve current_user from the bearer token and check live session and account status. require_role accepts any listed global grant (customer, transporter, admin). Admin has no tenant bypass. Public registration starts with one role. Use [onboarding](ONBOARDING.md) to activate another public role or manage company invitations. Admin requires trusted provisioning.

On routes with a company_id path parameter, use require_company("owner", "dispatcher") for operations, require_company("owner") for costs or require_company("driver") for drivers. Owner means Fleet Owner. Set bid=True to require both the transporter role and company bidding authority. Use the yielded [scoped session](app/database/tenant.py) for private queries. Driver endpoints must also filter by assignment. Current policies withhold fleet-wide reads from drivers. Future driver queries need narrow database permissions.

[Routes](app/auth/routes.py), [schemas](app/auth/schemas.py), [errors](app/auth/errors.py) and [limits](app/auth/limits.py) implement the HTTP boundary. [Migration 0003](migrations/versions/0003_auth.py) adds functions for the trusted API login via [runtime grants](scripts/grant_runtime.py). Never give end users database access. Downgrading to 0002 removes authentication functions and preserves sessions and accounts. Revoke sessions before rollback if needed. Reapply grants after upgrading.

[Tests](tests/test_auth.py) mount temporary protected routes only in the test app. Frontend integration, password recovery and native transport remain separate work. Registration and login share per-process limits of 10 requests per normalized email and 60 per IP per minute. Add shared limits and trusted proxy configuration before scaling.

See [FastAPI JWT guidance](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/), [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [Expo SecureStore](https://docs.expo.dev/versions/latest/sdk/securestore/).
