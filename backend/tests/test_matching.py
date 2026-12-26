"""Pure heuristic tests using only fictional IDs, distances and travel times."""

import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from app.ai.matching.engine import Lane, Resource, Snapshot, Truck, match


class HeuristicTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b, self.c, self.cat = [UUID(int=i) for i in range(1, 5)]
        self.now = datetime(2030, 1, 1, tzinfo=UTC)
        self.truck = Truck(
            id=UUID(int=5),
            city=self.c,
            category=self.cat,
            capacity="2500",
            ready=self.now,
        )
        self.driver = Resource(id=UUID(int=6), ready=self.now)
        self.plan = Snapshot(
            checked_at=self.now,
            start=self.now + timedelta(minutes=120),
            end=self.now + timedelta(minutes=180),
            pickup=self.a,
            destination=self.b,
            weight="2000",
            category=self.cat,
            trucks=[self.truck],
            drivers=[self.driver],
        )
        self.loaded = Lane(origin=self.a, destination=self.b, minutes=60)
        self.approach = Lane(origin=self.c, destination=self.a, minutes=60, km=100)
        self.routes = [self.loaded, self.approach]

    def test_optional_osrm_lanes(self):
        from unittest.mock import Mock, patch

        from app.routing.matching import resolve_lanes
        from app.routing.service import Estimate, unavailable

        routing = Mock()
        routing.estimate.return_value = Estimate(
            status="available", distance_m=1500, duration_s=61
        )
        with patch(
            "app.routing.matching.catalog",
            return_value={self.a: 1, self.b: 2, self.c: 3},
        ):
            lanes, issues = resolve_lanes(
                Mock(), self.plan, [self.loaded], routing, self.cat
            )
            self.assertFalse(issues)
            routing.estimate.assert_called_once_with(3, 1, scope=f"company/{self.cat}")
            self.assertEqual((lanes[1].minutes, lanes[1].km), (2, 1.5))
            self.assertEqual(match(self.plan, lanes).candidates[0].route_source, "osrm")
            routing.estimate.return_value = unavailable("timeout")
            lanes, issues = resolve_lanes(
                Mock(), self.plan, [self.loaded], routing, self.cat
            )
            self.assertTrue(issues)
            self.assertFalse(match(self.plan, lanes).candidates)

    def test_exact_normalization(self):
        (candidate,) = match(self.plan, self.routes).candidates
        self.assertEqual(
            candidate.features,
            {
                "capacity": 0.8,
                "proximity": 0.5,
                "route": 0.5,
                "category": 1,
                "availability": 0.5,
            },
        )
        self.assertAlmostEqual(candidate.score, 66.5)
        self.assertTrue(candidate.reasons)

    def test_capacity_and_category(self):
        for capacity in [None, "1999.999", "0"]:
            self.truck.capacity = None if capacity is None else Decimal(capacity)
            self.assertFalse(match(self.plan, self.routes).candidates)
        self.truck.capacity = self.plan.weight
        self.assertEqual(match(self.plan, self.routes).candidates[0].utilization, 1)
        self.truck.category = self.a
        self.assertFalse(match(self.plan, self.routes).candidates)

    def test_time_is_required_even_with_missing_distance(self):
        for routes in ([], [self.approach], [self.loaded]):
            self.assertFalse(match(self.plan, routes).candidates)
        self.loaded.minutes = 61
        self.assertFalse(match(self.plan, self.routes).candidates)
        self.loaded.minutes = 60
        self.driver.ready = self.now + timedelta(minutes=61)
        self.assertFalse(match(self.plan, self.routes).candidates)
        self.driver.ready = self.now
        self.truck.ready = self.plan.start
        self.assertFalse(match(self.plan, self.routes).candidates)

    def test_shared_fallback_and_hard_gate(self):
        self.approach.km = None
        local = self.truck.model_copy(update={"id": UUID(int=7), "city": self.a})
        self.plan.trucks.append(local)
        result = match(self.plan, self.routes)
        self.assertEqual(result.basis, "capacity_only")
        self.assertEqual([r.score for r in result.candidates], [80, 80])
        self.assertIsNone(result.candidates[0].empty_km)
        self.truck.category = self.b
        result = match(self.plan, self.routes)
        self.assertEqual(result.basis, "weighted_v1")
        self.assertEqual(result.candidates[0].score, 94)

    def test_top_twenty_stable_ties(self):
        self.plan.drivers = [
            Resource(id=UUID(int=n), ready=self.now) for n in range(30, 7, -1)
        ]
        candidates = match(self.plan, self.routes).candidates
        self.assertEqual([r.rank for r in candidates], list(range(1, 21)))
        self.assertEqual([r.driver_id.int for r in candidates], list(range(8, 28)))
