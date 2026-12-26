# Dispatch AI
Software Requirements Specification

Intelligent Freight Load Matching and Profit Optimization

BS Computer Science  •  Final Year Project

## 1 Document control and purpose

This specification defines the first web release for freight transport in Pakistan. A customer selects a transporter through the public marketplace. A company can then dispatch that booking privately. The customer sees agreed service details and progress. The company alone controls its fleet records, costs and profit reports.

### 1.1 Document status

| Item | Baseline |
|---|---|
| Document | SRS 1.0 • Proposed for supervisor review |
| Prepared by | Dispatch AI FYP team |
| Audience | Supervisor, examiners, developers and testers |
| Basis | Project brief, architecture blueprint, repository README, architecture review and prototype workflow |
| Revision 1.0 | Initial web requirements, business rules and verification plan. Approval remains pending. |

### 1.2 Reading guide

Sections 2–3 define scope and working assumptions. Sections 4–7 specify shared services, the marketplace, fleet operations and decision support. Sections 8–10 define business rules, interfaces and quality targets. Sections 11–15 contain stories, use cases, acceptance tests, traceability and risks.

“Shall” identifies a mandatory release requirement. A proposed assumption governs the draft until the project team records a replacement. Each change should identify affected requirements and tests.

## 2 Problem and project scope

### 2.1 Problem statement

A customer needs a way to describe one shipment consistently and compare offers for the same work. A carrier must decide whether it can move that shipment with an available vehicle and driver. A low price may suit the customer while leaving the carrier with a loss after empty travel and other expenses.

Dispatch AI connects these decisions through a booking. Sharing every fleet record would expose commercially sensitive information. The design therefore separates public shipment information from company operations and defines exactly what crosses that boundary.

### 2.2 Objectives and evidence

| ID | Objective and evidence for the FYP demonstration |
|---|---|
| O1 | Complete a shipment request, compare competing offers and produce exactly one booking even under simultaneous acceptance. |
| O2 | Demonstrate independent operations for two companies. Prove through denied requests that neither can read or change the other’s private records. |
| O3 | Assign a suitable truck and driver, prevent conflicts and track the trip through delivery. |
| O4 | Explain recommendations and compare feasible assignments against a repeatable baseline using labelled synthetic cases. |
| O5 | Reconcile estimated and recorded profit and show how direct payment arrangements remain separate from operational status. |

### 2.3 Release boundary

Version 1 includes a responsive web client, a shared API and database, role management, both business models, in-app notifications, route estimates, explainable matching, assignment planning and trip reports.

The current React prototype demonstrates local profiles, listings, offers and booking selection. Its browser storage and single-role profiles cannot establish production identity, tenant isolation or multi-user transaction guarantees. The requirements below describe the intended release.

## 3 Definitions and assumptions

### 3.1 Terms and ownership

A load is a request to move goods. An offer is a carrier’s proposed price in Pakistani rupees (PKR). A booking records one accepted offer. A trip records execution. An assignment reserves one vehicle and one driver for a trip.

A carrier acts as an individual transporter or an authorized representative of one company. A tenant is a company with its own private records. An account may hold multiple roles. Membership determines which company a role applies to.

### 3.2 Proposed answers to unresolved product questions

| ID | Working assumption and consequence |
|---|---|
| A1 | Guests see general information. Signed-in eligible carriers see open listings. Individual carriers maintain a private vehicle profile and may fulfil their own bookings without forming a company. |
| A2 | One load has one pickup, one destination, one booking and one vehicle. City-level locations are searchable. Parties exchange precise addresses privately after acceptance. |
| A3 | Pickup means a calendar date in Asia/Karachi. A dispatcher must enter a start and expected end time before reserving resources. An individual confirms a service window before departure. |
| A4 | A customer budget is optional and indicative. The accepted offer fixes the agreed freight amount. Each carrier has at most one active offer per load. |
| A5 | Companies may also create internal jobs without a marketplace booking. These remain private. Individual carriers do not receive company dashboards. |
| A6 | English is the initial interface language. In-app notices are sufficient. Demo users, vehicle records, costs and routes must be identified as synthetic wherever presented. |
| A7 | Pre-departure cancellation requires agreement by both booking parties. Later disputes are resolved outside the platform and recorded as exceptions. |

