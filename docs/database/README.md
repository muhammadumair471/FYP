# Dispatch AI PostgreSQL design

Design baseline for the web release • [SRS](../SRS.md) • [Architecture](../MODULAR_MONOLITH.md)

**Start with the [32-table data dictionary](DICTIONARY.md)** for every column, type, nullable flag, default, key, status and index. [schema.sql](schema.sql) is complete transactional DDL for an empty test database. [verify.sql](verify.sql) is a rollback-only integration test with synthetic fixtures. No connection to the browser demo is required. This is a database design baseline, not a production authorization layer or Alembic migration.

## 1 Entity relationships

[Open the zoomable ERD](ERD.svg) · [Mermaid source](ERD.mmd)

```mermaid
erDiagram
    users ||--o{ user_roles : holds
    users ||--o{ sessions : opens
    users ||--o{ company_members : joins
    companies ||--o{ company_members : grants
    users |o--o| carriers : personal
    companies |o--o| carriers : business
    users ||--o{ personal_vehicles : registers
    vehicle_categories ||--o{ personal_vehicles : classifies
    personal_vehicles ||--o{ personal_services : serves
    bookings ||--o| personal_services : personal_path
    users ||--o{ loads : posts
    locations |o--o{ loads : endpoints
    vehicle_categories |o--o{ loads : requires
    loads ||--o{ load_images : attaches
    loads ||--o{ offers : receives
    carriers ||--o{ offers : bids
    offers ||--o| bookings : selected
    loads ||--o| bookings : confirms
    bookings ||--o{ booking_events : tracks
    bookings ||--o{ reviews : receives
    companies ||--o{ vehicles : owns
    vehicle_categories ||--o{ vehicles : classifies
    vehicles ||--o{ vehicle_documents : has
    company_members ||--o| drivers : links
    drivers ||--o{ driver_documents : has
    vehicles |o--o{ resource_blocks : maintenance
    drivers |o--o{ resource_blocks : leave
    companies ||--o{ internal_jobs : creates
    bookings |o--o| trips : marketplace_source
    internal_jobs |o--o| trips : private_source
    trips ||--o{ assignments : history
    vehicles ||--o{ assignments : reserves
    drivers ||--o{ assignments : accepts
    trips ||--o{ trip_events : records
    trips ||--o{ expenses : incurs
    companies ||--o{ planning_runs : requests
    planning_runs ||--o{ ai_recommendations : computes
    trips ||--o{ ai_recommendations : evaluates
    companies |o--o{ outbox_events : scopes
    outbox_events ||--o{ notifications : delivers
    users ||--o{ notifications : receives
    users |o--o{ audit_logs : acts
    users ||--o{ idempotency_keys : retries
```

The diagram shows business relationships. The dictionary includes all physical references, including repeated tenant keys, audit actors and lookup columns. A circle permits zero, a bar denotes one and a crow’s foot denotes many. Read each end independently. For example, one booking has zero or one linked company trip and a trip has zero or one booking. The alternative source must be exactly one internal job. The endpoints edge represents two independent optional draft city references.

| Relationship | Cardinality and exception |
|---|---|
| User and company | Many to many via one membership per pair. Membership has independent owner, dispatcher, driver and bidding permissions. Each driver links to one membership, at most one driver per member. |
| User and global role | One to many grants, at most one unrevoked grant per role. Customer and Transporter can coexist. |
| Individual or company and carrier | Each may have zero or one carrier. Each carrier belongs to exactly one of these principals. |
| Load and bids | One customer per load. Zero to five photo slots. Zero to many quote revisions and at most one submitted quote per carrier. |
| Booking | One load and one offer per booking. At most one booking per load or offer. Zero to two reviews, one per party. Zero to many dated events. |
| Fulfilment | A personal carrier may schedule one personal service. A company carrier may create one linked trip. Carrier identity prevents using both paths. An internal job may have at most one trip. |
| Trip and resources | A trip has many historical assignments but only one active pair. A driver and vehicle can serve many trips across disjoint windows. Exactly one of driver and vehicle is blocked per resource block. |
| Costs and recommendations | A trip may have many cost revisions, events and recommendations. A planning run evaluates many trips. At most one recommended pair per trip per run. |
| Messaging | One outbox event may generate one inbox row per recipient. Audit and retry records use typed application references where the target spans tables. |

## 2 Identity and tenant isolation

**Example.** A person signs up once. One users.id owns two user_roles rows, customer and transporter. Their own loads use that ID. Their personal carrier profile uses carriers.user_id. A delegated company quote instead uses the company carrier ID while offers.submitted_by still identifies the same user. Do not issue another login when that user joins a company. Check self-bidding against the human actor as well as the selected carrier. Reject company self-bids by that actor.

