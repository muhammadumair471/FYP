# Dispatch AI modular monolith architecture

**Intelligent Freight Load Matching and Profit Optimization**  
BS Computer Science FYP • Architecture decision record 1.0 • Proposed web release

Read alongside the [SRS](SRS.md) and [initial review](SYSTEM_ARCHITECTURE.md). This is a design for implementation. The existing React prototype uses browser storage and demo profiles. It provides no server authorization or multi-user guarantees. No mobile app, FastAPI service or database is required to read this document.

## 1 System context

One FastAPI application owns all business operations and one PostgreSQL database holds authoritative state. Public freight discovery and private dispatch meet at the accepted booking. A private job can also start within a company without a marketplace record.

[Open diagram 1 as SVG](architecture/01-context.svg)

```mermaid
flowchart LR
  C["Customer"] -->|Publish and accept| M
  T["Transporter"] -->|Quote as self or company| M
  A["Admin"] -->|Moderate listings and accounts| M
  subgraph S["Dispatch AI"]
    M["Marketplace and bookings"]
    F["Private operations per company"]
    M -->|Winning company booking only| F
    F -->|Approved status fields only| M
  end
  O["Fleet Owner"] -->|Staff, fleet and profit| F
  D["Dispatcher"] -->|Plan and assign| F
  R["Driver"] -->|Assigned work and expenses| F
  F -->|Route points only| OS["OSRM with OSM data"]
  OS -->|Estimated km and time| F
  C -. Direct payment outside platform .-> T
```

“Public” describes a marketplace shared across carriers. Guests see general information. An authenticated carrier sees only eligible open listings, city-level routes, goods, dates, vehicle needs, permitted notes and photos. Precise addresses are exchanged privately after acceptance. Only the customer sees competing quotes together. A carrier sees its own quotes. Admin moderation grants no implicit fleet access.

An individual transporter can maintain a personal vehicle profile and fulfil a booking without joining a company. A person may hold several roles. Every bid identifies one acting carrier, either the individual or an explicitly delegated company. That identity is frozen on acceptance. Changing the active workspace never transfers a booking.

**Version 1 excludes online payments.** The parties arrange payment directly. A booking party may propose terms, and only the other may agree or reject. Record Unarranged → Proposed → Agreed, or return to Unarranged on rejection. Keep actor and timestamp history. Agreement does not establish receipt. No payment gateway, settlement, bank or card credentials enter the system. Delivery and cancellation cannot change arrangement history.

## 2 Containers and components

[Open diagram 2 as SVG](architecture/02-components.svg)

```mermaid
flowchart TB
  W["React web"] -->|HTTPS| E["Same origin reverse proxy"]
  N["Expo client later"] -. HTTPS .-> E
  E -->|API v1| H
  subgraph B["One FastAPI backend"]
    H["HTTP validation and access policy"]
    I["Identity and membership"]
    M["Loads, offers and bookings"]
    F["Fleet, dispatch and trips"]
    P["Expenses and reporting"]
    X["Matching and optimization"]
    U["File access"]
    J["Outbox handler and inbox"]
    Q["SQLAlchemy repositories and transaction scope"]
    H --> I
    H --> M
    H --> F
    H --> U
    H --> J
    M <-->|Booking handoff and progress| F
    F --> P
    F --> X
    I & M & F & P & U & J --> Q
  end
  Q --> DB[("One PostgreSQL database")]
  X -->|Minimal route request| R["OSRM"]
  U --> V[("Private photo storage")]
```

The outer boxes are deployment or storage boundaries. Components inside FastAPI call Python interfaces in the same application. The database symbol represents one database with module-owned tables. Private file storage holds bytes and PostgreSQL holds their ownership and lifecycle. The proxy is a deployment component. Vite takes its place for local web development.

### 2.1 Why one backend fits this FYP

Accepting a bid changes a load, several offers and a booking together. Scheduling binds a truck and driver together. A single SQL transaction gives each operation one commit point. Splitting these writes across independently deployed services would require extra coordination, retry contracts and recovery from partial success. A three-member team would also have to deploy and observe several services before demonstrating the first workflow.