These assumptions allow a testable first release. The supervisor and project team can revise them before the affected feature enters development.

## 4 Shared access and administration

### 4.1 Accounts and roles

| ID | Required system behaviour |
|---|---|
| FR01 | The system shall register a unique normalized email, name and password, validate credentials, issue expiring authenticated sessions and allow logout. Invalid credentials shall produce a generic failure. |
| FR02 | The system shall support multiple roles per account and explicit selection of an authorized company. Switching roles or companies shall clear previously displayed private data and recheck access. |
| FR03 | A user shall be able to activate Customer and Transporter functions. A company creator becomes its Fleet Owner. Only an owner may invite or revoke company staff and delegate bidding. Admin access requires a controlled administrative grant. |
| FR04 | The server shall derive the user from authentication and check role, membership, resource ownership and action on every request. A revoked membership shall lose access on the next request. |
| FR05 | Admins shall manage account suspension, vehicle categories and public listing moderation. They shall record reasons for changes. Admin status alone shall grant no fleet access or ability to accept an offer for a customer. |
| FR06 | The system shall notify relevant users of new offers, decisions, cancellation requests, assignments and delivery changes. Users shall see only their notifications and may mark them read. Delivery failures shall be retried without duplicating the business action. |

### 4.2 Role boundaries

Customers control their own shipments. Transporters manage their own offers. Owners control company membership, fleet and financial reporting. Dispatchers manage assigned company operations. Drivers see only their assigned work and their own submissions. Admins maintain platform functions.

A dispatcher who also has Transporter privileges needs an explicit mandate to bid for that company. The server shall reject a company identifier supplied by a client unless the authenticated actor has the required membership and permission.

## 5 Public freight marketplace

### 5.1 Customer requirements

| ID | Required system behaviour |
|---|---|
| FR07 | A customer shall create a draft and publish it with pickup, destination, pickup date, goods type, positive weight in kg and an active required category. The form shall accept notes, optional photos and an optional PKR budget. |
| FR08 | Customers shall view their own drafts, open, expired, cancelled and booked loads. They may edit before bids arrive. After a bid, changed shipment terms require cancellation and a new listing. |
| FR09 | The load owner shall compare active offers by carrier display name, PKR amount, submission time and optional message. The customer shall explicitly confirm the selected carrier and amount. |
| FR10 | On acceptance the server shall recheck ownership, load state, offer state and carrier eligibility, create one booking, snapshot the terms, accept one offer, close competitors and remove the listing from search in one transaction. |

### 5.2 Transporter requirements

| ID | Required system behaviour |
|---|---|
| FR11 | A transporter shall maintain an individual vehicle record or select an authorized company fleet. The server shall filter open listings by eligibility and support pickup, destination, date and category filters with pagination. |
| FR12 | An eligible transporter shall submit, revise or withdraw its own positive PKR offer before closure. The customer shall see the latest version. A stale confirmation shall require a fresh review. |
| FR13 | The carrier shall see its own offer outcomes and confirmed bookings. An individual carrier shall confirm a suitable vehicle and service window, report departure and delivery and flag exceptions. Company bookings shall enter only the winning company’s dispatch queue. |

Eligibility requires an active carrier, a matching vehicle category, sufficient registered capacity and declared pickup availability. An offer does not reserve a vehicle. Dispatch must recheck the full time window.

## 6 Private fleet management

### 6.1 Fleet Owner

| ID | Required system behaviour |
|---|---|
| FR14 | An owner shall manage the company profile, invite named staff, assign roles, remove access and view membership history. The system shall prevent removal of the last active owner. |
| FR15 | Owners shall register, edit and retire vehicles with registration number, configured category, actual registered capacity in kg, current city and availability. They shall maintain drivers, license identifiers, availability and linked accounts. Historical assignments shall survive retirement. |
| FR16 | Owners shall view company-only trip reports by date, vehicle and driver, inspect expense details, approve or reject expenses with reasons and review estimated and actual profit. |

### 6.2 Dispatcher and Driver

