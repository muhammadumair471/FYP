# Optional freight price estimates

All rows of [synthetic_demo.csv](synthetic_demo.csv) are fictional. They come from [demo.py](demo.py), which uses arbitrary coefficients, noise and a fixed seed. These amounts do not represent Pakistani market rates. No permissioned historical extract was available for this experiment. The default API returns unavailable and can run without the optional ML dependencies.

## Reproduce on Windows

Use the project's Python 3.13 environment. Run these commands in PowerShell from the configured backend.

~~~powershell
Set-Location 'C:\Users\umair\Desktop\FYP\dispatch-ai\backend'
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements-pricing.txt
& $py -m pip check
& $py -m app.ai.pricing.demo
& $py -m app.ai.pricing.train
& $py -m unittest discover -s tests -p test_pricing.py -v
& $py -m scripts.test_auth
~~~

The generator regenerates only the tracked fictional CSV. The scratch PostgreSQL suite includes authenticated requests. The trainer creates a timestamped joblib bundle and JSON metadata in the ignored ai-engine/trained_models folder. Metadata records schema version, runtime versions, training time, fit features, data digest, periods, sample sizes, purged rows, metrics, baseline and error widths. The sidecar includes the artifact digest. Keep both files together.

## Method and measured results

The baseline multiplies request-time route kilometres by the median accepted PKR per kilometre in the fit set. It ignores load and service differences. The optional RandomForestRegressor uses 100 trees, minimum three rows per leaf and seed 471. Its saved sklearn Pipeline passes distance and weight through and one-hot encodes vehicle category, goods type, service and scheduled pickup month. No vehicle capacity is inferred. Unknown levels produce warnings.

Split on sorted distinct request dates at 60% and 80%. Requests on a single day stay together. Reject duplicate shipment IDs and exclude rows whose agreed price was unavailable before the next period. Only fit rows determine encoding, model parameters, numeric bounds and familiar categories. Use the next period for the empirical 90th percentile of absolute errors, rounded to the higher observed error. Report estimate plus or minus that width with the lower bound clipped at zero. This is an indicative range without a coverage guarantee. The newest period is held out for evaluation. No method is promoted automatically based on test performance.

**Synthetic experiment only** with 216 fit, 72 calibration and 72 test rows. No labels crossed a cutoff. The last period ran from 2025-05-14 through 2025-12-13.

| Method | MAE (PKR) | RMSE (PKR) | R² | Range half-width (PKR) |
| --- | ---: | ---: | ---: | ---: |
| Median rate | 13.43 | 15.62 | 0.580 | 23.76 |
| Forest | 3.37 | 4.34 | 0.968 | 7.62 |

MAE measures average absolute error. RMSE penalizes large errors more heavily. R² measures improvement over the test mean by squared error and is null for a constant target. The generator is deliberately simple. Neither these scores nor the sample thresholds establish production accuracy. Routes of similar length can have different costs. Accepted shipments also omit failed negotiations. Review drift, unusual goods and sparse routes separately. No confidence percentage is claimed.

## Retrain with approved history

1. Obtain explicit authorization for de-identified, shared marketplace pricing use. Keep private company trips, expenses, receipts, identities, contact details, private addresses and free-text notes out. No automatic database export is performed. Use canonical goods labels. Confirm data rights separately, as a CLI flag cannot establish authorization.
2. Place a vetted CSV outside Git or in the ignored ai-engine/datasets/raw directory. Use exactly the demo header, source historical, an opaque stable shipment_id, local YYYY-MM-DD dates, positive distance_km and weight_kg, registered category label, goods_type, service (standard, express or special) and the agreed amount_pkr with up to two decimals. Include one independent accepted shipment per ID. Record the actual acceptance date. Use only distance estimates, pickup schedule and other inputs known at request time. Never substitute final driven distance or revised post-booking features.
3. Require ten distinct request days and at least 30/10/10 fit, calibration and test rows after purging. Fewer rows stop training. The forest requires at least 200/40/40. Below that threshold the bundle contains only the baseline. These are engineering safeguards chosen for this prototype.
4. Run the following from backend and inspect the JSON, including the baseline comparison. Keep a new untouched future period after tuning. Compare errors by lane, vehicle, season and service before deployment. Retrain when enough new accepted shipments arrive or monitored errors drift. Never merge synthetic and historical data.

~~~powershell
& $py -m app.ai.pricing.train --historical '..\ai-engine\datasets\raw\approved.csv' --approved-for-shared-pricing
~~~

## Serving and rollback

Only use locally built and reviewed joblib files. Loading untrusted pickle-based artifacts can execute code. Pin the SHA-256 from trusted build output in environment settings. The API verifies file bytes before loading and checks source, schema, feature order and package versions. No request can supply the artifact path. For an isolated demo after training, run the following with a free port. The latest synthetic artifact must be your own reviewed build.

~~~powershell
$artifact = Get-ChildItem '..\ai-engine\trained_models\synthetic-*.joblib' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
$env:PRICE_SOURCE = 'synthetic'
$env:PRICE_METHOD = 'baseline'
$env:PRICE_ARTIFACT = $artifact.Name
$env:PRICE_SHA256 = Read-Host 'Paste the PRICE_SHA256 printed by your trusted training run'
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8001
~~~

Choose forest explicitly to switch methods. For an approved historical deployment set PRICE_SOURCE to historical and pin the corresponding filename and digest. Restart after any change. Roll back by restoring the previous trusted settings or setting PRICE_SOURCE to disabled and restarting.

In Swagger, authorize a customer or transporter and call POST /api/v1/ai/price-estimate with a fresh Idempotency-Key UUID. Use active city UUIDs, a nonpast pickup date, active category_id, weight_kg, goods_type and optional service (standard by default). See [the request example](../../docs/api/v1/ENDPOINTS.md). The server looks up directed MATCHING_ROUTES kilometres or uses [OSRM](../../backend/ROUTING.md) with active city coordinates. Without distance the API returns distance_unavailable. Missing configuration, rejected artifacts or insufficient data also produce unavailable without amounts. Always show source, warnings, range and method together. No estimate creates an offer, booking or payment.
