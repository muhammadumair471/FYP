# Fleet profit optimizer

POST /api/v1/companies/{company_id}/ai/optimize runs a synchronous, read-only Google OR-Tools CP-SAT comparison. This is separate from the proposed asynchronous plans API. Only active owners can read financial projections, consistent with the database revenue grant. Dispatchers can continue to use matching. No tables, grants or migrations change.

## Planning inputs

Supply one to 100 distinct trip, vehicle and driver combinations across at most 25 trips from the same company. Submit each alternative you want compared. The API does not expand the shortlist or restrict it to matching's top 20. PostgreSQL supplies trip windows, availability, registered kg, active category, booking or internal job ID, agreed booking or contract revenue, and eligible resources in one statement. Pending cancellation, busy resources and inactive records fail screening through match_snapshot. A missing trip or one outside the company returns 404. Unavailable or foreign resources share the same rejection reason.

Use [directed MATCHING_ROUTES](../README.md) in backend/.env with trusted, buffered travel minutes. Restart after editing. This version requires configured lanes for repeatable planning and does not call a live routing service. An absent duration excludes the affected option or prevents combining two options. A driver is assumed ready at the truck. The half-open occupancy interval starts at pickup minus approach and ends at the scheduled end. Same-city staging adds no intercity approach. The full loaded leg must fit. For reuse, the earlier window must also fit travel from delivery to the next staging city. This conservative pairwise rule can exclude longer chains that would work with a different sequence or by using time between windows. There is no live position forecast or shift rescheduling.

## Money and interpretation

For each option enter five independent PKR totals as decimal strings with at most two fractional digits. Include the entire operating window and any repositioning. Fuel covers all fuel, driver covers compensation, tolls cover road fees, maintenance covers the allocated maintenance estimate and other covers remaining costs such as loading or lodging. Account for empty travel once. Use explicit zero only if the item genuinely costs nothing. Missing fields or null values are unknown. No market rates are supplied. Actual expenses stay in the separate expense ledger.

Expected contribution equals contract revenue minus fuel, driver, tolls, maintenance and other. Selection is optional, so zero or negative contributions are excluded. An incomplete result compares only usable options. If missing data leaves none, expected profit and improvement are null. Candidate indices start at zero in request order. Each rejection gives constraints for that index.

CP-SAT maximizes summed integer paisa. Each incompatible pair has a combined selection limit of one, including alternatives for the same booking or internal job. The greedy baseline visits highest standalone profits first, breaking ties by input order, and uses identical conflicts. One solver worker has a two-second search budget. Only OPTIMAL establishes the best total for this bounded model. FEASIBLE has no proof. UNKNOWN uses the greedy fallback, as does a weaker incumbent. No result guarantees actual earnings. Recheck availability before dispatch. The optimizer makes no assignments, ledger changes or payments.

## Windows setup and tests

From the existing configured backend, use PowerShell. The scratch suite requires the existing local PostgreSQL test setup.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
& $py -m pip check
& $py -m unittest discover -s tests -p test_optimization.py -v
& $py -m scripts.test_auth
# Start only when port 8000 is free
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

## Example using fictional costs only

In a second PowerShell window, use IDs from a test company with a planned trip and configured routes. Do not use these amounts as freight prices.

~~~powershell
$api = 'http://127.0.0.1:8000/api/v1'
$cred = Get-Credential -Message 'Test owner email and password'
$login = @{email=$cred.UserName;password=$cred.GetNetworkCredential().Password} | ConvertTo-Json
$session = Invoke-RestMethod "$api/auth/login" -Method Post -ContentType 'application/json' -Body $login
$headers = @{Authorization="Bearer $($session.access_token)";'Idempotency-Key'=[guid]::NewGuid().ToString()}
$company = [guid](Read-Host 'Company UUID')
$option = @{
  trip_id = [guid](Read-Host 'Planned trip UUID')
  vehicle_id = [guid](Read-Host 'Vehicle UUID')
  driver_id = [guid](Read-Host 'Driver UUID')
  costs_pkr = @{fuel='0.10';driver='0.20';tolls='0.10';maintenance='0.10';other='0.00'}
}
$body = @{candidates=@($option)} | ConvertTo-Json -Depth 5
Invoke-RestMethod "$api/companies/$company/ai/optimize" -Method Post -Headers $headers -ContentType 'application/json' -Body $body | ConvertTo-Json -Depth 8
Remove-Variable login,cred,session,headers
~~~

For a manual check, omit fuel and verify incomplete. Try the same request as dispatcher and verify 403. The synthetic unit fixture compares a single long trip worth PKR 9.99 net with two compatible trips worth PKR 6.01 net each.