The trade-off is a shared failure domain. A long optimizer run can delay booking traffic. Bound solve time, dataset size and concurrency, keep external calls outside write transactions, and measure API latency separately from planning. If profiling later shows sustained contention, run the planner in an isolated worker from the same release before considering a separately owned service. No message broker or distributed transaction manager is needed for v1.

### 2.2 Module ownership and contracts

Each module exposes commands for changes and queries for permitted views. A command handler coordinates the transaction. Repositories do not commit independently. A module may call another module’s public interface but cannot update that module’s tables directly. Shared infrastructure provides configuration, request context, clocks, IDs, database sessions and logging. Business decisions stay in the owning module.

| Module | Owns | Published responsibility and restriction |
|---|---|---|
| Identity | Accounts, password hashes, sessions, global roles | Authenticate, revoke, suspend and supply a verified actor. No staff grants inferred from a JWT. |
| Companies | Memberships, invitations, owner and dispatcher roles, driver links and bidding mandates | Resolve effective permissions in one company. Only owners control staff. Preserve the last active owner and membership history. |
| Catalog and moderation | Vehicle categories and moderation decisions | Admins retire categories for new use and request audited listing or account actions from their owner modules. Preserve prior booking snapshots. |
| Loads | Drafts, publication, addresses, photo links and expiry | Own listing state and produce separate owner, eligible carrier and booked-party views. |
| Offers | Carrier identity, versioned prices and bid states | Submit, revise, withdraw and compare through authorized queries. Expose only current terms to acceptance. |
| Bookings | Accepted snapshots, cancellation requests, customer progress and direct arrangement history | Coordinate acceptance and cancellation. Expose winning work by carrier and a restricted status view by party. |
| Fleet | Personal vehicles, company trucks, registered kg, driver records and maintenance | Supply eligibility answers and private planning inputs. Never list another fleet’s assets to a customer or rival. |
| Dispatch and trips | Internal jobs, work windows, trips, reservations and progress events | Reserve resources, handle reassignment and driver events, publish permitted progress only. |
| Finance | Estimates, expense revisions, approvals and reports | Calculate trip and company totals for authorized staff. No payment collection. |
| Planning and routing | Route adapter, scoring configuration, recommendation runs and solver outcomes | Read scoped snapshots and return suggestions with reasons. No assignment writes. |
| Media | Staging objects, validated photos, storage keys and lifecycle status | Verify files, authorize reads using parent permissions and remove orphan objects. |
| Notifications and audit | Outbox delivery, per-user inbox and append-only action history | Project committed events to authorized recipients and preserve audit facts without exposing raw private records. |

### 2.3 Dependency and transaction rules

The HTTP adapter accepts versioned JSON under `/api/v1`, multipart uploads for photos and a retry key on repeatable commands. FastAPI validates shape and types. Domain handlers validate ownership, state, time and cross-record rules. SQLAlchemy issues parameterized statements and PostgreSQL enforces final integrity. Alembic owns schema changes. Publish the contracts via OpenAPI for React and later Expo.

Use a thin application coordinator for cross-module workflows. For example, acceptance calls Loads, Offers, Fleet eligibility and Bookings with the same database session. Dispatch reads the authorized booking view. A trip transition passes a small progress value back through the booking interface in the same transaction. These two data directions do not require reciprocal imports between domain modules. Only secondary effects such as notices run after commit.

## 3 Customer shipment to booking

[Open diagram 3 as SVG](architecture/03-booking.svg)

```mermaid
sequenceDiagram
  autonumber
  actor C as Customer
  participant M as Marketplace
  participant B as Booking coordinator
  participant DB as PostgreSQL
  actor T as Carrier
  C->>M: Publish valid draft and ready photos
  M->>DB: Store open load
  T->>M: Search in authorized carrier context
  M-->>T: Eligible open listings only
  T->>M: Submit PKR quote
  M->>DB: Save offer version and notice event
  C->>M: Compare current offers as owner
  M-->>C: Current terms and versions
  C->>B: Confirm offer ID, version and retry key
  B->>DB: Begin, lock load and offers, recheck eligibility
  alt Invalid, stale or already taken
    B->>DB: Roll back changes
    B-->>C: Deny or request fresh review
  else Current and authorized
    B->>DB: Insert booking and freeze terms
    B->>DB: Close bids, mark booked, audit, enqueue events
    B->>DB: Commit all changes
    B-->>C: Booking ID and Unarranged status
    T->>B: Read own confirmed work
    B-->>T: Individual job or winning company queue
  end
```