| ID | Required system behaviour |
|---|---|
| FR17 | Dispatchers and owners shall create internal jobs or plan a trip from a confirmed company booking. The system shall prevent duplicate trips and importing another carrier’s booking. |
| FR18 | A dispatcher shall review recommendations and reserve one eligible vehicle and driver for a valid time interval. Reassignment before departure shall replace both reservations atomically and notify affected drivers. |
| FR19 | A driver shall view assigned route details, acknowledge the assignment, report pickup, start transit, flag a delay and record delivery with a timestamp. Unauthorized changes and invalid event order shall be rejected. |
| FR20 | Drivers shall submit itemized costs on their own trips. Dispatchers shall record costs, review progress, handle delays and close delivered trips after financial review. Corrections shall retain the original entry and reason. |
| FR21 | The system shall publish only booking progress and relevant exceptions to the customer. Staff identities, vehicle records, schedules, private notes, expenses and margins shall remain within the company. |

A driver may see the vehicle identifier needed for assigned work. Access to the complete fleet roster or other drivers’ trips requires additional permissions.

## 7 Matching and profit optimization

### 7.1 Decision support requirements

| ID | Required system behaviour |
|---|---|
| FR22 | For each job the system shall exclude inactive vehicles, category mismatches, insufficient registered capacity, maintenance periods and assignment conflicts. It shall exclude unavailable or overlapping drivers. Missing required capacity shall block selection. |
| FR23 | The system shall rank eligible combinations, display the reasons and input values, and return a clear no-match result when none qualify. Users may choose another feasible option. No recommendation shall create a reservation without confirmation. |
| FR24 | The system shall obtain route distance and duration estimates, identify the source and time and flag missing data. A dispatcher may supply a labelled manual estimate. Unknown costs or distances shall never silently become zero. |
| FR25 | The planner shall compare combinations of jobs, trucks and drivers within one company and planning window, maximize total estimated profit subject to constraints and disclose unassigned jobs and solver status. |
| FR26 | The system shall show estimated revenue, expense components, recorded costs and profit by trip. Reports shall separate estimates, incomplete records and finalized results. |

### 7.2 Proposed reproducible baseline

For eligible vehicles, rank by 60% capacity utilization plus 40% proximity. Utilization equals load kg divided by registered capacity kg. Proximity equals 1 divided by (1 + empty km / 100). Display the score on a 0–100 scale. Break ties by stable vehicle ID. If distance is missing, show capacity-only rankings for the entire comparison and label the fallback.

The weights and distance scale are design assumptions for evaluation. The batch planner must respect confirmed commitments, service windows and non-overlap. If mandatory jobs cannot all be served, report infeasibility for manual resolution. Optional jobs may remain unassigned. A time-limited feasible result must be labelled accordingly.

Compare against the nearest feasible vehicle using the same synthetic inputs. Record feasibility, unassigned jobs, empty km, runtime and estimated profit. Report observed results without promising improvement or predictive accuracy.

## 8 Business rules and state transitions

### 8.1 Marketplace and booking rules

| ID | Rule |
|---|---|
| BR01 | A load progresses from Draft to Open and then to Booked, Cancelled or Expired. It expires after its pickup date in Pakistan. The API shall enforce expiry even if a scheduled cleanup has not run. |
| BR02 | A customer cannot bid on their own load in any role or on behalf of a company. Rival carriers cannot inspect each other’s offers. Only an active offer on an open load may be accepted. |
| BR03 | Submitted offers become Withdrawn, Accepted, Declined or Expired. Cancelling an open load closes all active offers. One booking per load and one accepted offer per booking are permanent constraints. |
| BR04 | Booking progress follows Confirmed, Scheduled, In transit and Delivered. Before departure either party may request cancellation. A pending request blocks departure. Approval cancels the booking and releases resources. Rejection restores the previous state. Reposting requires a new load. |
| BR05 | Version 1 shall process no online payments. Parties arrange payment directly. Either party may propose an arrangement and the other may confirm or reject it. Track Unarranged, Proposed and Agreed separately from booking status. Rejection returns to Unarranged. Agreed does not certify receipt. |
| BR06 | Only booking parties may see the arrangement and its history. Store actor and timestamp for each transition. Do not collect bank, card or wallet credentials. A delivery or cancellation event cannot imply payment. |

### 8.2 Fleet and financial rules

BR07. A trip moves through Planned, Assigned, Acknowledged, Picked up, In transit, Delivered and Closed. A delay adds an event without skipping a step. Pickup ends pre-departure cancellation. Adjacent time intervals may meet but shall not overlap. An unfinished trip blocks a second departure with the same resources.

