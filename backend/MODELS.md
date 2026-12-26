# Database models and fictional data

## Files under backend

Each table has its own file under [app/models](app/models/). The file name matches the table plus .py except vehicle_categories, which uses vehicle_category.py. The package initializer registers all mappings and common.py shares UUIDs, timestamps, PKR amounts and scheduling ranges.

| Area | Tables |
| --- | --- |
| Accounts and companies | users, user_roles, sessions, companies, company_members, carriers |
| Catalog and assets | locations, vehicle_categories, personal_vehicles, vehicles, drivers, personal_vehicle_documents, vehicle_documents, driver_documents, resource_blocks |
| Marketplace | loads, load_images, offers, bookings, booking_events, personal_services, reviews |
| Private operations | internal_jobs, trips, assignments, trip_events, expenses, planning_runs, ai_recommendations |
| Delivery and history | outbox_events, notifications, audit_logs, idempotency_keys |

- [Revision 0002](migrations/versions/0002_dispatch_schema.py) runs frozen [tables and indexes](migrations/sql/0002_tables.sql) and [policies and triggers](migrations/sql/0002_policies.sql) after 0001. Keep these files together. Use new migrations for future changes.
- [Tenant sessions](app/database/tenant.py) scope reads to one actor and company. [Administrative connections](scripts/database.py) are for [grants](scripts/grant_runtime.py), [seeding](scripts/seed_demo.py) and controlled tests.
- [Model tests](tests/test_models.py) cover metadata, relationships, constraints, role history and runtime isolation. The [PostgreSQL guide](POSTGRESQL.md) covers installation, separate credentials and startup.

## Design decisions

UUID primary keys follow revision 0001. PostgreSQL generates random IDs for normal rows. They avoid exposing sequence numbers and can be generated independently across clients. Fixtures use repeatable UUIDv5 values so tests can deliberately guess IDs. Access checks apply regardless of ID shape.

A single user can hold customer and transporter grants. Company membership flags define local responsibilities. PostgreSQL CHECK constraints restrict status strings and partial unique indexes preserve history. The reference SQL made role grants immutable even when revoking them. Revision 0002 permits one transition from an unrevoked grant to a revoked grant, preserving identity and grant history. Filter on revoked_at IS NULL for active grants.

Use registered capacity_kg for each vehicle. Booking payment fields record direct arrangements only. Compound foreign keys prevent links such as a company A expense attached to a company B trip. Set all key columns explicitly for composite references. Those relationships and reverse collections are read-only ORM views.

## Trust boundary

Run the API with the restricted DATABASE_URL login. Never expose SQL access or use the migration owner for web requests. The owner has administrative policies across companies. The grant command assumes a dedicated login with no previous broad grants. It grants selected reads and, from revision 0003 onward, execution of [authentication functions](AUTH.md).

For a private request, pass the authenticated user UUID and requested company UUID to company_session. Obtain the actor from verified server state. The helper sets transaction-local PostgreSQL settings, checks active membership and uses a fresh ORM session. Finish all queries in that context. Do not reuse loaded objects across requests. Database policies filter rows even for direct primary-key queries. Drivers cannot browse fleet rosters. Cost access is owner-only under the current policies.

Custom PostgreSQL settings can be set by a database client. The API must authenticate callers, authorize each action, and prevent arbitrary SQL. Revision 0005 adds [scoped fleet writes and private documents](FLEET.md). Revision 0006 adds [customer shipments and carrier search](LOADS.md). Revision 0007 adds [offer commands](OFFERS.md). Revision 0008 adds [booking party access](BOOKINGS.md). Revision 0009 adds [trip commands and driver-specific reads](TRIPS.md). Revision 0010 adds [the expense ledger](EXPENSES.md). Never grant blanket table access.

## Run on Windows

Use a local development database only. Follow [setup](POSTGRESQL.md) first. Do not run the reference schema SQL against an Alembic database.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $python -m alembic current
& $python -m alembic check
if ($LASTEXITCODE) { throw 'Review schema drift' }
& $python -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Grant failed' }
& $python -m scripts.seed_demo --fictional
if ($LASTEXITCODE) { throw 'Seed failed' }
$env:DISPATCH_TEST_SEEDED = '1'
try {
    & $python -m unittest discover -s tests -v
    if ($LASTEXITCODE) { throw 'Test failure' }
} finally {
    Remove-Item Env:DISPATCH_TEST_SEEDED
}
~~~

Expect 0010 (head), no pending upgrade operations and 19 passing tests plus skipped scratch-only authentication, onboarding, fleet, load, offer, booking and dispatch tests. Without the test flag the six fixture tests also skip. See [the full isolated test command](AUTH.md). Test changes roll back on session close.

All samples are fictional. Seven users have disabled password markers. Two companies each have two drivers and two Mazda vehicles with different synthetic capacities, a planned internal trip and a pending expense. Two open loads each have two invented quotes. No amount represents a market rate. The command refuses non-local hosts and existing unrelated account datasets. It skips insertion when the demo customer exists and does not repair edited fixtures or refresh dates.

Only rehearse rollback on a disposable copy with empty 0002 tables. Before seeding, run these commands from the same folder with both connections pointing to that copy.

~~~powershell
& $python -m alembic downgrade 0001
if ($LASTEXITCODE) { throw 'Stop and inspect rollback guard' }
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Upgrade failed' }
& $python -m scripts.grant_runtime
~~~

Downgrade locks all 31 added tables and refuses removal if any contain data. It preserves the original category table and the shared btree_gist extension. Use a forward correction for populated databases.
