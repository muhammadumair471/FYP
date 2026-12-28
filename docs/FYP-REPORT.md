# Dispatch AI
## Intelligent Freight Load Matching and Profit Optimization

BS Computer Science • Final year project • Pakistan

Implementation reviewed at [d15016d](https://github.com/muhammadumair471/FYP/tree/d15016d)

[User manual](FYP-MANUAL.md) · [Demo, viva and submission checklist](FYP-DEFENSE.md) · [Test plan](TEST_PLAN.md)

### Abstract

Dispatch AI connects a shipment request to a carrier's private dispatch operation. Customers compare competing offers and choose one. A company can then allocate a truck and driver, record delivery and reconcile operating costs against agreed revenue. The project examines how a single booking can link those workflows while keeping fleet and financial information private. It implements web and mobile clients, a shared API and database transactions. Decision support covers eligibility, ranking, constrained scheduling, return loads and optional price estimation. Evaluation combines workflow tests with a synthetic pricing experiment. Field profitability and real freight prediction accuracy remain unmeasured.

### 1. Introduction and problem statement

A Lahore to Faisalabad shipment involves three decisions. The customer needs a credible offer, the dispatcher needs a feasible truck and driver, and the owner needs to know what remains after expenses. A low quote alone cannot establish feasibility. The accepted price alone cannot establish profit.

The engineering problem is to preserve the same agreement across those decisions while protecting private schedules, driver details and costs. Concurrent acceptances, changing vehicle availability and missing receipts complicate the process. Pakistan-specific choices include PKR, kilograms, local city references and Asia/Karachi service dates. No national market prevalence is inferred.

### 2. Objectives and acceptance criteria

| Objective | Observable acceptance criterion | Evidence |
|---|---|---|
| Connect demand and supply | Concurrent acceptance attempts produce one booking | [Booking tests](../backend/tests/test_bookings.py) |
| Protect private operations | Another firm cannot read assets, documents, trips or costs | [Access tests](../backend/tests/test_security_access.py) |
| Enforce dispatch feasibility | Permit exact capacity, reject overload and overlapping reservations, enforce milestone order | [Journey](../backend/tests/test_journey.py) and [trip tests](../backend/tests/test_trips.py) |
| Explain accounts | Trace final profit to agreed revenue and reviewed cost versions | [Expense tests](../backend/tests/test_expenses.py) |
| Support human decisions | Screen infeasible alternatives and compare feasible plans with a baseline | [Matching](../backend/tests/test_matching.py) and [optimization tests](../backend/tests/test_optimization.py) |

### 3. Literature and context outline

1. **Market coordination.** Compare open quotation with internal dispatch. Examine information asymmetry, the timing of address disclosure and the difference between an offer and a booking. Local prevalence would require published evidence or permissioned field interviews.
2. **Scheduling.** Contrast individual ranking with joint optimization when attractive trips share a driver. Review [CP-SAT solver outcomes](https://developers.google.com/optimization/cp/cp_solver) and distinguish feasibility from proof of optimality.
3. **Empty travel.** Discuss directed roads, return detours and the [OSRM route service](https://project-osrm.org/docs/v5.24.0/api/). Examine the limitations of city-level distance and missing travel times.
4. **Freight pricing.** Compare simple unit rates with [random forest regression](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestRegressor.html). Consider seasonality, temporal leakage and bias from observing accepted quotes only.
5. **Tenant isolation.** Review [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) and privilege separation. Explain why a valid account ID alone cannot establish company authority.

This is a literature chapter outline. A systematic review and local field survey remain outside the evidence collected.

### 4. Methodology

The project follows incremental design and implementation. Define the contract and state transitions, express invariants through constraints and transactions, expose validated requests, then build role-specific views. Test boundaries with fictional fixtures and an isolated database. Compare outcomes with the criteria above. Separate feasibility, ranking and cost assumptions so each can be evaluated independently. The unit of analysis changes from a shipment or trip in functional tests to a candidate pair in matching and a dated shipment in pricing.

### 5. Requirements and scope

| Actor | Implemented functions | Boundary |
|---|---|---|
| Customer | Post with optional photos, compare offers, accept, follow progress | Own shipments and permitted booking details |
| Transporter | Discover, filter, bid, revise, withdraw and track bookings | Personal or authorized company carrier |
| Fleet owner | Manage members and assets, dispatch, review costs and report profit | Active company |
| Dispatcher | Schedule, assign resources and submit costs | No owner-only membership or financial decisions |
| Driver | Acknowledge, submit events and record eligible expenses through API | Own assigned work |
| Admin | Review verification, documents, reports, moderation and audits | Protected decisions with reasons |

One user may hold multiple roles. A limited marketplace view protects private addresses and contacts. A winning offer freezes the agreed amount. An independent carrier can provide personal service. An authorized company can turn its booking into a trip or create internal work. Version 1 records direct payment arrangements. No payment gateway processes funds.

**Quality requirements.** Validate on the server, isolate tenants, protect secrets outside Git, preserve event history, calculate PKR with decimals and tolerate missing route data. Reject unauthorized writes and conflicting reservations. Responsive layouts and actionable errors support usability. No throughput, uptime, formal security or accessibility certification is asserted.

### 6. System architecture

~~~mermaid
flowchart TB
  Web[React and Vite web] --> API
  Mobile[React Native and Expo] --> API
  subgraph App[FastAPI modular monolith]
    API[HTTP API and authentication] --> Market[Loads offers bookings]
    API --> Fleet[Company fleet trips expenses]
    API --> Review[Admin and notifications]
    API --> AI[Matching optimization returns pricing]
    AI --> Routes[Route service]
    Market -->|Company booking| Fleet
  end
  Market --> DB[(PostgreSQL)]
  Fleet --> DB
  Review --> DB
  AI -->|Authorized snapshot| DB
  Routes -. Optional .-> OSRM[OSRM road network]
~~~

Clients are untrusted. The API checks expiring JWTs, current permissions and company scope. Passwords use Argon2id. Browser refresh uses a cookie and CSRF proof. Expo SecureStore holds short-lived session details. SQLAlchemy describes the data, Alembic versions it and protected PostgreSQL functions enforce critical operations. The database runtime role differs from the migration owner.

One backend keeps booking creation and competing-offer updates in one transaction. Splitting those writes across services would add distributed failure handling without a demonstrated scaling need. AI modules run inside the backend. Compose defines PostgreSQL, a migration job and FastAPI. Web and Expo run separately. Hosting remains unverified.

### 7. Core entity relationship diagram

~~~mermaid
erDiagram
    USERS ||--o{ USER_ROLES : holds
    USERS ||--o{ COMPANY_MEMBERS : joins
    COMPANIES ||--o{ COMPANY_MEMBERS : authorizes
    USERS ||--o| CARRIERS : personal
    COMPANIES ||--o| CARRIERS : represents
    USERS ||--o{ LOADS : posts
    LOADS ||--o{ LOAD_IMAGES : includes
    VEHICLE_CATEGORIES ||--o{ LOADS : requires
    LOADS ||--o{ OFFERS : receives
    CARRIERS ||--o{ OFFERS : submits
    OFFERS ||--o| BOOKINGS : wins
    LOADS ||--o| BOOKINGS : produces
    BOOKINGS ||--o{ BOOKING_EVENTS : records
    BOOKINGS o|--o| TRIPS : supplies
    INTERNAL_JOBS o|--o| TRIPS : supplies
    COMPANIES ||--o{ INTERNAL_JOBS : creates
    COMPANIES ||--o{ TRIPS : operates
    COMPANIES ||--o{ VEHICLES : owns
    VEHICLE_CATEGORIES ||--o{ VEHICLES : classifies
    COMPANY_MEMBERS ||--o| DRIVERS : links
    TRIPS ||--o{ ASSIGNMENTS : retains
    VEHICLES ||--o{ ASSIGNMENTS : allocated
    DRIVERS ||--o{ ASSIGNMENTS : allocated
    TRIPS ||--o{ TRIP_EVENTS : records
    TRIPS ||--o{ EXPENSES : incurs
~~~

A circle means optional, a bar means one and a fork means many. Each carrier has one principal. A trip has exactly one source, either a booking or an internal job. Unique load and offer keys prevent duplicate bookings. Assignment history can contain multiple rows but only one active allocation per trip. Composite keys such as (company_id, trip_id) bind expenses to the correct tenant. Registered capacity belongs to the individual vehicle.

This logical view omits supporting entities including sessions, documents, notifications, audits and personal vehicles. Consult [mapped entities](../backend/app/models/__init__.py) and [migrations](../backend/migrations/versions) for the physical schema.

### 8. API overview

The generated OpenAPI schema contained 96 paths and 128 operations including root health. Examples below use /api/v1. Prepend /companies/{company_id} to company rows. See [local Swagger](http://127.0.0.1:8000/docs) for bodies and headers.

| Scope | Examples |
|---|---|
| Account | POST /auth/register, /auth/login, /auth/refresh, /auth/logout and GET /users/me |
| Public marketplace | POST /loads, POST /loads/{load_id}/publish, GET /loads, POST or GET /loads/{load_id}/offers |
| Booking | POST /offers/{offer_id}/accept, GET /bookings/{booking_id}, POST /bookings/{booking_id}/cancellation |
| Company assets | GET /vehicles, GET /drivers, POST /trips, POST /trips/{trip_id}/assignments |
| Company driver | GET /my-assignments, POST /assignments/{assignment_id}/acknowledge, POST /trips/{trip_id}/events |
| Company finance | POST /trips/{trip_id}/expenses, GET /trips/{trip_id}/profit, GET /fleet/profit.csv |
| Company AI | POST /ai/matching, /ai/return-loads, /ai/optimize |
| Shared services | POST /routes/estimate, POST /ai/price-estimate, GET /notifications, GET /admin/audit-logs |

Use the same idempotency key only for an identical retry where required. A 401 calls for authentication, 403 indicates insufficient authority, 404 can conceal private resources, 409 indicates conflict and 422 signals invalid inputs.

### 9. Decision methods and accounts

**9.1 Matching.** Check active company authority, planned trip source, exact category, registered kilograms, driver, availability, travel time and conflicts. A 2,500 kg vehicle passes the capacity test for 2,500 kg but fails for 2,500.001 kg. Missing required travel time excludes a candidate. Rank up to 20 eligible pairs.

| Feature | Weight | Normalization |
|---|---:|---|
| Utilization | 0.30 | Load kg / registered kg |
| Approach | 0.25 | 100 / (100 + empty km) |
| Route | 0.20 | Loaded minutes / (loaded + approach minutes) |
| Type | 0.15 | 1 after exact match |
| Readiness | 0.10 | Smaller of 1 and readiness slack in minutes / 120 |

Multiply the weighted sum by 100. Type is constant among survivors. Vehicle and driver UUIDs resolve ties. If any feasible approach lacks distance, all survivors switch to utilization alone for comparability. This [heuristic](../ai-engine/README.md) estimates no probability. Dispatch checks resources again when reserving them.

**9.2 Fleet optimization.** Choose a binary xᵢ per submitted trip, truck and driver option. Maximize Σ xᵢ × (revenueᵢ − fuelᵢ − driverᵢ − tollsᵢ − maintenanceᵢ − otherᵢ) in integer paisa. Impose xᵢ + xⱼ ≤ 1 for duplicate work or conflicting schedules and transfers. Selection is optional. Missing costs flag an incomplete comparison.

The owner can compare up to 100 options across 25 trips. The [optimizer](../ai-engine/optimization/README.md) uses configured directed durations and compares OR-Tools CP-SAT against descending standalone profit under identical conflicts. The search budget is two seconds. Only OPTIMAL proves the best result within the submitted model. FEASIBLE has no proof. UNKNOWN or a weaker incumbent leads to the greedy fallback. Nothing is automatically assigned.

**9.3 Return matching.** The [return search](../backend/RETURNS.md) treats the original pickup as home. Screen for remaining capacity, active load, direction, distance, time and the next commitment. Detour is the positive excess of approach + loaded + onward distance over direct distance home. Fit equals (direct − onward) / (direct + detour). Higher fit and shorter approach take priority. Estimated profit uses loaded km × supplied revenue rate less total km × supplied cost rate. Missing rates leave financial fields unknown. Configured lanes and optional [OSRM routing](../backend/ROUTING.md) provide estimates. An unavailable route gives no evidence of zero travel. Recommendations still require dispatcher review and a separate offer.

**9.4 Accounting.** Subtract current pending and approved expenses once from agreed booking or internal contract revenue. Exclude rejected and superseded versions. Margin is net profit divided by positive revenue times 100. Without entries or certification, costs and profit are unknown. Pending amounts make figures provisional. Owner certification and closure of delivered work with known revenue support final reporting. [Ledger profit](../backend/EXPENSES.md) does not prove cash collection.

### 10. Dataset provenance and evaluation

The [synthetic CSV](../ai-engine/pricing/synthetic_demo.csv) contains 360 fictional records. The [generator](../ai-engine/pricing/demo.py) uses a fixed seed, arbitrary rates and noise. No permissioned market history was available. Workflow fixtures use fictional transactions. The [city catalog](../backend/scripts/routing_cities.py) supplies reference locations. User-entered weights, costs and provider estimates are operational inputs and do not constitute an observed market dataset.

The baseline multiplies distance by the training median PKR per kilometre. The optional [pipeline](../ai-engine/pricing/train.py) uses 100 random forest trees, numeric distance and weight, and one-hot encoded category, goods, service and pickup month. Split distinct request dates chronologically. Reject duplicate shipments and purge labels unavailable at cutoffs. Fit preprocessing on training rows only. Use the calibration 90th percentile of absolute error for an indicative interval with a zero lower floor. Save the joblib pipeline and version metadata together.

**Historical synthetic experiment** from the [pricing record](../ai-engine/pricing/README.md). The split was 216 fit, 72 calibration and 72 held-out rows. Training was not repeated for this report.

| Method | MAE in fictional PKR | RMSE in fictional PKR | R² | Range half-width in fictional PKR |
|---|---:|---:|---:|---:|
| Median unit rate | 13.43 | 15.62 | 0.580 | 23.76 |
| Random forest | 3.37 | 4.34 | 0.968 | 7.62 |

MAE averages absolute misses. RMSE penalizes large errors more heavily. R² compares squared error with predicting the test mean. The forest reproduced the synthetic generator more closely on this split. The interval has no guaranteed coverage. Pricing is disabled by default. These results cannot establish market accuracy or guaranteed quotes.

### 11. Test evidence and reproduction

| Executed on the reviewed code | Result | Evidence boundary |
|---|---|---|
| Backend with disposable local PostgreSQL | 124 passed in 263.627 s | Alembic upgrade and drift check, role grants, fictional seed, API and database tests |
| Vite production build | Passed | Compiled web assets |
| Edge browser tests | 24 passed | Simulated API responses |
| Node mobile tests | 14 passed | Client logic and simulated responses |
| Local startup check | HTTP 200 on /dashboard, direct and proxied database health | Native Windows stack, no browser transaction implied |

The first direct unittest invocation failed with two import errors. The supported runner below uses discovery and provisions the test database. An interrupted session had no retrievable final result and is excluded. During local startup the web proxy briefly returned 500 before FastAPI became ready. Both readiness URLs subsequently returned status ok.

The [journey test](../backend/tests/test_journey.py) checks the marketplace-to-profit path and the registered capacity boundary. The [manual acceptance protocol](TEST_PLAN.md) covers case M01 through M04. Its historical totals are separate from this run. Manual journeys, physical phones, live route coverage, sustained load, containers and hosted production were not validated by these checks.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Backend tests failed' }
Set-Location ..\frontend-web
npm.cmd run build
if ($LASTEXITCODE) { throw 'Web build failed' }
npm.cmd test -- --workers=2 --reporter=list
if ($LASTEXITCODE) { throw 'Browser tests failed' }
Set-Location ..\mobile-app
npm.cmd test
if ($LASTEXITCODE) { throw 'Mobile tests failed' }
~~~

### 12. Limitations and future work

| Implemented today | Open evaluation or planned extension |
|---|---|
| Web customer, transporter, fleet, review and notification workflows | Supervised usability and accessibility study |
| Expo customer and transporter views with short-lived access | Test on physical devices, add native refresh and revocation |
| Driver milestones through the API | Dedicated driver interface and field validation |
| City-level estimates and optional route previews | Validate truck restrictions, positioning and route coverage |
| Fixed heuristic, bounded optimization and synthetic pricing | With permission, evaluate new routes over time, compare greedy and solver profits on identical alternatives and measure observed empty kilometres against a baseline |
| Local startup and Compose configuration | Verify container startup, restore backups in staging and test monitoring before any deployment claim |

Online payments remain outside version 1. No customer adoption, fuel savings, market share or measured commercial benefit is claimed.

### 13. Conclusion

The project demonstrates a traceable link between choosing an offer, reserving resources and calculating profit from recorded costs. Its key design decision is to expose booking progress while keeping company operations private. A recommendation is advisory, an agreed price is contract revenue and a final report depends on reviewed costs. The next research question is whether those decisions improve outcomes on permissioned real trips.

### 14. References and appendices

1. Dispatch AI team. [Reviewed implementation and revision](https://github.com/muhammadumair471/FYP/tree/d15016d), [API composition](../backend/app/api/v1/router.py) and [security review](../backend/SECURITY_REVIEW.md).
2. Dispatch AI team. [Pricing experiment](../ai-engine/pricing/README.md), [optimization assumptions](../ai-engine/optimization/README.md) and [test protocol](TEST_PLAN.md).
3. PostgreSQL Global Development Group. [Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).
4. Google OR-Tools. [CP-SAT Solver](https://developers.google.com/optimization/cp/cp_solver).
5. Scikit-learn developers. [RandomForestRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestRegressor.html).
6. OSRM Project. [HTTP API and Route service](https://project-osrm.org/docs/v5.24.0/api/).

Appendix A is the [user manual](FYP-MANUAL.md). Appendix B contains the [timed presentation, screenshot checklist, viva answers and individual sign-off tasks](FYP-DEFENSE.md).
