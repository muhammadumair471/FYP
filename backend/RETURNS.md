# Return freight for dispatcher review

POST /api/v1/companies/{company_id}/ai/return-loads returns independent, ranked alternatives. Each response carries approval_required=true. A dispatcher must review the actual schedule, payload, handling, driver readiness and pricing before using the existing offer flow. No approval record, offer, booking, reservation or payment is created by this search.

## Scope and assumptions

- Use a company owner or dispatcher account with the transporter role and active company bidding permission. The driver alone cannot search. The snapshot checks the actor, carrier and company on every call. It uses the existing freight projection, ignores active company bids and any booked load, and returns city IDs and public matching fields only. Customer contact, addresses, exact coordinates, notes, budgets and private fleet details are excluded.
- Use an in_transit trip with a working assignment or a delivered trip with a completed assignment. Home means the original pickup city. The return starts in the original delivery city with the same truck and driver. A later completed truck assignment invalidates an older trip. Active cities are required. Coordinate-only loads and same-city loaded legs are excluded.
- Declare usable kilograms after unloading, capped by the actual registered capacity. The search checks exact active category, availability and the original public marketplace restrictions. Each candidate is considered separately. Do not stack suggestions.
- Earliest departure is the later of server time and the scheduled trip/assignment end. Supply return_by with an explicit UTC offset within 90 days. The first upcoming truck or driver commitment, resource block or vehicle availability expiry can shorten this deadline. The search does not plan across intervening jobs. Waiting until pickup opens is allowed. Pickup must start strictly before the window closes. Include local travel, loading, unloading and safety buffers in handling_minutes. The calculation adds that allowance after pickup starts.
- Configure directed distance and time pairs using [MATCHING_ROUTES](../ai-engine/README.md) or use [OSRM](ROUTING.md) with active geocoded city records. Complete configured lanes take precedence. Each request tries up to six distinct missing legs through the route service with its existing cache and rate limits. Same-city approach and onward legs add zero intercity distance. Missing evidence excludes an option. These are city estimates, not a live truck position or verified truck-specific road clearance.
- Search up to 100 eligible loads per call, prioritizing exact reversals, pickup in the delivery city, then earliest pickup and ID. The server rechecks the snapshot after routing. Refresh before making a bid.
- Both pickup radius and extra distance use road kilometres. Total distance is approach plus loaded journey plus onward travel to home. Detour is the excess over the direct trip home, floored at zero. The drop must be closer to home than both the start and pickup. Route fit equals (direct km minus onward km) divided by (direct km plus detour km). Rank by descending fit, shortest approach, highest estimated profit, earliest home arrival and UUID.
- Optional revenue equals loaded km times revenue_per_loaded_km_pkr. Profit subtracts total km times cost_per_total_km_pkr. Enter your own all-inclusive estimated rates. Missing inputs produce null financials and a warning. This is a scenario for the whole return journey, not an accepted price, incremental savings or actual ledger profit.

## Windows setup

Use the configured local development database. Start it first using [PostgreSQL setup](POSTGRESQL.md). Start the API only if port 8000 is free.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
& $py -m alembic upgrade head
& $py -m scripts.grant_runtime
& $py -m alembic current
& $py -m unittest discover -s tests -p test_returns.py -v
& $py -m scripts.test_auth
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

The standalone tests skip the scratch PostgreSQL integration case. The full suite runs that case against a temporary database. Migration 0013 adds a read-only function. After reverting the API code, downgrade only from 0013 to 0012 to remove the function.

## Example

In a second PowerShell window use an authorized test account and an eligible trip. The example limits are fictional. Choose a deadline after the trip ends. Enter estimates only if you have them.

~~~powershell
$api = 'http://127.0.0.1:8000/api/v1'
$cred = Get-Credential -Message 'Test account email and password'
$login = @{email=$cred.UserName;password=$cred.GetNetworkCredential().Password} | ConvertTo-Json
$session = Invoke-RestMethod "$api/auth/login" -Method Post -ContentType 'application/json' -Body $login
$headers = @{Authorization="Bearer $($session.access_token)";'Idempotency-Key'=[guid]::NewGuid().ToString()}
$company = [guid](Read-Host 'Company UUID')
$query = @{
  trip_id = [guid](Read-Host 'Trip UUID')
  return_by = (Read-Host 'Return deadline in ISO 8601 with offset')
  remaining_capacity_kg = (Read-Host 'Available kg after unloading')
  pickup_radius_km = 20
  max_detour_km = 40
  handling_minutes = 60
}
$body = $query | ConvertTo-Json
Invoke-RestMethod "$api/companies/$company/ai/return-loads" -Method Post -Headers $headers -ContentType 'application/json' -Body $body | ConvertTo-Json -Depth 6
Remove-Variable login,cred,session,headers
~~~

HTTP 200 may contain an empty list. Inspect warnings before interpreting it. HTTP 401 requires authentication, 403 indicates insufficient permissions, 404 hides inaccessible trips and companies, 409 indicates a changed or unsuitable assignment and 422 indicates invalid inputs.
