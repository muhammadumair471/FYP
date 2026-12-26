"""Synthetic pricing checks. No live shipment or routing calls."""

import unittest
from datetime import date
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.ai.pricing import runtime
from app.ai.pricing.demo import DEMO, generate


@unittest.skipUnless(
    find_spec("sklearn"), "Install requirements-pricing.txt for optional pricing tests"
)
class PricingTests(unittest.TestCase):
    def test_training_round_trip(self):
        from app.ai.pricing.train import save, train

        model = train()
        meta = model["metadata"]
        self.assertEqual(meta["rows"], [216, 72, 72])
        self.assertEqual(meta["source"], "synthetic")
        self.assertEqual(set(meta["metrics"]), {"baseline", "forest"})
        self.assertNotIn("amount_pkr", meta["features"])
        with (
            TemporaryDirectory() as folder,
            patch.object(runtime, "ROOT", Path(folder)),
        ):
            path, digest = save(model, Path(folder))
            with self.assertRaises(ValueError):
                runtime.load(path.name, "0" * 64, "synthetic")
            with self.assertRaises(ValueError):
                runtime.load(path.name, digest, "historical")
            restored = runtime.load(path.name, digest, "synthetic")
            for method in ("baseline", "forest"):
                args = (
                    method,
                    120,
                    750,
                    "Mazda",
                    "unknown",
                    "standard",
                    date(2031, 1, 1),
                )
                result = runtime.predict(restored, *args)
                self.assertEqual(result, runtime.predict(model, *args))
                self.assertEqual(result["source"], "synthetic")
                self.assertIn("Unseen", result["warnings"][-1])
                self.assertLessEqual(
                    float(result["lower_pkr"]), float(result["amount_pkr"])
                )
                self.assertGreaterEqual(
                    float(result["upper_pkr"]), float(result["amount_pkr"])
                )
        runtime.load.cache_clear()

    def test_splits_and_leakage(self):
        from app.ai.pricing.train import read_history, split, train

        data = read_history(DEMO, "synthetic")
        data.loc[215, "accepted_on"] = data.loc[216, "requested_on"]
        fit, cal, test = split(data)
        self.assertLess(fit.accepted_on.max(), cal.requested_on.min())
        self.assertLess(cal.accepted_on.max(), test.requested_on.min())
        self.assertEqual(len(fit), 215)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "demo.csv"
            generate(path)
            original = train(path)
            data = read_history(path, "synthetic").drop(columns="month")
            data.loc[300:, "amount_pkr"] = 1000
            data.to_csv(path, index=False)
            changed = train(path)
            for key in ("width_pkr", "baseline_pkr_per_km"):
                self.assertEqual(original["metadata"][key], changed["metadata"][key])
            self.assertNotEqual(
                original["metadata"]["metrics"], changed["metadata"]["metrics"]
            )

    def test_provenance_size_duplicates(self):
        from app.ai.pricing.train import train

        with self.assertRaises(ValueError):
            train(DEMO, "historical")
        with self.assertRaises(ValueError):
            train(DEMO, "historical", True)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "sample.csv"
            lines = DEMO.read_text().splitlines()
            for rows in [lines[:8], lines + [lines[1]]]:
                path.write_text("\n".join(rows))
                with self.assertRaises(ValueError):
                    train(path)
            path.write_text("\n".join(lines[:101]))
            small = train(path)
            self.assertIsNone(small["forest"])
            self.assertEqual(
                runtime.predict(
                    small, "forest", 100, 750, "Mazda", "food", "express", date.today()
                )["status"],
                "unavailable",
            )
