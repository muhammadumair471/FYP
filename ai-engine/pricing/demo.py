"""Generate entirely fictional training fixtures. No real tariffs or routes."""

import csv
from datetime import date, timedelta
from pathlib import Path
from random import Random

DEMO = Path(__file__).with_name("synthetic_demo.csv")


def generate(path=DEMO):
    rng = Random(471)
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "source",
                "shipment_id",
                "requested_on",
                "pickup_date",
                "accepted_on",
                "distance_km",
                "weight_kg",
                "vehicle_category",
                "goods_type",
                "service",
                "amount_pkr",
            ]
        )
        for i in range(360):
            day = date(2023, 1, 1) + timedelta(days=i * 3)
            pickup = day + timedelta(days=4)
            km = rng.randint(10, 500)
            kg = rng.randint(10, 5000)
            vehicle = rng.choice(["Mazda", "Shehzore", "Container"])
            goods = rng.choice(["cartons", "textiles", "food"])
            service = rng.choice(["standard", "express"])
            # Arbitrary small numbers for testing only.
            price = (
                10
                + km * 0.14
                + kg * 0.003
                + 5 * (vehicle == "Container")
                + 8 * (service == "express")
                + 3 * (goods == "food")
                + 4 * (pickup.month > 9)
                + rng.uniform(-2, 2)
            )
            writer.writerow(
                [
                    "synthetic",
                    f"fictional-{i}",
                    day,
                    pickup,
                    day + timedelta(days=1),
                    km,
                    kg,
                    vehicle,
                    goods,
                    service,
                    f"{price:.2f}",
                ]
            )


if __name__ == "__main__":
    generate()
