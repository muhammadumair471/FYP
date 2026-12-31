# Dispatch AI | Software engineering handbook

**Intelligent Freight Load Matching and Profit Optimization · Pakistan · BSCS**

A customer wants a dependable quote. A dispatcher needs a truck and driver who can actually do the job. An owner needs to know how much the trip earned after costs. The booking connects those decisions. It records an agreement before the fleet commits resources, and preserves the agreed revenue when costs change.

Use this as the implementation companion to the [SRS](SRS.md), [academic report](FYP-REPORT.md), [user manual](FYP-MANUAL.md) and [test plan](TEST_PLAN.md). Earlier design documents include proposed features. For current behavior consult mounted API routes, migrations and tests. The following scenario is fictional.

## 1. Follow one shipment

1. **Customer.** Post 2,000 kg of packaged textiles from Lahore to Faisalabad. Select a vehicle category and a future pickup window in Pakistan time. Attach permitted cargo photos, review and publish. Keep precise contact details out of public notes and photos.
2. **Transporter.** Choose a personal or authorized company carrier. Review route, weight and timing. Quote PKR 50,000 with pickup and delivery estimates. A quote can precede vehicle registration. Revising it changes the revision the customer must accept.
3. **Customer.** Compare terms across carriers. Accept the reviewed offer with its load ID, expected price and revision. Acceptance freezes the agreement and closes competing offers. If the quote changed, reload it for a fresh decision. Payment arrangements are recorded separately. Money changes hands outside the platform.
4. **Choose the execution path.** An individual carrier uses personal service and booking progress. A winning company plans a private trip against the booking. A company can also start from an internal job with its own revenue, bypassing quotation. Use one source per trip.
5. **Dispatcher.** Plan start and end, request candidate pairs, inspect empty travel and confirm the actual schedule. A 1,900 kg truck fails immediately. A 2,500 kg truck passes the weight check but still needs the correct category, availability and an eligible driver. Body type and usable length are recorded on vehicles. Check physical fit separately.
6. **Driver.** Acknowledge the assignment, record pickup and delivery through the API. Customers see permitted progress. They do not need fleet costs, driver documents or other jobs.
7. **Owner.** Review submitted expenses. For example, fuel 15,000 + driver 6,000 + tolls 2,000 + maintenance 1,000 + other 1,000 = PKR 25,000. With the agreed PKR 50,000, profit is PKR 25,000 and margin is 50%. Resolve all pending costs, certify completeness after delivery and close the trip. The fleet report can now count it.

## 2. Architecture and data flow

```mermaid
flowchart TB
  Web[React web] -->|HTTPS in deployment| API[FastAPI /api/v1]
  Mobile[Expo React Native] --> API
  Web -. separate sample activity .-> Demo[(Browser storage)]
  API --> Auth[Session and role checks]
  Auth --> Market[Loads and offers]
  Market --> Book[Booking and events]
  Book --> Personal[Personal service]
  Book --> Fleet[Company trip and assignment]
  Job[Internal job] --> Fleet
  Fleet --> Cost[Expenses and profit]
  Fleet -->|Read snapshot| AI[Matching and optimization]
  AI -->|Suggestions| Staff[Human review]
  Staff -->|Explicit assignment request| API
  API -->|Scoped transactions| DB[(PostgreSQL)]
  API --> Files[Private uploads]
  API -. optional road estimates .-> OSRM[OSRM]
```

**Why a modular monolith?** One API and one transactional database let three students maintain one deployment and enforce one winner per shipment. Separate marketplace and fleet services would need a recovery strategy for a booking saved in only one service. The tradeoff is shared release timing and CPU contention. Bound solver work and measure latency before introducing queues.

| Location | Responsibility | Where to start debugging |
| --- | --- | --- |
| frontend-web/src | React routes, role workspaces, forms, API state | routes/AppRoutes.jsx, services/api.js, then customer, transporter or fleet |
| mobile-app | Expo customer and transporter journeys | App.js, src/Screens.js, src/api.mjs and src/market.mjs |
| backend/app | HTTP validation, identity, company scope and domain commands | main.py → api/v1/router.py → domain router → service or database function |
| backend/app/models and backend/migrations | Mapped records, relationships, database rules, privileges and history | Compare models with versions and SQL before changing fields |
| backend/app/ai and ai-engine | Gather authorized inputs, score or solve, format explanations | Check the API snapshot first, then matching, optimization or pricing |
| deploy and docker-compose.yml | Environment setup, database roles and stack checks | Follow [deployment steps](DEPLOYMENT.md) and inspect health before using real workflows |

