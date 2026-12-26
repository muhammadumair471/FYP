# Dispatch AI REST API v1

**Proposed contract 1.0.0** · [All 111 operations with worked examples](ENDPOINTS.md) · [OpenAPI 3.1 JSON](openapi.json) · [Validation script](validate.cjs)

This specification defines the HTTP boundary for the web client and the future mobile client. It does not start a server, change the browser demo or provision a database. The only base path is `/api/v1`. Paths in OpenAPI are relative to that server URL. Import the JSON file into a local OpenAPI viewer or Postman without sending any requests.

The [SRS](../../SRS.md), [architecture](../../MODULAR_MONOLITH.md) and [database design](../../database/README.md) define the business context. The JSON specification controls field names, types, allowed values, required fields, formats, successful response shapes and security schemes. The operation descriptions and rules below also apply where JSON Schema cannot express a transaction, relationship or permission.

## Navigation

| Area | Operations and examples |
|---|---|
| Login, refresh, logout, profile and public roles | [Identity and roles](ENDPOINTS.md#identity-and-roles) |
| Tenants, invitations and staff | [Companies and memberships](ENDPOINTS.md#companies-and-memberships) |
| Cities, categories, private and personal vehicles, drivers, files and unavailability | [Catalog and fleet](ENDPOINTS.md#catalog-and-fleet-resources) |
| Freight listing, drafts and photos | [Shipments](ENDPOINTS.md#shipments-and-protected-images) |
| Quotes, revisions and booking creation | [Offers](ENDPOINTS.md#quotations-and-acceptance) |
| Progress, payment arrangements and cancellation | [Bookings](ENDPOINTS.md#bookings-and-direct-arrangements) |
| Private jobs, planning windows and driver events | [Dispatch](ENDPOINTS.md#private-jobs-dispatch-and-assignments) |
| Expense approval, closure, dashboard and company totals | [Finance](ENDPOINTS.md#expenses-and-fleet-dashboard) |
| Matching, optimization, profit and price availability | [Estimates](ENDPOINTS.md#planning-and-estimates) |
| Recipient inbox and read receipts | [Notifications](ENDPOINTS.md#notifications) |
| Submitted profiles, verification decisions and moderation | [Administration](ENDPOINTS.md#verification-and-moderation) |

## 1 Wire conventions

- Use HTTPS for deployment. Send JSON as UTF-8 with application/json. A body marked absent must be omitted. Do not send an empty JSON object in its place. Only the explicitly listed image routes use multipart requests or binary success responses. Errors always use JSON.
- All identifiers are UUID strings. Each example stands alone. UUIDs starting with 00000000, .invalid addresses, credential placeholders, names, dates, quantities, PKR figures and scores are synthetic. They are neither sample secrets nor evidence of market rates. Example filters show parameter types independently. Do not combine mutually exclusive filters.
- Reject unknown input properties, unknown query parameters, duplicate scalar parameters, blank required strings after trimming and invalid identifiers. Server checks must run even when clients perform equivalent validation. Never accept client-supplied role, ownership, audit or computed fields outside the explicit schema. Do not coerce strings into booleans or numbers in JSON bodies.
- Use YYYY-MM-DD for local pickup and reporting calendar dates in Asia/Karachi. Use RFC 3339 timestamps with offset for instants. Normalize instants to UTC. Ranges include start and exclude end. Validate start before end. Date filters compare local dates. Timestamp filters compare instants.
- Monetary values are decimal strings in PKR with two fraction digits. Costs and revenue can be zero when known. Quotes, posted budgets and individual expense lines must be positive. Profit may be negative. Weights are positive decimal strings in kilograms with at most three fractional digits. Use decimal arithmetic. Vehicle category alone never authorizes a match.
- PATCH changes only supplied fields. Omission leaves existing values unchanged. JSON null is accepted only where the schema explicitly allows it. DELETE retires or revokes resources with history. A successful 204 has no body. Return Cache-Control: no-store on private resources, credentials and media.
- Version 1 allows compatible additions such as new routes and optional response fields. Clients should ignore unfamiliar response properties. Remove or redefine existing required fields, units, meanings or previously valid responses only in a new major path. Coordinate new enum values with clients before release.

## 2 Identity, company and media boundaries

1. Register and log in. One account can hold Customer and Transporter simultaneously. Only those public roles can be activated by the account itself. Company membership grants owner, dispatcher and driver capabilities independently, with a separate can_bid mandate. Admin status never grants fleet access.
2. Send Authorization with the Bearer scheme and the short-lived access token. Keep it in memory. Check signature, accepted algorithm, issuer, audience, expiry and revocable session. Load signing material from server environment variables. Verify normalized account status and current permissions on every request.
3. Browser login and refresh rotate a Secure, HttpOnly, SameSite=Strict cookie named dispatch_refresh scoped to /api/v1/auth. Refresh and logout require that cookie, a validated origin and X-CSRF-Token matching the session. Keep the CSRF value across reloads in session storage and clear on logout. If it is lost, log in again. On expiry attempt at most one refresh, then sign in. Never log tokens, passwords or private documents.
4. Choose a current membership using GET /api/v1/users/me/roles. Validate each companyId against that account, role and resource. Set transaction-local actor and company scope, use composite keys and PostgreSQL row-level policies, then apply filters. No tenant scope means no private data. Drivers see only their assigned work and own costs. Reject forged relationships, including valid resource IDs from another company. Recheck before serving media, reports or deferred results.
5. A required X-Carrier-Id identifies the acting carrier. For a conditional header, absence means the customer side. A supplied value requires the active personal carrier or an active company membership with a transporter role and current bidding mandate. Never infer authority from an ID. The owner of an accepted company booking can dispatch through the private trip API without seeing rival bids. Grant booking-party access to carrier representatives only with the appropriate mandate.
6. For binary requests send multipart/form-data with one file part called file and the actual JPEG or PNG bytes. The file is never base64 JSON. Require no more than 5,000,000 bytes per file and at most five shipment slots including reservations. Verify decoded image type and bounded dimensions, strip location metadata, assign private opaque keys and clean up failed staging. A 201 response describes a ready object. A 200 download returns raw image bytes. Never expose a permanent object URL.

## 3 Collections, consistency and recovery

For each list operation the reference identifies accepted filters and pagination. Use limit from 1 to 100, default 25. Omit cursor initially. Return items and next_cursor, using null for the last page. Empty collections return 200 with an empty array. Use descending creation time and descending ID unless the operation defines another order. For company invitations and memberships use membership creation time. ID breaks ties.

Filters are exact and combined with AND unless an operation specifies a minimum or interval overlap. Normalize city and province names for case-insensitive matching. Only one resource ID is permitted on the block list. An optional from or to alone sets a single bound. Aggregate financial filters default to all authorized history. Cursor values are opaque, integrity-protected and bound to the authenticated scope, filter set and order. Reauthorize each page. Reject changed, invalid or expired cursors with 400 INVALID_CURSOR. Never expose global counts. Singletons, bounded action results and aggregate reports do not paginate.

Every command marked Idempotency-Key requires a fresh UUID per logical action, including retries of file uploads. Persist actor, optional tenant, carrier context, method, normalized route and key with a fingerprint of the request, including the file digest where applicable. Replaying the same key with identical input after reauthorization returns the original outcome. Reusing a key with different input returns 409 IDEMPOTENCY_CONFLICT. Resolve in-flight duplicates before returning a second result. Do not share a key between a rejected stale quote and a new confirmation.

For writes, store the command result reference, audit entry and outbox events in the same transaction as the business change. A rollback exposes no partial change. Delivery retries must not repeat the command. Select recipients under current authorization. Reveal no prices to competing carriers.

## 4 Error envelope and status policy

Every failure includes a stable code, safe message, UUID request_id and fields array. Use an empty array for errors unrelated to individual fields. Nested field paths use dot notation. Do not echo credentials, private file keys, SQL details or cross-company existence. Clients branch on code rather than translating message text.

Synthetic example for a stale confirmation, HTTP 409

~~~json
{
  "error": {
    "code": "OFFER_STALE",
    "message": "The quote changed. Review the current offer before accepting.",
    "request_id": "00000000-0000-4000-8000-000000000099",
    "fields": [
      {"field": "expected_revision", "reason": "The selected revision is no longer current."}
    ]
  }
}
~~~

| Status | Meaning and client behaviour |
|---|---|
| 200 | Successful read or action. An empty match list or unavailable price is a valid result. |
| 201 | Resource created, including accepted booking or replacement revision. Use the returned ID. |
| 202 | Planning request queued. Poll the run resource using its run_id. |
| 204 | Successful command with no response body. |
| 400 | BAD_REQUEST or INVALID_CURSOR. Correct syntax or restart pagination. |
| 401 | UNAUTHENTICATED. Invalid, revoked or expired credentials. Generic login failure. |
| 403 | FORBIDDEN. Known resource but disallowed role, action, CSRF or origin. |
| 404 | NOT_FOUND. Same response for missing records and concealed private resources. |
| 409 | CONFLICT, OFFER_STALE, LOAD_ALREADY_BOOKED, RESOURCE_BUSY or IDEMPOTENCY_CONFLICT. Refresh the affected state and resolve the conflict. |
| 413 / 415 | FILE_TOO_LARGE or UNSUPPORTED_MEDIA. Resize or choose a supported format. |
| 422 | VALIDATION_FAILED. Correct indicated fields, missing planning inputs or invalid intervals. |
| 429 | RATE_LIMITED. Respect Retry-After seconds. |
| 500 / 503 | INTERNAL_ERROR or UNAVAILABLE. Report request_id and retry transient failures with bounded backoff and the same command key. |

## 5 Critical workflow contracts

**Shipment to booking.** Create a draft with POST /api/v1/loads, upload any images and publish. An eligible carrier lists available loads and posts an offer. The customer compares the latest submitted rows. Each revision has a new offer ID. The only booking creation operation is POST /api/v1/offers/{offerId}/accept. It accepts the reviewed load ID, revision and amount as preconditions. The server locks the parent first, then checks current offer, price, state, expiry, authority and availability. Enforce one booking per shipment and a composite reference to the selected terms. A bid does not reserve a vehicle.

**Direct payment and cancellation.** Version 1 processes no payments. Unarranged → proposed → agreed records an arrangement, never a receipt. Rejection resets the arrangement. Reject payment credentials, paid status and any transfer instruction. Separate cancellation requests require the opposing party’s decision before pickup. Approval releases reservations. Rejection preserves the prior operational state. Neither updates payment status.

**Private fulfilment.** A company plans a trip from one confirmed winning booking or one internal job. No other company can import that work. Lock trip and resources in deterministic order. Reserve both or neither. Driver acknowledgment precedes pickup, transit and delivery. Delay adds history without skipping a state. Only sanitized progress reaches the booking. Expenses awaiting review block closure. Profit equals agreed revenue minus approved current revisions. A reopened trip must be recertified.

**Decision support.** The proposed single-trip score is 100 times the sum of 0.60 times utilization and 0.40 times proximity. Utilization is shipment kg divided by actual registered capacity. Proximity is 1 divided by (1 + empty km / 100). With missing comparable distances use 100 times utilization across the entire comparison and label the fallback. Missing route data must not silently imply zero distance. Resolve timing before reserving. A batch plan is advisory. Confirm each selected pair through dispatch with fresh checks.

## 6 Proposed extensions and remaining work

- Price prediction is deferred by the SRS. POST /api/v1/ai/price-estimate explicitly returns availability only. There is no amount, tariff, accuracy claim or external price provider. A future estimate needs data, evaluation and a revised response contract.
- Admin verification is proposed as manual review of a voluntarily submitted display identity and statement only. It does not certify licences, legal compliance or vehicle capacity. No private document access or automatic role grant is implied. Add persisted verification cases, immutable subject snapshots, decision history and one pending case per subject before implementing these routes.
- Persist session rotation and CSRF binding, scoped projections and command permissions, audit and idempotency response snapshots before integration. The existing database design alone does not implement these authorization rules. A mobile credential transport, email recovery, full review features and predictive models remain outside this web contract.
- Proposed limits include a 12-character minimum registration password, top 20 matches and up to 50 trips per batch. Revisit limits with the supervisor and load tests. Date-sensitive examples are fixed fixtures. Use a controlled test clock when exercising them later.

## 7 Windows PowerShell checks

From the FYP workspace, install only the pinned validation tools into a temporary directory. This does not change the web package. Node.js and npm are required. No server, database, token or API key is needed.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\docs\api\v1'
$tools = Join-Path $env:TEMP 'dispatch-contract-qa-v1'
New-Item -ItemType Directory -Path $tools -Force | Out-Null
npm.cmd install --prefix $tools --no-audit --no-fund --ignore-scripts @apidevtools/swagger-parser@12.1.0 ajv@8.20.0 ajv-formats@3.0.1
if ($LASTEXITCODE -ne 0) { throw 'Validation dependency installation failed' }
$env:NODE_PATH = Join-Path $tools 'node_modules'
node .\validate.cjs
if ($LASTEXITCODE -ne 0) { throw 'API contract validation failed' }
code .\ENDPOINTS.md
~~~

The validator checks OpenAPI structure, references, operation IDs, documentation coverage, paths, parameter examples, success and error JSON and nine negative schema cases. It makes no HTTP calls. After implementation, add two-company API tests for revoked membership, foreign IDs, authorization before pagination, competing acceptances, retry replay, overlapping reservations, upload spoofing, arrangement permissions and privacy of admin case data. These require a running service and database.