1. Validate JWT, account, session, membership and chosen action on the server. Do not derive trusted IDs from a request body. Resolve admin grants separately from staff permissions. Check account and company suspension even when a role row exists.
2. Start a transaction. Use parameterized set_config calls with the local flag true for dispatch.user_id and dispatch.company_id, populated only from that trusted context. Clear client caches when switching companies. Never expose raw SQL access or database credentials to a client. Custom settings are trusted backend inputs, not proof of identity. A login able to run arbitrary SQL could change them.
3. Every private fleet record carries a non-null company_id. Composite references such as (company_id,trip_id) prevent referencing another tenant even when the UUID exists. A booking enters a fleet only through a carrier belonging to both that booking and that company. Personal vehicles and services have their own tables. Their owner policy has no company-null shortcut.
4. PostgreSQL enables and forces row-level security on private operational tables. The staff predicate checks the caller’s own active membership. Company A ownership never implies authority in B. This baseline permits owner and dispatcher reads of operational rows, with owner-only restrictions on documents, expenses, planning runs and recommendations. Drivers have no broad fleet reads. A company inbox row also requires its recipient and membership. Restrict column access before granting dispatcher reads of sensitive fields such as license_number.
5. No application login or broad table grants are created. The demo probe is created and rolled back only inside verify.sql. Policies filter reads and deny private writes by default. Runtime access must use a non-owner, non-superuser role without BYPASSRLS. Never grant blanket access to shared tables including users, companies, carriers, offers, bookings, outbox_events or idempotency_keys. Only the trusted API should call purpose-specific queries or commands. No blanket company listing, administrative bypass or driver search is required.
6. Before live integration add least-privilege permissions and reviewed command policies with both USING and WITH CHECK. Add narrow projections for owner staff management, driver work, dispatcher planning and cost entry, and marketplace offer comparison. Drivers must match the current assignment. Customers see sanitized progress and their offers, never private cost totals. Recheck current authority before file downloads, cached results, exports, jobs and notification delivery. Authorize private writes by action, not merely by membership.

## 3 Business transactions

| Operation | Integrity in SQL | Server transaction still required |
|---|---|---|
| Publish | Distinct locations, required published fields, finite positive weight, category FK and five upload positions. | Validate the date in Asia/Karachi, active category, notes, ownership and draft status. Sanitize JPEG or PNG data, inspect bytes, strip metadata and clean up abandoned objects. No raw images in PostgreSQL. |
| Bid | Carrier identity, positive fixed-precision PKR, revision uniqueness, one submitted bid per carrier. | Lock parent first. Validate role and company mandate, reject self-bids and expired loads. Supersede the prior row then insert a new revision. No edits to prior prices. Preserve carrier ownership. |
| Accept | One accepted offer per load. Booking FKs bind customer, shipment, offer, carrier and exact price. | Lock load, offer and eligibility records. Recheck latest revision, submitted status and registered capacity. Mark one accepted, decline competitors, close load, freeze booking terms, write audit and outbox together. Failure rolls back all changes. |
| Arrange or cancel | Booking event track restricts allowed event names. Unique per-booking sequence. | Lock booking to allocate the next sequence. Only the opposing party can accept or reject a proposal. A rejected arrangement returns to unarranged. Freeze pickup during a pending cancellation. Approved cancellation releases resources atomically. |
| Dispatch | Single job source, tenant FKs, one active assignment per trip and independent exclusion constraints for driver and truck. | Lock linked booking, trip and resources in stable order. Validate active driver membership, time window equality, category, registered kg, travel feasibility, leave and maintenance. Check unfinished trips before departure. Release and replace together. |
| Reconcile | Exact money, one successor per expense revision, same-trip replacement, decision details and closure certification. | Require owner review, prevent revision cycles, mark replaced costs superseded, block closure with pending entries, preserve original amounts and certify completeness. Reopen only with an audited reason. |
| Notify | Dedupe by event and recipient, validate tenant linkage, store retry timing. | Store event with the command. Lease, retry and recheck recipient permissions. No private event bodies in the shared queue. Use the same retry key and fingerprint for safe command replay. |

The database enforces structural rules. The application must enforce role permissions, allowed transitions and consistency across commands. For example, a composite FK cannot prove a bid is still submitted. Do not let a general client update booking, assignment or expense rows directly.

**Payments.** No checkout, gateway, wallet, settlement or bank details. Direct arrangements use booking_events. No event means unarranged. Proposed, agreed and rejected record the exchange. Agreement does not prove payment. Precise addresses are exchanged privately outside listing data. Keep free text and snapshots free of payment credentials and private fleet data.