**Data boundaries.** A user can hold several roles. A carrier identifies the bidder. Company membership determines private authority. A user ID or a dashboard selection alone cannot authorize a company write. The admin reviews cases and documents within moderation scope. A dispatcher can assign resources and submit expenses. Only an owner controls financial review and projections. A linked driver sees their assignments. Keep demo activity out of evaluation data.

## 3. Booking sequence and recovery

```mermaid
sequenceDiagram
  actor C as Customer
  participant A as Booking API
  participant D as PostgreSQL
  C->>A: Accept offer with reviewed price, revision and retry key
  A->>D: Check customer, active load and terms in transaction
  alt Current offer and open load
    D->>D: Record winner, booking, competing decisions and audit
    D-->>A: Commit
    A-->>C: Booking identity
  else Stale terms or another winner
    D-->>A: Refuse conflicting change
    A-->>C: Refresh offers and booking state
  end
```

A lost response can hide a successful commit. Retry the same command with the same key and body within the supported window. A different decision needs a new key. Two distinct offers accepted concurrently must produce one booking. An audit failure must roll back the business change. See [booking tests](../backend/tests/test_bookings.py).

### Dispatch state machine

```text
planned → assigned → acknowledged → pickup_started → picked_up → in_transit → delivered
             ↑              │                                                   │
             └─ replacement ┘                                    certify then close → closed
                                                                   ↑                    │
                                                                   └─ reopen to delivered
```

Assignment reserves both resources atomically. Replacement before pickup requires a reason and fresh acknowledgement. Delay and issue events preserve the stage. For an internal job, cancellation is possible before picked_up. A marketplace booking follows the mutual cancellation process. Reopening requires an owner and reason and clears certification.

Intervals include the start and exclude the end. A reservation ending at 11 AM does not overlap one starting at 11 AM. Travel between cities can still make that plan impossible. Send event times with UTC offsets. Reject invalid order or times, refresh on a reservation conflict and avoid automatic reassignment.

### Logical data model

```mermaid
erDiagram
  USERS ||--o{ LOADS : posts
  LOADS ||--o{ OFFERS : receives
  CARRIERS ||--o{ OFFERS : submits
  OFFERS ||--o| BOOKINGS : wins
  BOOKINGS ||--o{ BOOKING_EVENTS : records
  COMPANIES ||--o{ COMPANY_MEMBERS : authorizes
  COMPANIES ||--o{ VEHICLES : operates
  COMPANIES ||--o{ DRIVERS : links
  TRIPS ||--o{ ASSIGNMENTS : retains
  VEHICLES ||--o{ ASSIGNMENTS : serves
  DRIVERS ||--o{ ASSIGNMENTS : accepts
  TRIPS ||--o{ TRIP_EVENTS : records
  TRIPS ||--o{ EXPENSES : incurs
```

The diagram shows core relationships. A booking or internal job supplies the trip source. Historical assignments explain replacements. The generated reference below lists actual mapped columns and foreign keys. Mapped planning or review tables alone do not establish an active feature.

## 4. What the AI does

**Single trip.** Eliminate incompatible, unavailable, overloaded or conflicting pairs and check travel time. For feasible pairs with distances, score out of 100 using 30% weight utilization, 25% proximity, 20% route efficiency, 15% category fit and 10% readiness. Example with 2,000/2,500 kg, 25 empty km, 120 loaded minutes, 30 approach minutes and 60 minutes slack gives 100 × (0.30×0.8 + 0.25×0.8 + 0.20×0.8 + 0.15×1 + 0.10×0.5) = **80**. Type is constant after filtering. Missing approach distance switches the comparison to utilization alone. Missing required travel time can exclude a pair. A score of 80 is a rank signal, never an 80% likelihood. [Matching rules](../ai-engine/README.md)