1. **Draft and publish.** Validate distinct normalized pickup and destination, pickup calendar date in Asia/Karachi, goods type, positive kg and active required category. Notes, photos and indicative PKR budget are optional. After the first offer, changed shipment terms require cancellation and a new listing. An open load expires after its pickup date even when cleanup has not run.
2. **Discover and bid.** Search with pagination and route, category and date filters. Fleet returns an eligibility decision using registered capacity, matching category, active status and declared pickup availability. Apply the same checks on direct offer requests. Reject self-bids across roles and delegated company bids by the customer. A quote does not reserve resources.
3. **Compare.** Only the load owner can compare carrier display names, amounts, timestamps and messages. A revision increments the offer version. The confirmation screen submits the exact reviewed version and offer ID. The server reads the price from the locked record.
4. **Accept atomically.** Authorize the caller, resolve any authorized retry, then lock the load, relevant offers in ID order and qualifying eligibility records. Recheck expiry, ownership, carrier mandate and current state. All offer mutations take the parent load lock first. A stale version requires a fresh review. A rollback leaves no acceptance or notice.
5. **Expose the result.** The committed booking stores the winning carrier, shipment terms, price and PKR currency. The company queue is a filtered booking query, so a delayed notification cannot lose a job. An individual sees only personal work, confirms a suitable vehicle and service window, and reports departure, exceptions and delivery without entering any company workspace.

Enforce one active offer per load and carrier with a partial unique index. Give each carrier a stable non-null identity so individual and company bids follow the same rule. Require one booking per load, a unique selected offer and a composite reference from the booking’s load and offer IDs to that exact offer. Use fixed-precision PKR and positive quantity constraints. Never reuse a cancelled booking’s load.

## 4 Private fleet dispatch

[Open diagram 4 as SVG](architecture/04-dispatch.svg)

```mermaid
flowchart TD
  B["Confirmed company booking"] --> V
  I["Private internal job"] --> V
  V["Authorize company and validate window"] --> P["Create one planned trip"]
  P --> M["Review feasible pairs or choose manually"]
  M --> C{"Dispatcher confirms a pair?"}
  C -->|No| H["Remain unassigned"]
  C -->|Yes| L["Lock trip and resources, recheck constraints"]
  L --> A{"Still feasible?"}
  A -->|No| H
  H -->|Replan| M
  A -->|Yes| R["Commit both reservations and notify driver"]
  R --> K["Driver acknowledges"]
  K --> G{"Pickup allowed?"}
  G -->|Cancellation pending| W["Wait for both parties"]
  W -->|Approved| Z["Cancel and release"]
  W -->|Rejected| K
  G -->|Yes| D["Pickup, transit and delivery"]
  D --> E["Review expenses and certify totals"]
  E --> F["Close trip and report profit"]
  D -. Linked booking only .-> U["Customer sees permitted progress"]
```

### 4.1 Booking handoff and private jobs

The winning company’s authorized owner or dispatcher reads the confirmed booking. Only the booking ID, agreed service terms, required vehicle category, kg, authorized route details and revenue needed for the job enter planning. Give each linked trip a unique booking reference and enforce a matching winning company. Internal jobs have a separate company source and no booking. Require exactly one source per trip. Internal jobs never appear in public searches, booking feeds or customer notifications.

### 4.2 Scheduling and resource integrity

- Owners maintain staff, actual capacity, registration, current city, driver availability and maintenance. Retire assets without deleting history. Example categories are Shehzore, Mazda, 6 Wheeler, 10 Wheeler, 12 Wheeler, 22 Wheeler and Container. A category never determines capacity.
- Use UTC instants for reservations and display Pakistan time locally. A valid planning interval includes its start and excludes its end. Adjacent bookings can meet. Validate travel feasibility and check availability again at confirmation.
- Lock the linked booking when present, then the trip, vehicles and drivers in a consistent order within each type. Use separate PostgreSQL exclusion constraints for intersecting active ranges per company and vehicle, and per company and driver. A proposed implementation uses GiST ranges with btree_gist for scalar identifiers. Apply constraints to active reservations only. A failed insert rolls back both reservations.
- Before pickup, replace old and new reservations in one transaction and require acknowledgment from the new driver. An unfinished trip blocks a second departure on the same resources even after its planned end. A delay adds an event and flags future conflicts for review.

