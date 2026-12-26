# Administrative review

Open Workspace with an existing admin account. The web client shows five sections under Admin. The server uses the current account and role grants for every request. The database rechecks the active admin role in its protected functions. Registration and verification cannot grant admin access. The tests create temporary reviewers only in the isolated test database.

## Review boundaries

- User and company verification covers independent transporter profiles and companies submitted by their owners. My profile → Verification requests and shipment reports provides the request and status history. Cases store the submitted display name and statement. Approval records a transporter decision against the submitted name or updates company verification to verified. Rejection records rejected. A changed name cannot be approved against the earlier snapshot. Reject the stale request and submit a fresh one. No contact lookup or password fields are exposed.
- Document review covers ready personal vehicle, company vehicle and driver uploads. Reviewers see the document type, MIME type, byte count and expiry when present. Decisions concern metadata only. They do not certify authenticity, change upload readiness, reveal storage keys or open the file. Reviewed items that are later retired leave the list. Their decisions remain in the audit history.
- Complaints cover open public shipment IDs. A signed-in user can report another user's listing once while a report is pending. Reviewers can substantiate or reject a report, then follow the listing link to make a separate moderation decision. The report author sees their own status. Internal reasons are withheld. Free-text statements are shown to reviewers as submitted. Do not submit credentials, contact details, private addresses, financial information or identification numbers.
- Load moderation lists open, unexpired public shipments by category, weight and pickup date. A reason and confirmation are required to remove one. Removal locks the shipment, refuses existing bookings, cancels active offers and notifies the customer. Existing cancellation notices go to affected bidders. Admins cannot remove their own loads.
- The audit screen shows successful review and removal actions only. Actor UUID, timestamp, action, target type and ID, and reason are written to the append-only audit table in the same transaction as the decision. Routine reads and rejected requests are not decision entries. This view excludes private fleet and authentication logs.

A reviewer cannot adjudicate their own submission, a report against their own load, their personal document or a review for a company where they are an active member. UI visibility is only a convenience. The database runtime role receives no direct access to the case table or internal document view.

## API

All paths use /api/v1. Send a bearer token. POST requests require an Idempotency-Key UUID. Reuse the same key and body for a network retry. The existing idempotency window is 24 hours. Unauthorized requests return 401, missing admin role or conflicts of interest return 403, inaccessible subjects return 404, conflicting or completed decisions return 409 and invalid fields return 422.

| Method and path | Purpose |
| --- | --- |
| POST /verifications | Submit subject_type transporter or company with statement. Include company_id only for company requests. |
| GET /verifications | My verification submissions |
| POST /reports | Submit load_id and statement |
| GET /reports | My reports |
| GET /admin/{queue} | List verifications, documents or reports |
| GET /admin/{queue}/{case_id} | Inspect a review |
| POST /admin/{queue}/{case_id}/decision | Submit decision approved or rejected and reason |
| GET /admin/loads | Filter open listings by goods_category or id |
| POST /admin/loads/{load_id}/moderation | Remove an open listing with reason |
| GET /admin/audit-logs | Filter by actor_id, target_id or action admin.approved, admin.rejected or admin.removed |

Use single-line reasons and statements of 3–500 characters. Queue filters include subject_type and status pending, approved or rejected. All lists accept limit from 1 to 100 and signed cursor. Cursors are bound to the caller, resource and filters. The admin UI requests 15 rows at a time.

## Windows PowerShell

Start the existing local [PostgreSQL cluster](POSTGRESQL.md). Use the configured virtual environment. Do not start duplicate servers on occupied ports.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
& $py -m alembic upgrade head
& $py -m scripts.grant_runtime
& $py -m alembic current
& $py -m scripts.test_auth
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

In another terminal run the frontend checks and start Vite.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd run build
npm.cmd test -- admin.spec.js auth.spec.js --workers=1
npm.cmd run dev
~~~

## Manual checks

1. With fictional test records, submit an identity statement from a transporter profile. In another browser profile use an existing admin to open the pending queue. Verify that confirmation is disabled until a reason is entered.
2. Approve once, filter by approved, and compare the case ID with the audit target and applicant status. Try a second decision with a new key and expect 409.
3. Review document metadata. Verify that no file link, licence number, personal phone or internal storage field appears.
4. Report a public load, approve the complaint and confirm the listing stays open until separately removed. Verify an already booked shipment remains unchanged.
5. Visit /dashboard/admin/personal/verifications as a customer. Confirm the unavailable screen. Check that GET /api/v1/admin/audit-logs returns 403 with a valid non-admin token.

Migration 0015 adds review_cases and protected functions. A downgrade to 0014 refuses to drop a populated review table. Preserve its history and plan a forward migration if a rollback is needed.
