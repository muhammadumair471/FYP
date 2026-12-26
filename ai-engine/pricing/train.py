"""Offline training from an approved, de-identified CSV or the synthetic fixture."""

import argparse
import hashlib
import json
import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .demo import DEMO
from .runtime import FEATURES, PACKAGES, ROOT, SCHEMA

DATES = ["requested_on", "pickup_date", "accepted_on"]
CATS = ["vehicle_category", "goods_type", "service"]
TARGET = "amount_pkr"


def read_history(path, source):
    data = pd.read_csv(path, dtype=str, keep_default_na=False)
    columns = [
        "source",
        "shipment_id",
        *DATES,
        "distance_km",
        "weight_kg",
        *CATS,
        TARGET,
    ]
    if set(data) != set(columns) or data.empty or not data.source.eq(source).all():
        raise ValueError("Invalid schema or mixed/unapproved provenance")
    for name in ["shipment_id", *CATS]:
        data[name] = data[name].str.strip().str.casefold()
        if not data[name].str.len().between(1, 100).all():
            raise ValueError("Invalid identifier or category")
    if data.shipment_id.duplicated().any():
        raise ValueError("Use one accepted price per unique shipment")
    for key in DATES:
        data[key] = pd.to_datetime(data[key], format="%Y-%m-%d", errors="raise")
    if (
        data[DATES].isna().any().any()
        or not (
            (data.requested_on <= data.accepted_on)
            & (data.accepted_on <= data.pickup_date)
        ).all()
    ):
        raise ValueError("Invalid shipment chronology")
    if (
        source == "historical"
        and (
            data.accepted_on > pd.Timestamp.now(tz="Asia/Karachi").tz_localize(None)
        ).any()
    ):
        raise ValueError("Future price label")
    if not data[TARGET].str.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,2})?").all():
        raise ValueError("Invalid PKR target")
    for key in ["distance_km", "weight_kg", TARGET]:
        data[key] = pd.to_numeric(data[key], errors="raise").astype(float)
        if not (np.isfinite(data[key]) & (data[key] > 0)).all():
            raise ValueError(f"Invalid {key}")
    data["month"] = data.pickup_date.dt.month.astype(str)
    if not data.service.isin(["standard", "express", "special"]).all():
        raise ValueError("Unknown service")
    if (
        not data.distance_km.between(0.001, 100000).all()
        or (data.weight_kg > 999999999.999).any()
    ):
        raise ValueError("Distance or weight outside supported bounds")
    return data.sort_values("requested_on")


def split(data):
    days = data.requested_on.drop_duplicates().sort_values().tolist()
    if len(days) < 10:
        raise ValueError("Need at least ten distinct request dates")
    a, b = days[len(days) * 6 // 10], days[len(days) * 8 // 10]
    # A label unavailable at a boundary must not inform the next period.
    fit = data[(data.requested_on < a) & (data.accepted_on < a)]
    cal = data[
        (data.requested_on >= a) & (data.requested_on < b) & (data.accepted_on < b)
    ]
    test = data[data.requested_on >= b]
    if len(fit) < 30 or min(len(cal), len(test)) < 10:
        raise ValueError("Insufficient independent fit, calibration or test examples")
    return fit, cal, test


def score(y, pred):
    return {
        "mae_pkr": float(mean_absolute_error(y, pred)),
        "rmse_pkr": float(root_mean_squared_error(y, pred)),
        "r_squared": float(r2_score(y, pred)) if y.nunique() > 1 else None,
    }


def train(path=DEMO, source="synthetic", permission=False):
    if source not in ("synthetic", "historical") or (
        source == "historical" and not permission
    ):
        raise ValueError("Permission for shared pricing use must be confirmed")
    data = read_history(path, source)
    fit, cal, test = split(data)
    rate = float((fit[TARGET] / fit.distance_km).median())

    def baseline(rows):
        return rows.distance_km.to_numpy() * rate

    models = {"baseline": baseline}
    forest = None
    if len(fit) >= 200 and min(len(cal), len(test)) >= 40:
        prep = ColumnTransformer(
            [
                ("numeric", "passthrough", ["distance_km", "weight_kg"]),
                ("category", OneHotEncoder(handle_unknown="ignore"), [*CATS, "month"]),
            ]
        )
        forest = Pipeline(
            [
                ("features", prep),
                (
                    "forest",
                    RandomForestRegressor(
                        n_estimators=100, min_samples_leaf=3, random_state=471, n_jobs=1
                    ),
                ),
            ]
        )
        forest.fit(fit[FEATURES], fit[TARGET])
        models["forest"] = lambda rows: forest.predict(rows[FEATURES])
    widths = {}
    metrics = {}
    for name, predict in models.items():
        widths[name] = float(
            np.quantile(
                abs(cal[TARGET].to_numpy() - predict(cal)), 0.90, method="higher"
            )
        )
        metrics[name] = score(test[TARGET], predict(test))
    meta = {
        "schema": SCHEMA,
        "source": source,
        "created_at": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "packages": {name: version(name) for name in PACKAGES},
        "features": FEATURES,
        "data_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "rows": [len(fit), len(cal), len(test)],
        "purged": len(data) - len(fit) - len(cal) - len(test),
        "periods": [
            [str(part.requested_on.min().date()), str(part.requested_on.max().date())]
            for part in (fit, cal, test)
        ],
        "metrics": metrics,
        "width_pkr": widths,
        "baseline_pkr_per_km": rate,
        "warning": "Synthetic fixture only. No production accuracy claim."
        if source == "synthetic"
        else "Historical holdout only. Future accuracy and coverage are unknown.",
    }
    return {
        "metadata": meta,
        "forest": forest,
        "bounds": {k: (float(fit[k].min()), float(fit[k].max())) for k in FEATURES[:2]},
        "levels": {k: set(fit[k]) for k in FEATURES[2:]},
    }


def save(bundle, folder=ROOT):
    folder.mkdir(exist_ok=True, parents=True)
    meta = bundle["metadata"]
    name = meta["source"] + "-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    path = folder / (name + ".joblib")
    joblib.dump(bundle, path, compress=3)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".json").write_text(
        json.dumps({**meta, "artifact_sha256": digest}, indent=2, allow_nan=False),
        encoding="utf8",
    )
    return path, digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--historical", type=Path)
    parser.add_argument("--approved-for-shared-pricing", action="store_true")
    args = parser.parse_args()
    bundle = train(
        args.historical or DEMO,
        "historical" if args.historical else "synthetic",
        args.approved_for_shared_pricing,
    )
    output, digest = save(bundle)
    print(json.dumps(bundle["metadata"], indent=2))
    print(f"PRICE_ARTIFACT={output.name}\nPRICE_SHA256={digest}")