### 4.3 Progress, cancellation and financial closure

The driver may update only their assigned trip. Enforce Planned → Assigned → Acknowledged → Picked up → In transit → Delivered → Closed. The dispatcher closes after financial review. Map assignment to Scheduled and transit and delivery to their corresponding customer statuses. Keep driver identity, staff details, schedules, internal notes, expenses and margins private. Publish a sanitized delay summary where relevant.

Either booking party can request cancellation before pickup. Lock the booking and linked trip, block pickup and departure while pending, and preserve the previous state. Approval by the counterparty cancels the booking and linked work and releases reservations together. Rejection resumes the previous state. Pickup ends cancellation eligibility. For an individual carrier, the recorded start of service is the cutoff. Later disputes remain external exceptions.

Drivers submit costs for their trips. Dispatchers can enter and reconcile expenses. Owners approve or reject with reasons, certify completeness and authorize reopening. Pending items block closure. Preserve the original entry when correcting a cost. Calculate realized operating profit from agreed revenue minus approved expenses, counting fuel, driver cost, tolls, maintenance, handling and empty return once each. A loss stays negative. For internal jobs without assigned revenue, show costs and unknown profit. Separate forecast, incomplete and finalized reports.

## 5 AI recommendation flow

[Open diagram 5 as SVG](architecture/05-recommendations.svg)

```mermaid
flowchart TD
  A["Authorized company jobs and planning window"] --> B["Read scoped vehicles, drivers and commitments"]
  B --> C["Check category, registered kg, availability and conflicts"]
  C --> D{"Eligible pairs?"}
  D -->|No| E["Explain exclusions and keep job open"]
  D -->|Yes| F["Request route estimates with timeout"]
  F --> G{"Comparable empty distances?"}
  G -->|Yes| H["Rank utilization and proximity"]
  G -->|No| I["Use capacity only and label fallback"]
  H --> J["Show inputs, reasons and ranked pairs"]
  I --> J
  J --> K{"Batch planning requested?"}
  K -->|No| O["Dispatcher reviews. No reservation yet"]
  K -->|Yes| L{"Complete travel and cost inputs?"}
  L -->|No| M["Request manual estimates or defer batch"]
  M --> O
  L -->|Yes| N["OR-Tools maximizes feasible profit"]
  N --> P["Report solver status, totals and unassigned jobs"]
  P --> O
  O -->|Human confirmation| Q["Dispatch rechecks before reserving"]
```

### 5.1 Eligibility before ranking

The planner reads one authorized company and planning window. Exclude unavailable or retired resources, maintenance conflicts, insufficient or unknown registered kg, wrong categories, conflicting reservations, unavailable drivers and infeasible time windows. Include existing commitments. Record rejection reasons for authorized staff. Public search receives only the carrier eligibility outcome. A dispatcher can choose another feasible option but cannot override a hard constraint.

### 5.2 Explainable baseline and route estimates

Use the proposed SRS baseline. Utilization equals shipment kg divided by registered capacity kg. Proximity equals 1 divided by (1 + empty km / 100). Score equals 100 × (0.60 × utilization + 0.40 × proximity). Use vehicle ID then driver ID as stable tie breakers. These are proposed design weights, not measured accuracy.

Request road distance and duration through a server-side OSRM adapter using OpenStreetMap data. Send only required route points. Record source, units and timestamp. Label city-level estimates and manual inputs. On timeout, malformed data or missing comparable empty distances, rank the entire comparison by utilization alone. Mark timing unverified until travel inputs are sufficient. Never silently substitute zero or reserve a pair of uncertain feasibility.

### 5.3 Batch optimization

