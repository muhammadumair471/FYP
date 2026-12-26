"""Synthetic PKR and schedules only."""

import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from app.ai.matching.engine import Lane, Resource, Snapshot, Truck
from app.ai.optimization.engine import Costs, Job, Option, Proposal, optimize
from ortools.sat.python import cp_model
from pydantic import ValidationError


class ProfitTests(unittest.TestCase):
    def setUp(self):
        self.company, self.a, self.b, self.kind = [uuid4() for _ in range(4)]
        self.now = datetime(2031, 1, 1, tzinfo=UTC)
        self.trucks = [
            Truck(
                id=uuid4(),
                capacity=1000,
                category=self.kind,
                city=self.a,
                ready=self.now,
            )
            for _ in range(2)
        ]
        self.drivers = [Resource(id=uuid4(), ready=self.now) for _ in range(2)]
        self.jobs = {}
        self.options = []
        self.lanes = [
            Lane(origin=self.a, destination=self.b, minutes=30),
            Lane(origin=self.b, destination=self.a, minutes=30),
        ]

    def add(self, pay="10.00", start=2, end=3, truck=0, driver=0):
        tid = uuid4()
        plan = Snapshot(
            start=self.now + timedelta(hours=start),
            end=self.now + timedelta(hours=end),
            checked_at=self.now,
            pickup=self.a,
            destination=self.b,
            weight=1000,
            category=self.kind,
            trucks=self.trucks,
            drivers=self.drivers,
        )
        self.jobs[tid] = Job(
            company_id=self.company, source_id=uuid4(), revenue_pkr=pay, plan=plan
        )
        self.options.append(
            Option(
                trip_id=tid,
                vehicle_id=self.trucks[truck].id,
                driver_id=self.drivers[driver].id,
                costs_pkr=Costs(
                    fuel="0.50",
                    driver="0.20",
                    tolls="0.10",
                    maintenance="0.10",
                    other="0.10",
                ),
            )
        )
        return self.jobs[tid]

    def solve(self):
        return optimize(
            self.company, Proposal(candidates=self.options), self.jobs, self.lanes
        )

    def test_beats_greedy(self):
        self.add("10.99", 2, 4)
        self.add("7.01", 2, 3)
        self.add("7.01", 3, 4)
        r = self.solve()
        self.assertEqual(r.solver_status, "OPTIMAL")
        self.assertEqual(r.baseline_profit_pkr, Decimal("9.99"))
        self.assertEqual(r.expected_profit_pkr, Decimal("12.02"))
        self.assertEqual(r.improvement_pkr, Decimal("2.03"))
        self.assertEqual([c.candidate_index for c in r.selected], [1, 2])
        self.assertEqual(
            set(r.rejected[0].reasons), {"truck_overlap", "driver_overlap"}
        )

    def test_conflicts(self):
        first = self.add("25")
        self.add(truck=1)
        self.add(driver=1)
        self.add(truck=1, driver=1).source_id = first.source_id
        r = self.solve()
        self.assertEqual(len(r.selected), 1)
        self.assertEqual(
            [x.reasons for x in r.rejected],
            [["driver_overlap"], ["truck_overlap"], ["same_load"]],
        )

    def test_invalid_and_incomplete(self):
        self.add().plan.weight = Decimal(1001)
        self.add().plan.category = uuid4()
        self.add().plan.drivers = []
        self.add().company_id = uuid4()
        self.add(end=2.1)
        self.add(None)
        self.add("0.99")
        self.add()
        self.options[-1].costs_pkr.fuel = None
        self.add().plan.trucks = []
        r = self.solve()
        self.assertFalse(r.selected)
        self.assertIsNone(r.expected_profit_pkr)
        self.assertIsNone(r.baseline_profit_pkr)
        self.assertEqual(r.status, "incomplete")
        self.assertEqual(
            [x.reasons[0] for x in r.rejected],
            [
                "over_capacity",
                "wrong_category",
                "driver_unavailable_or_out_of_scope",
                "trip_ineligible_or_unavailable",
                "insufficient_trip_window",
                "missing_revenue",
                "nonpositive_profit",
                "missing_fuel",
                "truck_unavailable_or_out_of_scope",
            ],
        )

    def test_approach_and_reposition(self):
        self.add()
        self.add(start=3, end=4)
        self.lanes.pop()
        self.assertEqual(len(self.solve().selected), 1)
        self.assertEqual(self.solve().status, "incomplete")
        self.trucks[0].city = self.b
        self.assertFalse(self.solve().selected)
        self.lanes.append(Lane(origin=self.b, destination=self.a, minutes=60))
        self.drivers[0].ready = self.now + timedelta(minutes=90)
        self.assertIn("driver_not_ready", self.solve().rejected[0].reasons)
        self.lanes = []
        self.assertFalse(self.solve().selected)

    def test_unknown_solver_status(self):
        self.add()
        with patch.object(cp_model.CpSolver, "solve", return_value=cp_model.UNKNOWN):
            r = self.solve()
        self.assertEqual(r.selection_method, "greedy_fallback")
        self.assertEqual(r.solver_status, "UNKNOWN")
        self.assertEqual(r.expected_profit_pkr, r.baseline_profit_pkr)

    def test_validation(self):
        self.add()
        with self.assertRaises(ValidationError):
            Proposal(candidates=self.options * 2)
        for value in ["-1", "0.001", "NaN", True]:
            with self.assertRaises(ValidationError):
                Costs(fuel=value)