**Fleet plan.** An owner submits candidate combinations and estimated costs. For each option choose zero or one. Maximize total expected contribution in paisa subject to at most one selection per conflicting pair. Suppose A earns 10,000 and conflicts with both B and C. B and C earn 6,000 each and can run together. Greedy takes A. The feasible pair earns 12,000, a 20% improvement in this illustration. Only OPTIMAL proves the best result within submitted choices. FEASIBLE leaves the bound unresolved. UNKNOWN uses a baseline fallback. No reservations are created. [Solver limits](../ai-engine/optimization/README.md)

**Return freight.** Compare independent backhaul opportunities against the next commitment, route durations and handling time. Review one at a time before bidding. A suggested return has no guaranteed customer acceptance. [Return rules](../backend/RETURNS.md)

**Pricing experiment.** The optional random forest uses fictional data split chronologically into 216 training, 72 calibration and 72 test cases. Compare mean absolute error in PKR against the baseline. Report the split, errors and interval coverage separately. A disabled model should show unavailable. Field claims require permissioned local data and a later holdout period. [Experiment](../ai-engine/pricing/README.md)

**Accounting.** Current pending and approved costs count once. Exclude superseded and rejected entries. Without recorded costs or explicit zero-cost certification, profit remains unknown. Margin = 100 × net profit / revenue for positive revenue. A loss remains negative. Fleet margin uses aggregate totals from finalized trips. Never mix projected savings with the ledger. [Financial rules](../backend/EXPENSES.md)

## 5. Requirements and traceability

Each row defines an observable acceptance condition and one representative operation, mapped table and backend test module. Paths use /api/v1. The checker verifies references, while executing the tests establishes behavior. Additional controls belong in the [security review](../backend/SECURITY_REVIEW.md).

| ID | Required outcome | Operation | Table | Test module |
| --- | --- | --- | --- | --- |
| FR01 | Authenticate valid credentials and reject invalid sessions | POST /auth/login | sessions | test_auth |
| FR02 | Restrict company authority to authorized members | GET /companies/{company_id}/members | company_members | test_onboarding |
| FR03 | Scope truck details and documents to the company | GET /companies/{company_id}/vehicles | vehicles | test_fleet |
| FR04 | Validate customer shipment data before publication | POST /loads | loads | test_loads |
| FR05 | Let the carrier quote before truck registration | POST /loads/{load_id}/offers | offers | test_offers |
| FR06 | Accept one current offer even with competing requests | POST /offers/{offer_id}/accept | bookings | test_bookings |
| FR07 | Record individual carrier service separately | POST /bookings/{booking_id}/personal-service | personal_services | test_bookings |
| FR08 | Plan a valid company booking or internal job | POST /companies/{company_id}/trips | trips | test_trips |
| FR09 | Prevent conflicting reservations | POST /companies/{company_id}/trips/{trip_id}/assignments | assignments | test_trips |
| FR10 | Enforce ordered driver milestones | POST /companies/{company_id}/trips/{trip_id}/events | trip_events | test_journey |
| FR11 | Count current expenses once | GET /companies/{company_id}/trips/{trip_id}/profit | expenses | test_expenses |
| FR12 | Expose final totals only to an authorized owner | GET /companies/{company_id}/fleet/profit | trips | test_expenses |
| FR13 | Screen pairs before ranking | POST /companies/{company_id}/ai/matching | trips | test_matching_api |
| FR14 | Compare compatible alternatives for the owner | POST /companies/{company_id}/ai/optimize | trips | test_optimization_api |
| FR15 | Return reviewable backhauls without automatic booking | POST /companies/{company_id}/ai/return-loads | loads | test_returns |
| FR16 | Restrict inbox reads to their recipient | GET /notifications | notifications | test_notifications |
| FR17 | Restrict moderation queues to administrators | GET /admin/reports | review_cases | test_admin |
| FR18 | Deny another company access to private trips | GET /companies/{company_id}/trips/{trip_id} | trips | test_security_access |

From backend, run `.\.venv\Scripts\python.exe -m scripts.traceability`. Open the generated **engineering.html** in your system temporary folder using the printed path. Search for a requirement ID, a route fragment or a column. The file reads application metadata only. Run again after API or model changes.

## 6. Engineering lifecycle for three students

Use short increments with one demonstrable outcome each. These are suggested responsibilities and review gates, independent of individual contribution claims.