Use OR-Tools inside the backend for bounded runs. Associate each feasible job, truck and driver combination with a binary selection. Maximize the sum of selected estimated revenue minus estimated costs. Enforce one pair per mandatory job, at most one per optional job, travel time between consecutive jobs, no overlapping resource use and fixed existing commitments. Count repositioning costs consistently for the chosen sequence. Missing required inputs block profit optimization until supplied or explicitly deferred.

Return the input revision, routing source, score components, cost assumptions, selected pairs, unassigned jobs and solver status. Distinguish optimal, feasible within the time limit, infeasible and no result before timeout. Never label a timeout as proof of infeasibility. Confirmation runs through Dispatch with current records. Compare plans to a nearest-feasible baseline using identical labelled synthetic fixtures. Record runtime, empty km, feasibility and estimated profit. Historical price and demand prediction remain future work.


## 6 Trust boundaries and access enforcement

| Boundary | Information allowed across it | Control |
|---|---|---|
| Browser or later mobile client → API | User input, requested acting context and credentials | Treat all client IDs, roles, sizes, totals and state as untrusted. Authenticate, validate and authorize server-side before reading or writing. |
| Marketplace → private fleet | A winning company’s booking or a carrier-scoped eligibility question | Resolve the carrier from authenticated authority and booking ownership. Return only eligible listing fields or a restricted progress view. |
| Company A → company B | No private data, even when one user belongs to both | Scope every repository call, join, aggregate, export, file read, inbox query and background job. Use server-verified company context. |
| Application → PostgreSQL | Parameterized queries with authenticated context | Separate migration and runtime roles. Require tenant keys, composite references and row-level policies on private tables. |
| Application → file storage | Opaque object key and validated bytes | Private objects, no public bucket or static path. Authorize each request against its current parent. |
| Application → routing provider | Minimum route points needed for the estimate | Use a configured endpoint, timeouts and response validation. No tokens, customer identity, goods, prices or fleet records leave with a route. |
| Operations and logs | Correlation IDs, bounded error codes and redacted metrics | Keep operational logs separate from restricted audit history. Admin role does not confer database or storage administration. |

### 6.1 Tenant isolation invariant

A private row is readable or writable only when the current account has an active membership in the selected company, the operation is permitted by that membership and the row belongs to that company. Drivers must also match the assigned account. An owner of A who drives for B has only driver permissions in B. Personal vehicles use an individual ownership policy, never an unrestricted null-company condition.

Apply authorization before pagination and counting. Include company ID in private parent and child keys, including expense-to-trip and assignment-to-driver references. Set verified actor and company context transaction-locally for PostgreSQL row-level security. Deny when context is missing. Use a runtime role without ownership or policy bypass and test pooled connections reused by different companies. Keep private fleet tables separate from public booking projections. For carrier checks initiated by customers, expose a narrowly authorized eligibility operation bound to the offer, never a general fleet query.

Do not cache private responses in shared browser or proxy storage. If a server cache is introduced, key by company, actor permissions, resource and version, and invalidate on membership changes. Recheck access on every new request and before delivering deferred results. On workspace change, discard outstanding responses from the prior workspace and clear its client state.

### 6.2 Authentication and authorization flow

1. Register with normalized unique email and validated password. Hash with Argon2id. Never store or log the raw password. Permit Customer and Transporter activation. Company creation grants scoped ownership. Only owners invite staff and delegate company bids. Admin grants use a separate controlled process.
2. On login, rate-limit attempts and return the same failure for unknown accounts and invalid credentials. Verify the hash and active account. Create a revocable session and issue a short-lived signed JWT containing subject, session ID, issuer, audience and expiration.
3. Recommended browser transport uses an in-memory access token sent as a bearer credential and an opaque rotating refresh credential in a Secure, HttpOnly, SameSite cookie. Keep only a digest of the refresh credential server-side. Protect cookie-authenticated endpoints with origin validation and CSRF tokens. Keep credentials out of local storage and URLs.
4. For each call verify the configured signing algorithm, signature, issuer, audience, expiry and live session. Resolve current membership, acting carrier, resource ownership and action. Recheck sensitive permissions inside the write transaction. Reject suspended, revoked or unauthorized sessions immediately.
5. Rotate refresh credentials on use. Revoke the session on logout or detected reuse and clear browser state. A staff removal invalidates that company’s access on the next request without granting privileges elsewhere. A later Expo client can reuse the same API with platform-protected credential storage.

