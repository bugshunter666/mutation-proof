"""The published numbers have to be the numbers in the files.

Each results-*.json is the record of one run. These tests check that every record
is internally consistent and that the score in it is the score the counts give.
A number that cannot be recomputed from its own counts does not belong in a README.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = sorted(ROOT.glob("results-*.json"))


class ResultFileTests(unittest.TestCase):
    def test_there_are_results_to_check(self):
        self.assertGreaterEqual(len(RESULTS), 9, f"only found {len(RESULTS)} result files")

    def test_every_result_is_consistent(self):
        for path in RESULTS:
            with self.subTest(file=path.name):
                record = json.loads(path.read_text())
                for key in ("project", "package", "mutants", "killed", "survived", "errors",
                            "score_percent", "survivors"):
                    self.assertIn(key, record, f"{path.name} has no {key}")
                self.assertEqual(
                    record["killed"] + record["survived"] + record["errors"],
                    record["mutants"],
                    f"{path.name}: killed + survived + errors is not mutants",
                )
                self.assertEqual(
                    len(record["survivors"]),
                    record["survived"],
                    f"{path.name}: the survivor list does not match the survivor count",
                )
                measured = record["killed"] + record["survived"]
                expected = round(100.0 * record["killed"] / measured, 1) if measured else 0.0
                self.assertEqual(
                    record["score_percent"],
                    expected,
                    f"{path.name}: score is {record['score_percent']} but the counts give {expected}",
                )

    def test_the_file_name_matches_the_project(self):
        for path in RESULTS:
            with self.subTest(file=path.name):
                record = json.loads(path.read_text())
                self.assertEqual(path.name, f"results-{record['project']}.json")


if __name__ == "__main__":
    unittest.main()
