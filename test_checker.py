"""Tests for BedFinder."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from checker import (  # noqa: E402
    BED_TYPES,
    DEMO_HOSPITALS,
    beds_for,
    normalise_bed_type,
    score_hospital,
    search_hospitals,
    verdict_for,
)

HERE = Path(__file__).parent.parent

ALLOWED_AREAS = {"Keffi", "Abuja", "Lafia", "Makurdi"}


class TestBedTypeNormalisation(unittest.TestCase):
    def test_canonical_types_accepted(self):
        for key in ("general", "icu", "oxygen"):
            self.assertEqual(normalise_bed_type(key), key)

    def test_aliases_accepted(self):
        self.assertEqual(normalise_bed_type("General Ward"), "general")
        self.assertEqual(normalise_bed_type("ICU bed"), "icu")
        self.assertEqual(normalise_bed_type("Intensive Care Unit"), "icu")
        self.assertEqual(normalise_bed_type("oxygen-supported bed"),
                         "oxygen")

    def test_invalid_bed_type_raises(self):
        for bad in ("", "maternity", "dialysis", "VIP", None):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalise_bed_type(bad)


class TestDemoData(unittest.TestCase):
    def test_demo_list_has_eight_hospitals(self):
        self.assertEqual(len(DEMO_HOSPITALS), 8)

    def test_every_demo_hospital_is_labelled_demo(self):
        for hospital in DEMO_HOSPITALS:
            with self.subTest(name=hospital.name):
                self.assertIn("(DEMO)", hospital.name)

    def test_demo_areas_are_plausible_nigerian_towns(self):
        for hospital in DEMO_HOSPITALS:
            with self.subTest(name=hospital.name):
                self.assertIn(hospital.area, ALLOWED_AREAS)

    def test_demo_counts_are_non_negative(self):
        for hospital in DEMO_HOSPITALS:
            for field in ("general_beds", "icu_beds", "oxygen_beds",
                          "oxygen_cylinders"):
                self.assertGreaterEqual(getattr(hospital, field), 0)

    def test_demo_data_has_varied_availability(self):
        self.assertTrue(any(h.general_beds > 0 for h in DEMO_HOSPITALS))
        self.assertTrue(any(h.general_beds == 0 for h in DEMO_HOSPITALS))
        self.assertTrue(any(h.icu_beds > 0 for h in DEMO_HOSPITALS))
        self.assertTrue(any(h.icu_beds == 0 for h in DEMO_HOSPITALS))
        self.assertTrue(any(h.oxygen_cylinders > 0
                            for h in DEMO_HOSPITALS))
        self.assertTrue(any(h.oxygen_cylinders == 0
                            for h in DEMO_HOSPITALS))


class TestBedsFor(unittest.TestCase):
    def test_beds_for_each_type(self):
        hospital = DEMO_HOSPITALS[0]  # Unity Care (DEMO)
        self.assertEqual(beds_for(hospital, "general"), 12)
        self.assertEqual(beds_for(hospital, "icu"), 2)
        self.assertEqual(beds_for(hospital, "oxygen"), 4)

    def test_beds_for_invalid_type_raises(self):
        with self.assertRaises(ValueError):
            beds_for(DEMO_HOSPITALS[0], "maternity")


class TestVerdicts(unittest.TestCase):
    def test_available_when_beds_free(self):
        verdict, _reason = verdict_for(DEMO_HOSPITALS[0], "icu", False)
        self.assertEqual(verdict, "AVAILABLE")

    def test_full_when_no_beds_of_type(self):
        verdict, _reason = verdict_for(DEMO_HOSPITALS[1], "general", False)
        self.assertEqual(verdict, "FULL")

    def test_no_oxygen_when_beds_but_no_cylinders(self):
        # Lifeline (DEMO) has oxygen beds but zero oxygen cylinders.
        verdict, _reason = verdict_for(DEMO_HOSPITALS[3], "oxygen", True)
        self.assertEqual(verdict, "NO OXYGEN")

    def test_available_when_oxygen_in_stock(self):
        verdict, _reason = verdict_for(DEMO_HOSPITALS[0], "icu", True)
        self.assertEqual(verdict, "AVAILABLE")


class TestSearchFilters(unittest.TestCase):
    def test_general_search_within_20km(self):
        result = search_hospitals("general", 20)
        names = [r.hospital.name for r in result.results]
        self.assertEqual(names, [
            "Unity Care Hospital (DEMO)",
            "Sunrise Medical Centre (DEMO)",
            "Greenfield Health Centre (DEMO)",
        ])
        self.assertEqual(result.excluded_out_of_range, 5)

    def test_distance_filter_excludes_far_hospitals(self):
        result = search_hospitals("general", 10)
        self.assertTrue(all(r.hospital.distance_km <= 10
                            for r in result.results))
        self.assertEqual(result.total_in_range, 2)

    def test_oxygen_requirement_marks_no_oxygen_hospitals(self):
        result = search_hospitals("general", 50, needs_oxygen=True)
        lifeline = next(r for r in result.results
                        if "Lifeline" in r.hospital.name)
        self.assertEqual(lifeline.verdict, "NO OXYGEN")
        self.assertNotIn(lifeline, result.available)

    def test_zero_distance_matches_nothing(self):
        result = search_hospitals("general", 0)
        self.assertEqual(result.results, [])
        self.assertEqual(result.total_in_range, 0)
        self.assertEqual(result.excluded_out_of_range, 8)

    def test_no_match_within_tiny_distance(self):
        result = search_hospitals("icu", 1)
        self.assertEqual(result.results, [])
        self.assertEqual(result.available, [])

    def test_negative_distance_raises(self):
        with self.assertRaises(ValueError):
            search_hospitals("general", -5)

    def test_invalid_bed_type_raises(self):
        with self.assertRaises(ValueError):
            search_hospitals("dialysis", 20)


class TestRanking(unittest.TestCase):
    def test_available_hospitals_rank_before_full_ones(self):
        result = search_hospitals("general", 20)
        verdicts = [r.verdict for r in result.results]
        self.assertEqual(verdicts[0], "AVAILABLE")
        self.assertEqual(verdicts[-1], "FULL")

    def test_more_beds_and_closer_ranks_first(self):
        result = search_hospitals("icu", 200)
        # Scores: Unity 2 beds/3 km = 7, Sunrise 1 bed/7 km = -2,
        # Graceview 5 beds/52 km = -27, Mercy Gate 3 beds/120 km = -105.
        # Closeness beats bed count here; all four outrank the full ones.
        names = [r.hospital.name for r in result.available]
        self.assertEqual(names, [
            "Unity Care Hospital (DEMO)",
            "Sunrise Medical Centre (DEMO)",
            "Graceview Specialist Hospital (DEMO)",
            "Mercy Gate Hospital (DEMO)",
        ])

    def test_scores_descend_in_rank_order(self):
        result = search_hospitals("general", 200)
        scores = [r.score for r in result.results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_score_formula(self):
        hospital = DEMO_HOSPITALS[0]  # 12 general beds, 3 km
        self.assertEqual(score_hospital(hospital, "general", False), 57)
        # +10 oxygen bonus when oxygen is needed and in stock
        self.assertEqual(score_hospital(hospital, "general", True), 67)
        # Full hospital scores below every available one
        full = DEMO_HOSPITALS[1]  # 0 general beds, 7 km
        self.assertEqual(score_hospital(full, "general", False), -57)

    def test_example_search_icu_within_20km_oxygen(self):
        result = search_hospitals("icu", 20, needs_oxygen=True)
        available = [r.hospital.name for r in result.available]
        self.assertEqual(available, [
            "Unity Care Hospital (DEMO)",
            "Sunrise Medical Centre (DEMO)",
        ])
        self.assertEqual(result.results[-1].verdict, "FULL")


class TestCliSmoke(unittest.TestCase):
    def test_cli_example_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Unity Care Hospital (DEMO)", result.stdout)
        self.assertIn("AVAILABLE", result.stdout)
        self.assertIn("DEMO data", result.stdout)

    def test_cli_example_json_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example", "--json"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertTrue(data["demo"])
        self.assertEqual(data["bed_type"], "icu")
        self.assertEqual(data["available_count"], 2)
        self.assertTrue(all(r["demo"] for r in data["results"]))

    def test_cli_direct_flags_run(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--bed-type", "general", "--distance", "10"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("General ward bed", result.stdout)
        self.assertIn("Unity Care Hospital (DEMO)", result.stdout)

    def test_cli_invalid_bed_type_fails(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--bed-type", "dialysis"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