BR08. Net trip profit equals agreed freight revenue minus approved expenses. Include fuel, driver cost, tolls, maintenance, handling and empty return where applicable. Count each cost once. Mark missing revenue as unknown. A loss remains negative. An owner must certify expense completeness before closure.

## 9 Architecture and data requirements

### 9.1 System interfaces

The React, Vite and Tailwind web client shall call one versioned FastAPI backend over HTTPS in deployment. The modular monolith shall use one PostgreSQL database, SQLAlchemy mappings and Alembic migrations. A later React Native and Expo client can reuse the same contracts.

Expose JSON resources under /api/v1 for authentication, profiles, loads, offers, bookings, payment arrangements, companies, memberships, vehicles, drivers, assignments, trips, expenses, notifications and recommendations. Use multipart uploads for photos. Return field errors, pagination metadata and stable IDs. Document all operations in OpenAPI.

The backend may use OpenStreetMap road data with OSRM and OR-Tools for optimization. Route queries shall transmit only the locations required for routing. Python scoring can run in-process. Historical ML training with NumPy, Pandas or scikit-learn is deferred until suitable data exists.

### 9.2 Logical records and integrity

| Record group | Required constraints and relationships |
|---|---|
| Identity | Unique normalized email. Unique user and role associations. Membership links a user, company and authorized role. Retain activation and revocation history. |
| Shipment | Customer owns loads and photos. Require distinct normalized endpoints and a positive weight. Offer references one load and carrier. Enforce active-offer uniqueness in the database. |
| Booking | Unique load and selected offer. A composite reference shall ensure the offer belongs to that load. Preserve price, currency, terms and winning carrier. Arrangement history belongs to the booking. |
| Fleet | Company-owned vehicles, drivers, trips, reservations and expenses require company identifiers. Composite foreign keys shall reject cross-company links. Enforce non-overlap transactionally. |
| Measurements | Store timestamps in UTC and pickup dates as local calendar dates. Use kg and km with explicit units and fixed-precision PKR amounts. Reject negative costs and invalid intervals. |

Configurable examples include Shehzore, Mazda, 6 Wheeler, 10 Wheeler, 12 Wheeler, 22 Wheeler and Container. Labels never determine registered capacity.

## 10 Nonfunctional requirements

The following thresholds are proposed acceptance targets for an FYP test environment. They are not measured production results. Record hardware, software, network conditions, data size and test duration with each run.

| ID | Quality target and verification method |
|---|---|
| NF01 | Security. Validate every request on the server. Hash passwords with Argon2id, verify JWT signature and expiry, invalidate logged-out sessions and load secrets from environment variables. Inspect configuration and test invalid, expired and revoked sessions. |
| NF02 | Isolation. Deny all unauthorized list, detail, write, search, file, notification, recommendation and report requests in a two-company test matrix. Tenant scope must apply to caches and background jobs. No private content or record counts may leak. |
| NF03 | Privacy. Accept up to five optional JPEG or PNG photos of at most 5 MB each. Verify decoded content, remove location metadata and authorize each download. Exclude credentials, tokens and private addresses from logs. Test invalid files and direct file access. |
| NF04 | Reliability. Concurrent acceptances and overlapping reservations shall commit at most one conflicting operation. Inject failures before commit and verify no partial state. Retrying the same request identifier shall not duplicate a booking or expense. |
| NF05 | Performance. With 10,000 synthetic loads and 25 concurrent users over five minutes, target a 95th percentile below two seconds for listing searches and three seconds for booking requests. Measure external routing separately. |
| NF06 | Usability. Complete posting, offering and dispatch by keyboard with visible focus, labelled controls and field errors. Verify at widths of 360, 768 and 1366 pixels in current Edge and Chrome without page-wide horizontal scrolling. |
| NF07 | Recovery. Back up database and associated private files daily in the test deployment. Demonstrate restoration within four hours and loss of no more than 24 hours of test changes. Verify relationships and access controls after restore. |
| NF08 | Maintainability. A clean environment shall apply all migrations and run automated domain, API and browser tests from documented commands. Audit role changes, offers, bookings, assignments and cost decisions with actor, time, target and result. |

## 11 User stories and acceptance criteria

Each story pairs a user goal with an observable result. The acceptance tests in section 13 include negative cases and transaction failures.