## 7 File upload and retrieval flow

1. The customer creates a draft first. For each multipart upload, authorize draft ownership and editability. Enforce at most five optional photos per load and 5 MB per photo. Reserve attachment slots under a parent lock, counting pending uploads to prevent concurrent limit bypass.
2. Stream with byte and decoded-pixel limits to a private staging area. Check actual image type and decode JPEG or PNG. Reject mismatches, corrupt images and excessive dimensions. Re-encode clean pixels without location metadata, generate a random storage key and ignore user filenames for paths.
3. Store the sanitized object privately. In a short transaction recheck draft ownership and state, link metadata to the parent and mark Ready. Publish only after pending uploads finish or are discarded. Never expose staged files. Explain that visible addresses in the image itself must be removed by the uploader.
4. Authorize every download through the API. The owner may read their own files. An eligible carrier may read allowed open-listing photos. After booking, restrict access to authorized parties and explicitly authorized assigned work. Return private, non-cacheable responses. Do not expose a permanent storage URL.
5. Object storage cannot commit with PostgreSQL. On failure mark the slot failed, release it and schedule deletion of stray objects. A reconciler removes expired staging files and orphan keys after a grace period. Retry cleanup safely. A failed optional photo must not prevent publishing after it is discarded.

## 8 Notifications, reliability and errors

### 8.1 Transactional outbox

Write the domain change, audit fact and outbox event in one PostgreSQL transaction. Example events include OfferSubmitted, BookingConfirmed, CancellationRequested, AssignmentChanged and TripDelivered. Store event ID, resource reference, version, scope and timestamp. Do not store raw photo links, credentials or private financial details in notification messages.

A bounded task in the same backend release claims committed events using a lease and row locking. Resolve recipients against current authorization. Write inbox rows and mark the event processed atomically, with uniqueness on event, recipient and channel. An expired lease allows recovery after a crash. Retry temporary failures with bounded backoff. Flag exhausted retries for operator review and safe replay. A notification failure never replays booking acceptance.

The React client polls its authenticated inbox, marks its own notices read and fetches the current authorized view when opened. Rival bidders receive their own outcome only. Drivers receive their assigned work. A reassigned driver may receive a generic removal notice without further access to trip details. Customer notifications contain only permitted progress. Version 1 requires no email, SMS, push service or broker.

### 8.2 Error contract

Return a stable machine code, brief user message, optional field errors and a request ID. Do not return SQL, stack traces, tokens or evidence of another tenant’s records. Keep a redacted diagnostic record with the same request ID.

| Outcome | Response and recovery |
|---|---|
| Invalid input, file or interval | 422 with field guidance, 413 for excessive size, 415 for unsupported media. Preserve editable data. |
| Invalid or expired session | 401. Attempt one permitted refresh, otherwise request sign-in. |
| Forbidden operation or hidden resource | 403 for a known prohibited action. Return the same 404 for absent and inaccessible private records. |
| Stale offer, conflicting reservation or invalid state | 409. Roll back, reload authorized data and request a fresh decision. Never auto-accept a changed amount. |
| Rate limit | 429 with a retry delay. Bound login, upload and planning requests. |
| Database or application failure | Roll back uncommitted work, return 503 for temporary unavailability or 500 for unexpected failure. Reconcile uncertain outcomes by retry key. |
| Route or solver failure | Preserve posting and booking. Return a labelled partial result, manual-input request or unavailable state. No implicit assignment. |

For booking, expense and other repeatable writes, persist a unique key scoped by actor, company or personal context and operation with a request fingerprint and result reference. Same key and payload returns the previous authorized result. A changed payload conflicts. Resolve concurrent duplicates through database uniqueness and reauthorize on replay. Retry deadlocks only with bounded whole-transaction retries. Do not hold write locks while calling storage, routing or the solver.

## 9 Local development and later deployment

### 9.1 Windows and VS Code

