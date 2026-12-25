import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from verify import compare, read_json

ROOT = Path(__file__).resolve().parents[1]
ORDER = read_json(ROOT / "examples/order.json")


class VerificationTests(unittest.TestCase):
    def test_all_nine_allocations(self):
        accepted = []
        for mugs in range(9):
            items = {sku: n for sku, n in {"mug": mugs, "pen": 8 - mugs}.items() if n}
            with self.subTest(mugs=mugs):
                result = compare(ORDER, {"items": items, "total": 8})
                self.assertEqual(result["decision"], "ACCEPT" if mugs == 5 else "REJECT")
                if result["decision"] == "ACCEPT":
                    accepted.append(mugs)
        self.assertEqual(accepted, [5])

    def test_both_discrepancies_reported(self):
        self.assertEqual(compare(ORDER, {"items": {"mug": 4, "pen": 4}, "total": 8})["differences"],
                         [{"sku": "mug", "expected": 5, "reported": 4},
                          {"sku": "pen", "expected": 3, "reported": 4}])

    def test_duplicate_source_line_stops(self):
        order = copy.deepcopy(ORDER)
        order["lines"].append(order["lines"][0])
        self.assertEqual(compare(order, {"items": {}, "total": 0})["decision"], "STOP")

    def test_wrong_report_types(self):
        for bad in ("5", True, -1, 0, 5.0):
            with self.subTest(bad=bad):
                self.assertEqual(compare(ORDER, {"items": {"mug": bad, "pen": 3}, "total": 8})["decision"], "REJECT")

    def test_extra_item(self):
        result = compare(ORDER, {"items": {"mug": 5, "pen": 3, "hat": 1}, "total": 9})
        self.assertEqual(result["decision"], "REJECT")
        self.assertEqual(result["differences"], [{"sku": "hat", "expected": 0, "reported": 1}])

    def test_cancelled_line_excluded(self):
        result = compare(ORDER, {"items": {"mug": 5, "pen": 3, "bag": 4}, "total": 12})
        self.assertEqual(result["decision"], "REJECT")
        self.assertEqual(result["differences"], [{"sku": "bag", "expected": 0, "reported": 4}])

    def test_declared_total_conflict(self):
        self.assertEqual(compare(ORDER, {"items": {"mug": 5, "pen": 3}, "total": 9})["decision"], "REJECT")

    def test_unknown_status_stops(self):
        order = copy.deepcopy(ORDER)
        order["lines"][0]["status"] = "pending"
        self.assertEqual(compare(order, {"items": {}, "total": 0})["decision"], "STOP")

    def test_valid_empty_order(self):
        self.assertEqual(compare({"lines": []}, {"items": {}, "total": 0})["decision"], "ACCEPT")

    def run_cli(self, order, report):
        result = subprocess.run([sys.executable, "-B", str(ROOT / "verify.py"), str(order), str(report)],
                                capture_output=True, text=True, check=False)
        return result.returncode, json.loads(result.stdout)["decision"]

    def test_cli_good_and_wrong(self):
        self.assertEqual(self.run_cli(ROOT / "examples/order.json", ROOT / "examples/correct.json"), (0, "ACCEPT"))
        self.assertEqual(self.run_cli(ROOT / "examples/order.json", ROOT / "examples/wrong.json"), (1, "REJECT"))

    def test_cli_malformed_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as path:
            invalid = Path(path) / "bad.json"
            for bad in ('{"lines":', '{"lines": [], "lines": []}'):
                invalid.write_text(bad, encoding="utf-8")
                self.assertEqual(self.run_cli(invalid, ROOT / "examples/correct.json"), (2, "STOP"))
            for bad in ('{"items":', '{"items": {"mug": 1, "mug": 5}, "total": 8}'):
                invalid.write_text(bad, encoding="utf-8")
                self.assertEqual(self.run_cli(ROOT / "examples/order.json", invalid), (1, "REJECT"))


if __name__ == "__main__":
    unittest.main()