| Story | User goal and acceptance condition |
|---|---|
| US01 | As a customer, I want to publish freight without a photo so that I can request offers quickly. Given valid mandatory fields, publishing without optional data creates one open listing and shows it to eligible carriers. |
| US02 | As a customer, I want to compare prices before committing. Given two current offers, selecting and confirming either one shows its exact amount on one booking and closes the other offer. |
| US03 | As a transporter, I want jobs my vehicle can carry. Given two vehicles of the same category with different capacities, only the one meeting the requested weight qualifies. A direct invalid bid is rejected. |
| US04 | As a transporter, I want a record of the direct payment agreement. When the customer confirms my proposal, both parties see Agreed. No money moves and delivery status stays unchanged. |
| US05 | As a fleet owner, I want private operating reports. When I open my company dashboard, all totals reflect only that company. Another company cannot retrieve the report by its identifier. |
| US06 | As a dispatcher, I want feasible assignments and reasons for each suggestion. When a truck becomes unavailable after ranking, confirmation fails safely and refreshes the alternatives. |
| US07 | As a driver, I want to report progress and costs for assigned work. When I submit a toll expense, it awaits review and affects the final total only after approval. |
| US08 | As an admin, I want to retire a category without losing history. It disappears from new selections while existing booking snapshots remain readable. I cannot inspect company margins. |
| US09 | As a person with two roles, I want to switch workspaces safely. When I leave one company view, its records disappear and the next request uses the newly authorized context. |

## 12 Use case specifications

### 12.1 UC01 Publish and quote

Actors are the customer and eligible carriers. The customer is authenticated and has freight to move.

1. The customer enters shipment details and previews the listing.
2. The server validates fields and optional photos, then publishes the load.
3. An eligible carrier filters results, inspects details and submits an offer.
4. The customer receives a notice and can compare active offers.

If validation fails, retain the draft and show field errors. If eligibility changes, reject the quote. Success leaves an open load with a private offer and no reservation.

### 12.2 UC02 Accept and arrange payment

The customer opens a current offer on their own open load. The server displays the latest price and carrier. On confirmation it locks and rechecks the records, commits the booking and queues notices. The carrier proposes a direct arrangement and the customer records agreement.

A competing acceptance returns the existing outcome or a conflict. A revised offer requires reconfirmation. Failure to agree on payment leaves the booking unchanged. Success produces one booking with a separate arrangement history.

### 12.3 UC03 Dispatch and deliver

A dispatcher selects a confirmed company booking or creates an internal job. They set the window, review matches and commit one truck and driver. The driver acknowledges the assignment, confirms pickup, starts transit and reports delivery. The server synchronizes customer-visible progress only for a linked booking.

If there is no feasible pair, retain the unassigned job. If a resource changes, reject the reservation and recompute. A delay requires review of affected future assignments. Success leaves a delivered trip awaiting cost review.

### 12.4 UC04 Reconcile and close

The driver submits costs. The dispatcher checks completeness and the owner approves or rejects entries. The owner certifies the final set and the dispatcher closes the delivered trip. The report displays agreed revenue, approved expenses, profit and variance from estimate.

Pending entries prevent closure. Missing revenue blocks final profit. Corrections after closure require an owner-authorized reopening with an audit reason and a recalculated report.

## 13 Acceptance test plan

Use synthetic identities, two independent companies, one dual-role user and separately authenticated sessions. Reset the database between cases. Exercise both UI actions and direct API calls. These scenarios define expected outcomes for the target system.