| Increment | Member A · web and UX | Member B · backend and data | Member C · mobile and AI | Exit evidence |
| --- | --- | --- | --- | --- |
| 1 · access | Role selection and forms | Sessions, migrations and company boundaries | Mobile sign-in and expiration | Two companies cannot read one another’s private records |
| 2 · agreement | Customer comparison and carrier bids | One winner, revisions and retries | Mobile load, photo and offer journeys | Two competing accepts leave one booking |
| 3 · delivery | Fleet calendar and assignment | Resource locks and driver events | Ranking and route fixtures | Exact capacity passes and overload fails |
| 4 · value | Reports and error states | Cost decisions, certification and export | Baseline comparison and synthetic evaluation | Reconcile one trip manually and explain one rejected pair |
| 5 · submission | Usability walkthrough | Restore rehearsal and API evidence | Device tests and experiment record | Peer review, tagged build and signed acceptance log |

**Change control.** Reproduce the issue with fictional inputs. Link a requirement ID to the issue and write the expected result. Review API compatibility, migrations and access boundaries before coding. Add a failing regression, implement, rerun affected suites and regenerate the reference. A different member reviews the diff, test output, migration recovery and documentation. Record the commit, reviewer and remaining risk.

### Quality gates and risks

| Concern | Check and response |
| --- | --- |
| Privacy | Test valid access first, then repeat with a second company for lists, details and file bytes. Block release on any disclosure. Keep tokens, precise addresses and receipts out of logs. |
| Integrity | Simulate simultaneous acceptance and resource assignment. Expect one winner and no partial writes. Retry uncertain writes with the original key. |
| Availability | Compare /health with /api/v1/health/db. If only the database check fails, inspect connectivity and grants. Preserve pending user input. Mark missing route or pricing data explicitly. |
| Performance | Proposed benchmark on a named machine with a seeded QA dataset and 20 concurrent users for five minutes. Record request count, failures and p95 by route. Proposed target for ordinary list reads is p95 under 1 second. Report optimization separately. Its two-second solver budget excludes HTTP and database time. |
| Usability | Confirm quoting and acceptance at narrow and desktop widths. Check keyboard traversal, field labels, focus after errors and PKT timestamps. Repeat on a physical phone with a network interruption. |
| Recovery | Back up database and uploads together before migration. Restore into an isolated environment, reapply grants, verify counts, retrieve a private receipt as its owner and deny another tenant. Record elapsed recovery time. |

### Reproduce and release

1. Follow [PostgreSQL setup](../backend/POSTGRESQL.md) and [authentication setup](../backend/AUTH.md). Use separate runtime and migration accounts. Keep secrets outside Git. In backend check `.\.venv\Scripts\python.exe -m alembic heads` for the current revision before upgrading. Apply migrations and runtime grants following [deployment](DEPLOYMENT.md).
2. Start the local database, then in backend run `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Check both health routes and open [interactive API](http://127.0.0.1:8000/docs). In frontend-web run `npm.cmd run dev`. Follow [Expo setup](../mobile-app/README.md) for the device API address.
3. In backend run `.\.venv\Scripts\python.exe -m scripts.test_auth` using the disposable local test setup. In frontend-web run `npm.cmd run build` then `npm.cmd test`. In mobile-app run `npm.cmd test`. Browser fixtures and mobile mocks cannot prove a live device journey.
4. Rehearse [manual cases](TEST_PLAN.md) with separate identities. Capture the load, booking and trip identifiers, rejection reason, expense decisions and final arithmetic. Record build, date, expected and observed results. Leave unexecuted cases open.
5. For a release, pin the reviewed revision, verify backups and health, smoke-test with fictional data and monitor failures. Roll back compatible application changes or apply a reviewed forward database repair. Never downgrade populated tables blindly.

## 7. Defense and remaining work

Start with the load, show why a changed offer needs renewed consent, then use a company booking to demonstrate one rejected and one eligible truck. Explain the difference between advice and reservation. Use the driver API for milestones, then reconcile the final ledger. Show the solver counterexample separately. [Defense guide](FYP-DEFENSE.md)

Prioritize a dedicated driver interface, physical-device testing, signed user acceptance, recovery measurements and a permissioned freight dataset. The existing evidence cannot establish actual savings, a live GPS tracking service, online payment settlement or national market accuracy.