**Vehicle capacity and AI.** Configure Shehzore, Mazda, 6 Wheeler, 10 Wheeler, 12 Wheeler, 22 Wheeler and Container as labels when needed. There is no category capacity field or default. Compare loads.weight_kg or internal_jobs.weight_kg with the specific vehicle’s registered capacity_kg. Unknown capacity prevents registration for service. Query the relevant vehicle table, category and availability before scoring. Record source, timestamp, distance, manual inputs, weights, reasons and solver outcome with each run. Null estimates remain unknown. Never allocate vehicles by inserting a recommendation.

**Financial reporting.** Derive linked revenue from bookings.agreed_pkr and internal revenue from internal_jobs.revenue_pkr. Unknown revenue keeps profit unknown. Subtract only approved current expense rows, preaggregating per trip before joining to other one-to-many tables. Preserve negative results and distinguish actual from estimated profit. Do not create a second revenue stream from arrangement events.

## 4 Lifecycle and implementation assumptions

- All IDs are generated UUIDs. All rows have created_at and updated_at. Updates preserve creation time and refresh updated_at. Append-only trip events, booking events and audit logs block updates and deletes. Idempotency results and outbox target IDs are polymorphic references. Validate the target type and scope in the handler.
- Soft delete users, companies, vehicles, personal vehicles, drivers and their documents by setting deleted_at and changing lifecycle status together. Exclude deleted records from operational queries and eligibility. Keep identity email reserved. Normalize registration and license identifiers before writing. Their uniqueness is scoped to live records within the owning fleet. A returning driver should reactivate the same membership link.
- Disable access when removing membership. Revoke grants by timestamp. Preserve the last active owner with a company lock and count check. Audit membership changes. Retire catalog entries. Close transactional records with statuses instead of deleting them. Foreign keys default to NO ACTION. Purge sessions, expired retries and discarded uploads only under a reviewed retention policy.
- v1 assumes one assignments row binds one truck and driver. Availability dates describe a single declared operating span plus exceptions. Personal carriers are self-operated. Internal revenue is optional. Reviews are an optional extension for completed bookings, subject to party checks and moderation. Document types and expiry dates are operational metadata, not assertions about legal requirements.
- Monetary fields use PKR with two decimals. Use a decimal type in Python. Store absolute instants in timestamptz, display in Pakistan time and keep pickup_date as a local date. Half-open intervals allow adjacent windows. Five MB means 5,000,000 bytes per image here.
- Use versioned JSON schemas on the server for frozen terms, planner settings and evidence. Only object shape is checked in SQL. Avoid duplicating authoritative columns inside JSON. Add indexes after testing actual queries with EXPLAIN ANALYZE. No production latency or matching accuracy is claimed.

## 5 Windows PowerShell verification

Use a **new disposable database** with PostgreSQL 15 or newer, btree_gist available, and createdb and psql on PATH. The test requires a local test administrator to create a temporary probe role and exercise restricted reads. Never use the test administrator as an API login. Supply credentials through PostgreSQL prompts or the local credential store. These commands stop on failure and generate a fresh database name for each run.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\docs\database'
$database = 'dispatch_qa_' + [guid]::NewGuid().ToString('N')
$server = '127.0.0.1'
$admin = 'postgres'
createdb -h $server -U $admin $database
if ($LASTEXITCODE -ne 0) { throw 'Database creation failed' }
psql -X -h $server -U $admin -d $database -v ON_ERROR_STOP=1 -f .\schema.sql
if ($LASTEXITCODE -ne 0) { throw 'Schema creation failed' }
psql -X -h $server -U $admin -d $database -v ON_ERROR_STOP=1 -f .\verify.sql
if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }
psql -X -h $server -U $admin -d $database -c "SELECT count(*) FROM pg_tables WHERE schemaname = 'dispatch';"
Write-Output $database
```

Expect two PASS notices, ROLLBACK and 32 tables. Only test fixtures and the probe role roll back. The empty test schema remains for inspection. Do not rerun schema.sql against an existing schema. Convert the reviewed design into versioned Alembic migrations before integration.

**Evidence and limits.** Both SQL files were executed against a temporary Windows PostgreSQL instance reporting 19.0, using a temporary client rather than system psql. The tests use synthetic values only. They verify tenant reads, a forged workspace, no scope, denied writes, invalid capacity, bad references, quote and booking uniqueness, conflicting and adjacent windows and notice isolation. They are single-session checks. Repeat on the selected deployment version with concurrent clients, including simultaneous acceptances, independent vehicle-only and driver-only races, rollback injection, revoked memberships and pooled-connection reuse. Test API projections and file authorization when those components exist.