| ID | Test stimulus and required result |
|---|---|
| AT01 | Register twice with case variants of one email. Only one account persists. Test password failure, logout, suspension, role switching and revoked membership. Privileged requests fail after revocation. |
| AT02 | Publish with valid fields and no optional data. Search by each filter. Repeat with equal cities, a past date, zero kg, an inactive category and a disguised executable. Invalid requests create no listing or accessible file. |
| AT03 | Use a synthetic 4,000 kg load and same-category vehicles rated 3,000 and 5,000 kg. Only the latter qualifies. Try a self-bid, a duplicate bid and access to rival prices. All fail. Revise, withdraw and test expiry at local midnight. |
| AT04 | Race two valid acceptances, repeat the winning request and simulate failure before commit. Require one booking in the race and no partial records on rollback. Reject acceptance of a revised offer with stale terms. |
| AT05 | Propose, reject and confirm direct arrangements. Verify no payment request goes to a provider. Test rejected and approved cancellation requests, resource release and denial after pickup. |
| AT06 | Try company B identifiers while signed into A across lists, detail pages, writes, files, staff, reports, plans and notices. Expect denial or an empty authorized result. Repeat as platform admin without membership. |
| AT07 | Schedule simultaneous overlapping reservations for the same driver and then the same truck. Only one succeeds per race. Test adjacency, reassignment and a wrong driver attempting delivery. |
| AT08 | Test an impossible match, missing route, route timeout and a small feasible batch. Enumerate assignments by hand for the small case. Require feasible recommendations, honest solver status and agreement with the best total if labelled optimal. |
| AT09 | With synthetic revenue of 100 units, approved costs of 120 and a rejected cost of 5, require a loss of 20. Verify pending costs block closure, edits retain history and missing revenue remains unknown. |

## 14 Traceability and release gates

### 14.1 End to end verification

AT10. Run one individual booking and one company booking from publication to delivery. Also dispatch an internal job. Only the winning company receives its booking. The customer sees progress without private costs. The internal job never appears in search. Disable a category and verify history survives.

AT11. Run the quality checks in section 10. Capture response percentiles, migration output, accessibility observations, recovery evidence, notification retry results and sanitized logs. Record the build, fixture version, expected and observed outcomes and unresolved defects.

### 14.2 Requirements coverage

| Objective | Requirements and rules | Stories and cases | Tests |
|---|---|---|---|
| O1 Marketplace | FR01–03, FR06–13, BR01–04 | US01–03, UC01–02 | AT01–05, AT10 |
| O2 Isolation | FR04–06, FR14–16, FR21 | US05, US08–09, UC03 | AT01, AT06, AT10 |
| O3 Dispatch | FR13–15, FR17–21, BR07 | US06–07, UC03 | AT06–08, AT10 |
| O4 Planning | FR22–25 | US03, US06, UC03 | AT03, AT07–08 |
| O5 Finance | FR16, FR20, FR26, BR05–06, BR08 | US04–05, US07, UC02, UC04 | AT05, AT09–10 |
| All objectives | NF01–08 | All roles | AT01–11 |

### 14.3 Release decision

The team shall demonstrate both business models against the same API and database. Record each acceptance result as passed, failed or blocked. Resolve all failed mandatory checks and rerun affected tests before recommending release. The supervisor reviews the scope, demonstration and recorded evidence. A browser-only prototype test cannot establish server or database compliance.

## 15 Risks and exclusions

### 15.1 Risk register

| Risk and impact | Mitigation and responsible function |
|---|---|
| R1 Private records exposed across tenants • Critical | Backend team enforces membership, scoped queries and composite keys. Testers repeat the isolation matrix after every access change. |
| R2 Double booking or dispatch • High | Backend team uses transactions, unique constraints and reservation checks. Exercise simultaneous requests against PostgreSQL. |
| R3 Incorrect vehicle or cost data • High | Fleet owner verifies registered capacity and expense inputs. Block missing capacity and flag incomplete profit reports. |
| R4 Limited data and misleading recommendations • High | AI team labels synthetic inputs, publishes assumptions and compares against a baseline. Require human confirmation. |
| R5 Route provider unavailable • Medium | Integration team marks estimates unavailable and permits identified manual inputs. Preserve posting and booking during outages. |
| R6 Payment misunderstanding • High | Product team separates agreement from receipt and states that the parties handle payment directly. Keep an arrangement history. |
| R7 FYP schedule pressure • Medium | Deliver the marketplace first, then private dispatch and decision support. Defer extensions before reducing integrity or isolation tests. |

### 15.2 Outside version 1

Online payment collection, bank integrations, wallets, escrow, automated refunds, settlement verification and dispute adjudication are excluded. The platform records arrangements only.

Native mobile apps, live GPS, continuous telematics, multi-stop consolidation, split loads, cross-company fleet pooling, automated legal verification and autonomous dispatch are excluded. Price prediction, demand forecasting and return-load prediction require a later data and evaluation plan.

### 15.3 Review procedure

The project team should review assumptions A1–A7 and the proposed performance targets with the supervisor. Record accepted changes in the revision history and update linked cases and tests. No external tariff, statutory rule or model accuracy is assumed.