| Layer | Current prototype | Target local integration |
|---|---|---|
| Web | React, Vite and Tailwind on localhost port 5173 | Vite proxies /api/v1 to FastAPI on loopback port 8000. Use local HTTPS to exercise secure cookies. |
| API | Browser-side demo functions | One FastAPI process in an isolated Python environment, with domain modules and an outbox task. |
| Persistence | Browser-local synthetic profiles and listings | PostgreSQL on loopback port 5432, Alembic migrations and a separate disposable test database. |
| Media and routes | No production infrastructure | Private folder outside the web root, synthetic image fixtures and deterministic route responses. Make real OSRM access opt-in. |
| Configuration | No server secrets needed | Server environment supplies database URL, signing keys, allowed origins, media location and routing endpoint. Never put secrets in Vite variables or Git. |

Use separately labelled synthetic accounts for two companies, a dual-role user, individual transporter and customer. Do not import demo profiles as authenticated users. Keep the demo adapter explicitly separate and prevent silent fallback to browser data when the backend is unreachable.

**PowerShell for the existing prototype** from the installed workspace, using its existing dependencies

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd run dev
```

In a second PowerShell window, the existing browser test can exercise the demo when Edge and the locked dependencies are installed.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd test
```

For a fresh frontend checkout with no installed packages, run `npm.cmd ci` in that directory first. These commands do not launch the planned backend. No server bootstrap, migration or container command is defined yet because those files have not been implemented.

### 9.2 Later deployment

1. Serve the compiled React site through a TLS reverse proxy. Route same-origin API traffic to the FastAPI container. Expose HTTPS publicly and keep PostgreSQL, private files and operational endpoints off the public network.
2. Start with one application release and a bounded outbox loop. If adding replicas, share durable session, attachment and outbox state. Lease work in PostgreSQL. Keep the same module interfaces and database.
3. Inject secrets from a protected environment at runtime. Use distinct development, staging and deployment credentials. Use a migration identity only during release. Run Alembic once before switching traffic, check readiness and test a booking with synthetic staging data. Prepare a compatible rollback or restore plan before incompatible migrations.
4. Use private durable object storage and a restricted database connection. Back up database and corresponding objects daily. Test restoration into an isolated environment and recheck tenant isolation. The SRS proposes recovery within four hours and at most 24 hours of test data loss.
5. Monitor latency, conflicts, failed authorizations, outbox age, solver duration, route failures and storage cleanup. Track liveness separately from database readiness. A temporary routing outage must not disable the marketplace.

## 10 Verification and unresolved decisions

These are architecture acceptance checks for future implementation, not claims of passing backend tests.

| SRS reference | Test and required result |
|---|---|
| FR01–06, NF01–02, AT01 and AT06 | Switch companies, reuse a pooled connection and revoke staff access. Try direct files, inboxes, reports, counts, writes and planner results as another tenant and as an unrelated admin. No data crosses scopes. |
| FR07–13, NF03–04, AT02–05 | Race uploads for the fifth slot and reject spoofed files. Race two acceptances, revise an offer and replay a lost response. Require a single valid booking and no partial work or duplicate notices. |
| BR04–06, AT05 | Race pickup against cancellation. Confirm only one valid transition. Verify that an agreed arrangement never moves money or marks receipt. |
| FR14–21, AT07 and AT10 | Race truck and driver reservations separately. Check adjacency, reassignment, delayed return, private internal jobs, personal fulfilment and winning-company visibility. |
| FR22–26, AT08–09 | Use labelled synthetic jobs. Check unknown capacity, route outage, unassigned work, solver timeout, a hand-enumerated optimum and a loss-making trip. Missing cost data must remain unknown. |
| NF05–08, AT11 | Run the SRS load profile, inspect accessibility, restore backups, replay outbox events after a crash, apply migrations from empty and review audit history. |

**Decisions still requiring validation.** This design adopts SRS assumptions A1–A7, including individual carriers, internal company jobs, one truck per shipment and mutual cancellation before pickup. Confirm any change before finalizing the schema. Select a routing host, storage provider, operational retention periods and solver limits during integration. The SRS performance targets and ranking weights remain proposals. No real tariffs, legal obligations or accuracy figures are assumed.

**Implementation order.** Establish identity, membership and isolated persistence first. Then add marketplace acceptance and private media, company dispatch and trip accounting, followed by bounded planning and deployment checks. Integrate the mobile client only after the web contracts are tested.
