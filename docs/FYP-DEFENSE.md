# Dispatch AI • Defense guide

[Report](FYP-REPORT.md) · [Operating instructions](FYP-MANUAL.md) · [Acceptance cases](TEST_PLAN.md)

## 1. Rehearsal setup

Proposed speaking roles are interchangeable. Use the native Windows setup in the manual, a separate fictional database and separate browser profiles. Prepare customer C, company A bidder T, dispatcher D, linked driver R, owner O and unrelated owner B. Check current membership, active categories, Lahore and Faisalabad, a free 2,500 kg truck and an available driver. Privately authorize Swagger immediately before presenting. Hide tokens and login responses. Prepare a second fictional completed trip and a sanitized screenshot of the matching test in case routing is unavailable. Label all fallbacks as recorded evidence.

## 2. Eleven-minute script

| Time | Presenter and action | Suggested narration |
|---|---|---|
| 00:00–00:40 | Member 1, show architecture | “We will follow one fictional textiles shipment. The customer chooses a carrier. The carrier decides how to deliver it. We will see which information crosses that boundary.” |
| 00:40–01:55 | Member 1, C posts a shipment | “I am sending 2,000.125 kg from Lahore to Faisalabad. I select tomorrow from 09:00 to 12:00 Pakistan time, enter fictional addresses, select our active category and publish. The load now has an ID.” |
| 01:55–03:05 | Member 1, T filters and bids as company A | “Here are the cities and weight available to a bidder. The private street addresses are absent. I offer a deliberately fictional PKR 1.25 for pickup at 09:30 and delivery at 17:30. This amount tests arithmetic only.” |
| 03:05–04:00 | Member 1, C opens comparison and confirms | “I check the carrier, price and timing. Dismissing the dialog changes nothing. Confirming this revision creates a booking. Settlement is direct. We will use this same booking ID in dispatch.” |
| 04:00–05:00 | Member 2, D plans from the booking | “Our dispatcher works inside company A. The trip uses the agreed window. This role can assign a driver but cannot manage the owner’s team. An unrelated company cannot open this trip.” Show a prepared access test. |
| 05:00–06:10 | Member 2, show matching before assignment | “The server first removes incompatible vehicles. A category alone never tells us capacity. Only eligible pairs receive a score. Our truck has 499.875 kg of unused capacity.” Show authorized matching output or explain an empty result and show the labeled test. |
| 06:10–07:00 | Member 2, assign and acknowledge | “I confirm the vehicle and driver. This action reserves resources. A suggestion alone cannot reserve them.” Switch to R's prepared Swagger session and acknowledge the assignment. |
| 07:00–08:15 | Member 2, R records milestones | “We are simulating delivery on fictional records.” Submit pickup_started, picked_up, in_transit and delivered using current timestamps in order. Refresh C's booking. “The customer sees progress without seeing company expenses.” |
| 08:15–09:35 | Member 3, D submits expenses and O reviews | “Missing costs leave profit unknown. I record fictional fuel of PKR 0.30 and tolls of PKR 0.05. The owner reviews both, certifies and closes the trip. PKR 1.25 less 0.35 leaves 0.90. The margin is 72% for this test case.” |
| 09:35–10:25 | Member 3, show report and AI evidence | “The ledger uses recorded expenses. Planning uses assumed costs. The solver compares several options with a greedy baseline. Return matching still needs human review. Synthetic price scores cannot tell us actual Pakistani market accuracy.” |
| 10:25–11:00 | Member 3, show test evidence and close | “One booking connected the marketplace and fleet. We checked concurrency, isolation and financial arithmetic. Device testing, field data and deployment verification remain open. Our next evaluation would compare estimates with permissioned completed trips.” |

If a live step fails, state the failing step, switch to prepared evidence and distinguish the alternate trip ID. Never mark a failed live attempt as passed. Rehearse with a timer and reserve the remaining minute of a 12-minute slot for delays.

## 3. Screenshot checklist

Use fictional records only. Caption each capture with figure number, role, action, expected outcome, build and evidence type (live local, mocked test or recorded demo). Crop credentials, personal contacts, addresses and private document details. These are capture tasks, not completed tests.

