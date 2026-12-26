# Smart Load Matching v1

See [return load matching](../backend/RETURNS.md) for the dispatcher review workflow.

See [optional freight pricing](pricing/README.md) for the synthetic experiment and retraining instructions.

For multiple planned trips see [Fleet profit optimization](optimization/README.md).

This deterministic heuristic has no trained parameters or accuracy claim. It ranks up to 20 vehicle and driver pairs for a single planned private company trip. It supports internal jobs and confirmed marketplace bookings won by the company. Personal carriers use the separate marketplace eligibility flow. No payment, assignment or reservation is created.

## Eligibility before scoring

1. FastAPI authenticates the bearer session and checks active company owner or dispatcher authority. The client supplies a trip UUID only. The company, trip, source and resources must agree. Driver, customer and admin roles alone confer no access. The [database projection](../backend/migrations/sql/0012_matching.sql) checks active principals, staff membership, carrier, source, category, cities, pickup date or booked window, and pending cancellation in one statement. Only necessary fields reach the engine.
2. Reject deleted, inactive, unavailable and maintenance resources, rejected verification or licence, inactive driver accounts and missing driver membership. Pending verification is allowed consistently with [dispatch](../backend/TRIPS.md). Reject any working assignment conservatively. Exclude overlapping reserved or acknowledged assignments and active blocks for either resource. Intervals are half-open. The vehicle must cover every service date in Asia/Karachi, including the approach.
3. Require positive registered kilograms at least equal to the load weight, and exact active category ID. No capacity is inferred from labels. Drivers are required for every company dispatch. A trip must start in the future and allow enough time for the configured directed loaded journey. For a truck in another city also require a directed approach duration. Both resources must be ready by scheduled pickup minus approach duration. Readiness is the latest of the database check time, vehicle availability start and preceding block or assignment ends.
4. Only surviving pairs receive scores. The result is a snapshot at checked_at. Refresh immediately before dispatch. The assignment command still independently checks the database and reserves resources transactionally. Concurrent changes can invalidate a suggestion.

## Normalization

| Feature | Weight | Value in [0,1] |
| --- | ---: | --- |
| Capacity compatibility | 0.30 | Load kg divided by registered capacity kg, favoring less unused space |
| Pickup distance | 0.25 | 100 / (100 + empty km), with 100 km the heuristic half-score point |
| Route compatibility | 0.20 | Loaded minutes / (loaded minutes + approach minutes), favoring a smaller empty share |
| Type fit | 0.15 | 1 for exact matches. Other types fail eligibility |
| Availability | 0.10 | Minimum of 1 and minutes of readiness slack before departure divided by 120 |

Score = 100 × weighted sum, rounded to six decimal places. Equal scores sort by ascending vehicle UUID then driver UUID. Rank starts at 1. The 100 km and 120 minute scales are design choices. A fictional example with features 0.8, 0.5, 0.5, 1, 0.5 scores 66.5 points. Scores compare eligible pairs on this snapshot. They do not estimate success probabilities.

**Missing data.** Unknown load, capacity, category, driver or required duration cannot qualify. Inactive or coordinate-only stops currently have no catalog route and yield no match. Same-city staging assumes zero intercity approach at city resolution. Even same-city loaded travel requires an explicit duration. If a feasible approach has duration but no distance, every feasible pair uses capacity_only with score 100 × utilization. Missing proximity stays null. This uniform fallback follows the [API reference](../docs/api/v1/ENDPOINTS.md). Other reported features are informational in that case. An empty list includes general exclusion reasons without unpublished resource identifiers.

**Limits.** MATCHING_ROUTES is a trusted server-side JSON list of directed city UUID pairs with positive integer minutes and optional positive km. Provide operational estimates including any buffers, and restart after updating. No reverse route is inferred. Empty by default. [Optional OSRM estimates](../backend/ROUTING.md) can supply missing lanes for geocoded cities. No live traffic, verified truck restrictions, driver GPS or repositioning forecast is available. Dispatchers should verify current vehicle city and that drivers can start at the truck. The heuristic assumes the recorded vehicle city remains correct at readiness. Future arrival locations and subsequent jobs are not optimized. Assignment calendars reserve the planned trip interval only. Ranking examines feasible combinations and keeps a bounded top 20.

