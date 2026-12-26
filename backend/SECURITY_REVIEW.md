# Dispatch AI security review

Scope covers the backend at 678f39e and the changes in this revision. Client review covers web and mobile session handling. Checks used the ASGI application and a disposable PostgreSQL database with fictional accounts. No production traffic, deployment configuration, dependency advisory audit or historical Git secret scan was assessed. This is an engineering review with no certification or compliance assessment.

## Findings in priority order

| Priority | Evidence and impact | Disposition |
| --- | --- | --- |
| 1 · Medium | In app/fleet/storage.py only image and document uploads had a pre-parse byte limit. A large JSON write could consume memory before field validation. | Fixed. RequestLimit counts incoming bytes including chunked bodies on POST, PUT, PATCH and DELETE. Ordinary writes above 1 MiB receive 413 REQUEST_TOO_LARGE. Photo endpoints retain 5,000,000 bytes plus 16 KiB multipart overhead and a separate file limit. This new ceiling may affect large batch clients. |
| 2 · Medium before public deployment | app/auth/limits.py holds counters in worker memory. Login and registration share 60 requests per client host and 10 per normalized email digest per 60 seconds. Workers and restarts have independent counters. The Argon2 semaphore limits parallel hashing per worker. | Open. Use shared quotas for authentication and costlier endpoints, including uploads and optimization. Set trusted proxy addresses explicitly, enforce request timeouts and concurrency limits at ingress and test 429 responses across workers. The byte cap alone cannot bound aggregate memory. |
| 3 · Low | app/auth/errors.py maintained a route prefix list. Some routers already set their own no-store policy. New handlers could miss it. No cached private data was observed. | Fixed for normal v1 responses and handled errors. Set Cache-Control no-store and X-Content-Type-Options nosniff. CORS preflights and infrastructure-generated responses are separate. |
| 4 · Deployment review | Application error responses omit inputs and SQLAlchemy hides bound values. Access logs and upstream exception capture can still contain IDs, URL parameters and personal data. | Open. Redact query strings, authorization, cookies and bodies at each sink. Restrict audit access and define retention. Use a managed secret source, separate runtime and migration identities and rehearse key rotation. |

## Authorization evidence

tests/test_security_access.py creates two separate owners with active companies. Owner A can read each target and owner B can read B's own vehicle. For each A target, B requests the original path and a path under B's own company with A's record identifiers. Each read must return 404 NOT_FOUND. The second URL checks that valid company membership alone cannot authorize a foreign record.

| Resource | Reads denied | Writes denied |
| --- | ---: | ---: |
| Vehicle and driver details | 4 | — |
| Trip and profit summary | 4 | — |
| Expense detail and new trip expense | 2 | 2 |
| Vehicle and driver document lists and file bytes | 8 | — |

These are specific HTTP cases. Keep testing new endpoints, multi-company memberships, revocation and driver assignment changes. Run with restricted database grants. app/database/tenant.py sets transaction-local identities and checks active membership. Trip and expense services also bind company IDs and check roles. Do not give the runtime identity ownership or RLS bypass privileges.

## Control review

- **Authentication.** app/auth/security.py uses Argon2id with a dummy verification for unknown users. JWT decoding pins HS256 and checks issuer, audience, token purpose, expiry and required claims. Access lasts at most 900 seconds and refresh sessions last seven days. The principal is reloaded from PostgreSQL. Refresh and logout check origin and CSRF proof. Rotation stores digests and handles replay. Provision an independently generated high-entropy JWT secret. The 32-byte length check alone cannot measure randomness.
- **Browser and mobile.** frontend-web/src/services/api.js holds access tokens in memory and CSRF proof in session storage. Refresh cookies use Secure, HttpOnly and SameSite Strict. mobile-app/App.js uses Expo SecureStore. Release mobile URLs require HTTPS. Use only fictional data over development HTTP. app/core/config.py validates explicit HTTP(S) origins. Keep development origins out of the production allowlist and require HTTPS there.
- **Roles and validation.** Login and registration reject extra fields. Registration permits customer or transporter. Company roles depend on membership. Review actions require admin access. tests/test_auth.py and tests/test_admin.py cover role rejection, suspension, expiry, logout, replay and non-admin denial. Never rely on hidden navigation for permissions.
- **Database queries.** Reviewed authentication, trip lookup, expenses and pagination. Values use bound parameters. Dynamic trip projections, filter keys and sort orders come from internal mappings or fixed lists. No direct input interpolation was identified in those paths. Review new dynamic SQL and privileged functions on every migration.
- **Files.** app/fleet/storage.py checks PNG/JPEG decoding and MIME agreement, pixel count, frame count and output size. Re-encoding strips metadata. Database downloads require authorization. Keep image libraries patched and cap concurrent decoding. tests/test_fleet.py covers malformed files, oversize data and private metadata.
- **Secrets.** Settings use SecretStr for the database URL and JWT key. Git ignores local environment and key files. Only example environment files were found in the tracked environment-file check. Keep credentials out of client build variables. Validate redaction with fictional sentinel data before deployment.

## Verification results

The full disposable database run passed all 115 tests in 163.652 seconds, including 18 denied reads and two denied writes. Alembic found no schema drift. Ruff passed on the five changed Python files. Pricing training emitted a joblib warning about deprecated NumPy shape assignment. Recheck joblib compatibility before upgrading NumPy.

## Repeat on Windows

Use the configured local development cluster and existing test credentials. scripts.test_auth requires loopback PostgreSQL, creates a random scratch database, applies migrations and runtime grants, seeds fictional records and drops the scratch database on completion. Never point it at production.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_security.py -v
.\.venv\Scripts\python.exe -m scripts.test_auth
```

The first command checks body limits, safe validation errors, response headers, throttling and CORS. The second includes the two-company test. Standalone discovery without the scratch runner skips database-backed cases.

See the OWASP guidance for [REST API controls](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) and [object authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
