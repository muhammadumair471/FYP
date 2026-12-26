"""The disabled API has no optional Python dependencies."""

import hashlib
import io
import platform
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "trained_models"
FEATURES = [
    "distance_km",
    "weight_kg",
    "vehicle_category",
    "goods_type",
    "service",
    "month",
]
PACKAGES = ["scikit-learn", "pandas", "numpy", "scipy", "joblib", "threadpoolctl"]
SCHEMA = "pricing-v1"


@lru_cache(maxsize=2)
def load(name, digest, source):
    # Only a deployment-pinned, locally generated artifact may be deserialized.
    if Path(name).name != name or not name.endswith(".joblib"):
        raise ValueError("Invalid model name")
    raw = (ROOT / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Artifact digest mismatch")
    import joblib

    model = joblib.load(io.BytesIO(raw))
    meta = model["metadata"]
    if (
        meta["schema"] != SCHEMA
        or meta["features"] != FEATURES
        or meta["source"] != source
        or meta["python"] != platform.python_version()
        or meta["packages"] != {n: version(n) for n in PACKAGES}
    ):
        raise ValueError("Incompatible model version or data source")
    return model


def money(x):
    return str(Decimal(str(x)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def predict(bundle, method, km, kg, category, goods, service, pickup):
    meta = bundle["metadata"]
    if method not in meta["width_pkr"] or not 0.001 <= km <= 100000:
        return {
            "status": "unavailable",
            "reason": "insufficient_data",
            "currency": "PKR",
        }
    row = dict(
        zip(
            FEATURES,
            [
                km,
                float(kg),
                category.strip().casefold(),
                goods.strip().casefold(),
                service.casefold(),
                str(pickup.month),
            ],
            strict=True,
        )
    )
    warnings = [
        meta["warning"],
        "Indicative only. Not a guaranteed quote or a calibrated confidence interval.",
    ]
    if any(not lo <= row[k] <= hi for k, (lo, hi) in bundle["bounds"].items()):
        warnings.append("Distance or weight outside training range.")
    if any(row[k] not in values for k, values in bundle["levels"].items()):
        warnings.append("Unseen category, goods, service or month.")
    if method == "forest":
        import pandas as pd

        amount = float(bundle["forest"].predict(pd.DataFrame([row]))[0])
    else:
        amount = km * meta["baseline_pkr_per_km"]
    width = meta["width_pkr"][method]
    if money(amount) == "0.00":
        return {
            "status": "unavailable",
            "reason": "insufficient_data",
            "currency": "PKR",
        }
    return {
        "status": "estimated",
        "currency": "PKR",
        "source": meta["source"],
        "method": method,
        "amount_pkr": money(amount),
        "lower_pkr": money(max(0, amount - width)),
        "upper_pkr": money(amount + width),
        "warnings": warnings,
        "model_version": meta["schema"] + "/" + meta["created_at"],
    }
