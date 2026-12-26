# Dispatch AI in-app inbox

Migration 0014 delivers new notices within the originating transaction. A rollback removes both the business change and its notices. Existing driver assignment notices are retained. There is no historical replay, external delivery worker, email or push dependency.

## Event routing

| Change | Recipients |
| --- | --- |
| Submitted or revised offer | Shipment customer |
| Accepted, declined or cancelled offer | Independent carrier or submitting company member in the company inbox |
| Booking created or cancellation requested, declined or approved | Customer and independent carrier, or customer and active owners, dispatchers and bid-enabled members of the winning company |
| Company truck and driver assigned or replaced | Assigned driver and fleet staff, released driver gets the existing release notice |
| Assignment cancelled | Affected driver |
| Private trip milestones, delay, issue, delivery | Active owners and dispatchers |
| Shared booking scheduled, pickup, transit, delay and delivery | Customer, plus independent carrier for personal service |
| Company or company vehicle verification | Active company owners |
| Personal vehicle or driver licence result | Vehicle owner or linked driver, plus company owners for licence decisions |

Verification notices follow actual changes to verified or rejected. The admin decision interface remains a separate feature. Reset to pending is silent. Only fixed templates and constrained status names enter messages. No offer amount, customer address, trip note, proof, phone or administrative reason is copied.

The existing notifications table stores user_id, company_id, message, event_id, created_at, updated_at and nullable read_at. The linked outbox event stores event_type. Newly created in-app-only events are delivered immediately. Existing marketplace and assignment outbox records keep their original lifecycle. Later push or email adapters should track delivery separately per channel, event and recipient and recheck permission before sending.

## REST and web

All routes require an authenticated session. Company scope requires active membership. Guessed IDs and revoked memberships yield 404. The API never accepts a recipient ID. Responses use private, no-store. The web bell combines unread counts across authorized scopes, checks counts every minute in visible tabs and refreshes on open. Select Personal or a specific company to read messages. Refresh the list to see recent arrivals.

- GET /api/v1/notifications returns personal notices by default, newest first. Optional company_id, unread=true, limit 1–100 and signed cursor. Default page size is 25.
- GET /api/v1/notifications/unread-count accepts the same optional company_id. Returns unread_count.
- POST /api/v1/notifications/{notification_id}/read requires an Idempotency-Key UUID. The server locks the recipient row, verifies membership, and keeps the original read_at on retries. Null read_at means unread.

## Windows PowerShell

Use the [local database setup](POSTGRESQL.md). Run from the existing checkout with the API stopped for migration. Start a new server only when its port is free.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
& $py -m alembic upgrade head
& $py -m scripts.grant_runtime
& $py -m alembic current
& $py -m scripts.test_auth
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

In a second window run the web checks and Vite. The browser test uses fictional mocked API responses. The backend suite uses an isolated local PostgreSQL database.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\frontend-web'
npm.cmd run build
npm.cmd test -- notifications.spec.js --workers=1
npm.cmd run dev
~~~

Use separate browser profiles for a customer and two eligible carriers. Submit two offers and accept one. Confirm that the winner sees acceptance and booking, the other carrier sees only its own rejection, and neither sees the customer's new-offer notices. Assign a company trip and check the driver's company inbox. Confirm delivery and verify that private notes stay out of the customer inbox. Mark an item read twice and confirm its timestamp and count remain stable. After membership revocation, refresh and verify that old company notice IDs are inaccessible.

If reverting, stop the new application and downgrade only from revision 0014 to 0013. This removes the new functions and triggers while preserving existing notices and outbox history.
