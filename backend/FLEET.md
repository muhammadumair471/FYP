# Fleet API and private documents

## Private truck specifications

Migration 0018 adds body_type (1–60 characters) and cargo_length_ft (positive decimal feet, up to two fractional digits and below 1000) to personal and company vehicles. Both fields may be omitted for older clients and existing records. Send a value to add or correct it. Changes return verification to pending. Neither field changes the vehicle category or the registered maximum payload in capacity_kg. Length is descriptive and does not automatically verify whether goods fit.

## Windows development setup

Follow [PostgreSQL](POSTGRESQL.md), [authentication](AUTH.md) and [onboarding](ONBOARDING.md) setup first. Use the existing ignored credentials. Stop the previous Uvicorn instance before starting another on the same port.

~~~powershell
Set-Location -LiteralPath 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Install failed' }
& $python -m pip check
if ($LASTEXITCODE) { throw 'Dependency conflict' }
& $python -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Check the isolated test results' }
& $python -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Review migration failure before continuing' }
& $python -m scripts.grant_runtime
if ($LASTEXITCODE) { throw 'Grant failed' }
& $python -m alembic current
& $python -m alembic check
if ($LASTEXITCODE) { throw 'Review schema drift' }
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

The integration runner uses a local scratch database and fictional records. Revision 0005 adds one personal document table, columns on existing records, normalized unique indexes, row policies and assignment checks. Review existing registrations and licence numbers for same-owner collisions before migration. Conflicts abort the migration. Never delete legitimate records to resolve them. The downgrade guards stored documents and verification decisions. Restore a tested backup or use a forward correction for production data.

## Endpoints

All routes use /api/v1, an authenticated bearer token and a UUID Idempotency-Key on writes. Reuse the key only for an identical retry within 24 hours. A capacity check is read-only. See [Swagger](http://127.0.0.1:8000/docs) for exact schemas.

| Collection | Access |
| --- | --- |
| /vehicle-categories and /locations | Signed-in catalog reads. Locations support city and province filters. |
| /companies/{company_id}/vehicles | Owner writes. Owners and dispatchers read. |
| /companies/{company_id}/drivers | Owner writes. Owners and dispatchers read. |
| /users/me/vehicles | Personal transporter with an active personal carrier. |

For each asset collection use GET and POST on the collection, then GET, PATCH and DELETE on /{id}. DELETE retires the asset. Drivers require an active driver membership. The associated account supplies display_name, email and phone through profile management. Owners see contact details. Dispatcher responses omit contacts and private document IDs. No API returns licence numbers. A revoked driver's effective availability is suspended. Retirement removes driver authority while preserving other roles. Driver account IDs stay unique per company even after retirement.

Use limit from 1 to 100 and next_cursor as cursor. Cursors expire after 15 minutes. Filter vehicles by category_id, city_id, status and inclusive min_capacity_kg. Driver filtering uses status. Active reservation or block conflicts return 409. Inaccessible tenants return 404 and insufficient member permissions return 403.

For vehicles supply a registered positive capacity_kg with at most three decimals. The date window includes available_from and excludes available_until. Current location is a catalog city_id. Registration and licence identifiers use uppercase ASCII letters, numbers, spaces and hyphens. Uniqueness ignores case, spaces and hyphens within a company or personal account among live records. Vehicle categories have no capacity default. An owner cannot set verification_status or license_status. Both begin pending. A supporting image marked ready is not an approval.

POST /{vehicle_id}/capacity-check under either vehicle collection accepts weight_kg and rejects nonpositive or excessive weights with 422. Exact equality passes. This operation only tests weight. PostgreSQL also checks active company assignments against the internal job or booked load, and personal services against the booked load. Committed payload changes and capacity changes while assigned are restricted.

## Private uploads

Append /{id}/documents to any asset collection for GET metadata and POST multipart form-data with one file field. GET /{id}/documents/{document_id} downloads the authorized image. DELETE on the same path retires metadata and removes active binary content. Company owners and the corresponding personal vehicle owner can manage their files. Documents have an opaque ID, kind, MIME type, byte size, status and optional expiry. Current uploads use supporting_document with no expiry.

The API accepts single-frame PNG and JPEG images up to 5,000,000 bytes and 12 million pixels. It limits multipart overhead, checks declared type against decoded format, applies orientation and re-encodes pixels without original metadata. Oversize uploads return 413. Invalid formats return 415. Original filenames are discarded. Binary data is stored in deferred PostgreSQL bytea columns under the same transaction and row policies as metadata. Service responses omit object keys and paths. Downloads use attachment, no-store and nosniff. For deployment restrict database and backup access, set retention policies, add proxy limits and malware scanning. Reassess object storage as data volume grows.

## Example PowerShell calls

Use the authenticated $owner headers, $path company path and Invoke-DispatchDemoWrite helper from [onboarding](ONBOARDING.md). Use an active driver membership for the driver example. The examples below create fictional records. Replace demo identifiers on repeated runs.

~~~powershell
$category = (Invoke-RestMethod "$base/vehicle-categories" -Headers $owner).items[0]
$city = (Invoke-RestMethod "$base/locations" -Headers $owner).items[0]
$truck = Invoke-DispatchDemoWrite $owner Post "$path/vehicles" @{
    registration = 'FICTIONAL-101'
    category_id = $category.id
    capacity_kg = '3200.000'
    city_id = $city.id
    available_from = '2032-03-10'
    available_until = '2032-04-10'
}
Invoke-DispatchDemoWrite $owner Post "$path/vehicles/$($truck.id)/capacity-check" @{weight_kg='3200.000'}
$members = (Invoke-RestMethod "$base$path/members?role=driver&status=active" -Headers $owner).items
if ($members.Count -gt 0) {
    Invoke-DispatchDemoWrite $owner Post "$path/drivers" @{user_id=$members[0].user_id;license_number='FICTIONAL-301'}
}
~~~

## File map

[Router](app/fleet/router.py), [schemas](app/fleet/schemas.py), [service](app/fleet/service.py) and [storage](app/fleet/storage.py) implement the API. [Models](app/models/) map both vehicle types, drivers and three document types. [Alembic revision](migrations/versions/0005_fleet.py) and [SQL](migrations/sql/0005_fleet.sql) install constraints and policies. [Runtime grants](scripts/grant_runtime.py) enable scoped operations. [Fleet tests](tests/test_fleet.py) use [shared test accounts](tests/account_case.py).
