# Road estimates for Dispatch AI

The FastAPI application uses the [OSRM Route service](https://project-osrm.org/docs/v5.24.0/api/#route-service) with roads from OpenStreetMap. Use a trusted deployment with coverage for the requested area. No public demo host is selected. The service does not geocode free text, check freight restrictions or predict live traffic. Display results as estimates with provider, time and [OpenStreetMap attribution](https://www.openstreetmap.org/copyright).

## Windows setup

Use the existing backend database and authentication settings. No migration is required. Run these commands in PowerShell when starting a new API process. If the API already runs on port 8000, stop that instance before restarting with changed settings.

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
# Enable only if you have a local OSRM server with the appropriate road data.
# $env:OSRM_BASE_URL = 'http://127.0.0.1:5000'
# $env:OSRM_MATCHING_ENABLED = 'true'
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

For persistence use the corresponding keys from [.env.example](.env.example) in your ignored backend .env. The base URL may have a deployment prefix. Omit /route/v1, credentials, query and fragment. OSRM_PROFILE defaults to driving. Confirm the deployed routing graph is suitable before enabling fleet matching. Use HTTPS off the local machine. Only coordinates and routing options go to OSRM. No bearer token, customer address, load or fleet identifier is forwarded. Disable URL logging in HTTP clients, proxies and OSRM when handling private points.

## Example in a second PowerShell terminal

Use an existing account. The coordinates below are synthetic inputs. Without configuration expect unavailable and provider_not_configured.

```powershell
$api = 'http://127.0.0.1:8000/api/v1'
$cred = Get-Credential -Message 'Dispatch AI email and password'
$login = @{email=$cred.UserName;password=$cred.GetNetworkCredential().Password} | ConvertTo-Json
$session = Invoke-RestMethod "$api/auth/login" -Method Post -ContentType 'application/json' -Body $login
$headers = @{Authorization="Bearer $($session.access_token)"}
$body = @{
  origin = @{lat=31.5;lon=74.3}
  destination = @{lat=31.4;lon=73.1}
  geometry = $true
} | ConvertTo-Json -Depth 4
Invoke-RestMethod "$api/routes/estimate" -Method Post -Headers $headers -ContentType 'application/json' -Body $body
Remove-Variable login,cred,session,headers
```

Either point can instead be an object containing only location_id, a UUID from the active city catalog. City points set city_level to true and represent the catalog coordinates. Seed cities may lack coordinates. The API never reads a private shipment by ID. Coordinates are finite numbers with latitude in [-90,90] and longitude in [-180,180]. Invalid input returns 422, a missing or invalid bearer returns 401 and unknown or retired IDs return 404.

HTTP 200 carries a domain result. Check status before displaying numbers.

- available includes distance_m, duration_s, provider, UTC timestamp and cached. Set geometry to true to request an optional simplified GeoJSON LineString in longitude, latitude order. Geometry defaults to null.
- unavailable leaves distance, duration and geometry null. Reasons include missing_coordinates, provider_not_configured, no_route, timeout, provider_error, invalid_response and rate_limited. Respect retry_after_seconds and the Retry-After header. Never substitute a straight line, guessed time or zero. OSRM responses over 1 MB or lines over 10,000 positions are rejected.

## Cache and request budget

Each API process has one thread-safe LRU keyed by account or matching company, exact directed points and geometry option. Hits preserve the estimate timestamp. OSRM_CACHE_ENTRIES defaults to 128 and OSRM_CACHE_SECONDS to 900 (zero disables caching). No-route entries last at most 60 seconds. Transient errors are not cached. Restarting clears the cache.

OSRM_TIMEOUT_SECONDS defaults to four seconds per network operation. OSRM_MIN_INTERVAL_SECONDS defaults to one second between upstream request starts. Cache hits remain available during backoff. HTTP 429 and 503 with Retry-After trigger shared backoff, with a 60-second default for a missing or invalid 429 delay. No automatic retries. Configure pacing to the provider's quota. Use a shared limiter or gateway for multiple workers.

## Optional matching

OSRM_MATCHING_ENABLED defaults to false. Existing directed MATCHING_ROUTES take priority. Up to four missing directed city pairs per match are considered, starting with the loaded leg. OSRM distances convert to km and positive durations round up to minutes. Missing coordinates, exhausted budget, throttling or provider errors can leave trucks excluded. Retry after the pacing interval to reuse cached lanes. Matching rechecks the company snapshot after routing and creates no reservation. Same-city staging retains the existing zero intercity approach assumption. A loaded journey still needs a usable duration.

## Verification

```powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_routing.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_matching.py -v
.\.venv\Scripts\python.exe -m scripts.test_auth
```

The first command skips the PostgreSQL case outside the scratch runner. The last command uses the existing local PostgreSQL test configuration and exercises authenticated catalog lookups in a disposable database. Tests use mocked OSRM responses. For a live smoke test use approved coordinates in the deployment's coverage, check the units and timestamp, repeat for a cache hit, then reverse the points and verify a separate request after the pacing interval.