## Windows PowerShell

Use [database setup](../backend/POSTGRESQL.md) and [auth setup](../backend/AUTH.md) first. Keep ai-engine beside backend when deploying. No extra Python packages are required. From the configured development machine run the following.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
& $py -m unittest discover -s tests -p test_matching.py -v
& $py -m scripts.test_auth
if ($LASTEXITCODE) { throw 'Inspect isolated integration test failures' }
& $py -m alembic upgrade head
if ($LASTEXITCODE) { throw 'Migration failed' }
& $py -m scripts.grant_runtime
& $py -m alembic current
& $py -m alembic check
~~~

Revision 0012 adds only a restricted function. To roll back from 0012, first stop the new API and restore the previous backend version after running the current migration tooling with `& $py -m alembic downgrade 0011`. This drops the function without changing dispatch records.

### Isolated fictional demonstration

Use a test database containing the existing fictional city catalog. These deliberately synthetic times and distances are not road estimates. Use an alternate API port so the normal development server retains its own settings. This configuration applies only to the current PowerShell process.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
$a = & $py -c "from scripts.seed_demo import demo_id; print(demo_id('Lahore'))"
$b = & $py -c "from scripts.seed_demo import demo_id; print(demo_id('Faisalabad'))"
$env:MATCHING_ROUTES = ConvertTo-Json -Compress -InputObject @(
    @{origin=$a; destination=$b; minutes=120; km=99}
    @{origin=$b; destination=$a; minutes=135; km=101}
)
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8012
~~~

In a second terminal, use a fictional active owner or dispatcher and a future planned trip between those cities from the [fleet guide](../frontend-web/FLEET.md). Provide an available compatible vehicle and active driver. Test accounts created by the integration suite are disposable. Locked demo identities cannot log in.

~~~powershell
$base = 'http://127.0.0.1:8012/api/v1'
$login = Get-Credential -Message 'Fictional owner or dispatcher email and password'
$body = @{email=$login.UserName;password=$login.GetNetworkCredential().Password} | ConvertTo-Json
$session = Invoke-RestMethod -Method Post -Uri "$base/auth/login" -ContentType 'application/json' -Body $body
$headers = @{Authorization="Bearer $($session.access_token)"}
(Invoke-RestMethod "$base/companies" -Headers $headers).items | Select-Object id,name
$company = [guid](Read-Host 'Company UUID')
(Invoke-RestMethod "$base/companies/$company/trips?status=planned" -Headers $headers).items
$trip = [guid](Read-Host 'Planned trip UUID')
$headers['Idempotency-Key'] = [guid]::NewGuid().ToString()
$result = Invoke-RestMethod -Method Post -Uri "$base/companies/$company/ai/matching" -Headers $headers -ContentType 'application/json' -Body (@{trip_id=$trip} | ConvertTo-Json)
$result | ConvertTo-Json -Depth 8
~~~

This POST requires a UUID request key for contract compatibility. It is a read-only calculation and always recomputes current availability, including on retries. Expect 200 with candidates or exclusions, 401 for invalid authentication, 403 for the wrong member role, 404 for inaccessible companies or trips, 409 for a changed plan or blocked source and 422 for invalid input.

## Implementation map

- [Engine](matching/engine.py) and [package](matching/__init__.py) contain the typed inputs, hard checks, features, ranking and explanations.
- [Package bridge](../backend/app/ai/__init__.py), [endpoint](../backend/app/ai/router.py), [API registration](../backend/app/api/v1/router.py) and [configuration](../backend/app/core/config.py) integrate matching into FastAPI.
- [Migration](../backend/migrations/versions/0012_matching.py) installs the scoped SQL projection. [Unit tests](../backend/tests/test_matching.py) and [integration tests](../backend/tests/test_matching_api.py) cover behavior. See [OpenAPI](../docs/api/v1/openapi.json) for the contract.