- [ ] F01 — Workspace and role switch with fictional company label.
- [ ] F02 — Shipment validation, then published My loads entry.
- [ ] F03 — Bidder feed filters and limited pre-booking detail.
- [ ] F04 — Offer comparison, verification state and confirmation dialog.
- [ ] F05 — Confirmed booking showing direct arrangement.
- [ ] F06 — Planned trip, matching reasons or explicit unavailable state.
- [ ] F07 — Assignment and a sanitized conflict or cross-company denial.
- [ ] F08 — Driver event response beside customer progress, no auth headers.
- [ ] F09 — Pending costs beside final expense breakdown and date-filtered report.
- [ ] F10 — Admin reason and sanitized audit entry, then notification.
- [ ] F11 — Synthetic metrics and solver status with assumptions visible.
- [ ] F12 — Mobile customer and transporter views only when captured on a stated device or emulator.
- [ ] F13 — Test summaries with build ID and failed or unexecuted checks identified.

## 4. Likely viva questions

1. **What links the two business models?** A confirmed company booking provides the source and agreed revenue for a private trip. Internal work can start independently.
2. **Why a modular monolith?** The booking and offer changes share a transaction. The team can deploy one backend and keep domain code separate.
3. **Can one person both ship and transport?** Yes. One account can hold several roles. An active company permission is still required for private work.
4. **What prevents two winners?** Acceptance uses a database transaction and a unique booking per load. A retry key distinguishes a repeated request from a new action.
5. **Can a guessed UUID expose fleet data?** UUIDs identify records. Server permission checks, scoped queries and company-linked database constraints enforce the boundary.
6. **Why store kilograms separately?** Two trucks with the same label can have different registered capacities. Weight must fit the actual vehicle.
7. **Is matching machine learning?** It uses fixed eligibility rules and a weighted score. The optional price estimator is the trained component.
8. **Why does category have a constant score?** Every survivor already matches the required type. That term adds the same amount to every survivor and cannot change their order.
9. **Can greedy selection fail?** One attractive trip could block two compatible trips whose combined profit is higher. CP-SAT considers the combinations.
10. **What does optimal mean?** Only an OPTIMAL solver result proves the best objective within the submitted candidates and assumptions. Real earnings can differ.
11. **Why a chronological split?** A later shipment must not teach the model what it would have known at an earlier quote date. Calibration uses a separate period.
12. **Does R² of 0.968 mean 96.8% accurate?** No. It compares squared error against a mean predictor on synthetic test data. It gives no field accuracy percentage.
13. **What happens when a route is missing?** Required feasibility evidence cannot be invented. The application can display unavailable and still allow other dashboard work.
14. **Why can profit be unknown?** Missing entries may represent unreported costs. Certification distinguishes a complete record from a provisional one.
15. **Does delivery prove payment?** No. Delivery is an operational milestone. Direct settlement occurs outside the application.
16. **What is unverified?** Physical-device operation, hosted deployment, field savings and accuracy on permissioned market data require separate evidence.

## 5. Three-member final checklist

### Member 1 — marketplace and report
- [ ] Add university formatting, approved title, team names, IDs, supervisor and submission date from official records.
- [ ] Check references and figure captions. Capture F01–F05 and rehearse the first four minutes.
- [ ] Prepare C and T, verify company bidding rights, confirm privacy and hand the winning booking ID to Member 2.

### Member 2 — backend and dispatch
- [ ] Verify health, migrations, tenant denial and booking concurrency in the isolated environment.
- [ ] Prepare D, R, company B, the vehicle and driver calendars. Rehearse Swagger privately and capture F06–F08.
- [ ] Confirm route assumptions and the delivery handoff. Clear authorization and secure the backup.

### Member 3 — evaluation, finance and release
- [ ] Prepare O, cost entries, certification and date range. Capture F09–F13 where evidence exists.
- [ ] Check the metrics against the synthetic record. Label mocked responses and pending device checks.
- [ ] Record test results and commit hash. Confirm the demonstration copy contains no secrets or real customer data.

### All three
- [ ] Swap speaking roles once, run the full script against a fresh fictional load and record elapsed time.
- [ ] Review the rendered ERD, links and captions. Package the approved report, slides, manual, evidence and source revision with an offline fallback.
- [ ] Agree on the limitations slide and retain a list of unresolved failures before submission.
