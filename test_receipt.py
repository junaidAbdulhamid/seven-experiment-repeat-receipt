import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from receipt import compare, report, unique

HERE = Path(__file__).parent
DEMO = json.loads((HERE / "bookstore.json").read_text())

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(DEMO)

    def test_reproducible_delta(self):
        self.assertEqual(compare(self.data)[0], {"id":"same-receipt","status":"COMPARABLE","delta_pp":"+10.00"})

    def test_changed_split(self):
        self.assertEqual(compare(self.data)[1]["mismatches"], ["split", "seed"])

    def test_changed_seed(self):
        row = compare(self.data)[2]
        self.assertEqual(row["mismatches"], ["seed"])
        self.assertNotIn("delta_pp", row)

    def test_multiple_mismatches_stable(self):
        self.data["candidates"][2]["receipt"]["evaluator"] = "cat-v2"
        self.assertEqual(compare(self.data)[2]["mismatches"], ["evaluator", "seed"])

    def test_repeated_run_id_rejected(self):
        self.data["candidates"][0]["id"] = "baseline"
        with self.assertRaisesRegex(ValueError, "duplicate run id"):
            compare(self.data)

    def test_boolean_not_score(self):
        self.data["baseline"]["correct"] = True
        with self.assertRaisesRegex(ValueError, "correct"):
            compare(self.data)

    def test_more_correct_than_test_examples(self):
        self.data["candidates"][0]["correct"] = 21
        with self.assertRaisesRegex(ValueError, "correct"):
            compare(self.data)

    def test_zero_examples_rejected(self):
        self.data["baseline"]["receipt"]["examples"] = 0
        with self.assertRaisesRegex(ValueError, "example count"):
            compare(self.data)

    def test_duplicate_json_field(self):
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            json.loads('{"seed": 1, "seed": 2}', object_pairs_hook=unique)

    def test_repeat_gate_holds_changed_split_seed(self):
        self.assertEqual(report(self.data)["repeat_gate"],
                         {"status":"HOLD","observed_seeds":[7,8],"missing_seeds":[9]})

    def test_repeat_gate_accepts_expected_repeats(self):
        self.data["candidates"][1]["receipt"]["split"] = "holdout-v1"
        self.assertEqual(report(self.data)["repeat_gate"],
                         {"status":"COVERED","observed_seeds":[7,8,9],"missing_seeds":[]})

    def test_repeat_gate_duplicates_do_not_fill_missing_seed(self):
        self.data["candidates"][1]["receipt"] = copy.deepcopy(self.data["candidates"][2]["receipt"])
        self.assertEqual(report(self.data)["repeat_gate"]["missing_seeds"], [9])

    def test_repeat_gate_invalid_schedule(self):
        self.data["expected_repeat_seeds"] = [True, 8]
        with self.assertRaisesRegex(ValueError, "expected repeat seeds"):
            report(self.data)

    def test_cli_exit_review(self):
        out = subprocess.run([sys.executable, str(HERE/"receipt.py"), str(HERE/"bookstore.json")],
                             capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 1)
        self.assertEqual(json.loads(out.stdout), report(self.data))

    def test_cli_exit_all_comparable(self):
        self.data["candidates"] = self.data["candidates"][:1]
        self.data.pop("expected_repeat_seeds")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "valid.json"
            path.write_text(json.dumps(self.data))
            result = subprocess.run([sys.executable, str(HERE/"receipt.py"), str(path)], capture_output=True, check=False)
        self.assertEqual(result.returncode, 0)

    def test_cli_exit_bad_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = subprocess.run([sys.executable, str(HERE/"receipt.py"), str(Path(tmp)/"missing.json")],
                                 capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 2)
        self.assertIn("error", json.loads(out.stdout))

if __name__ == "__main__":
    unittest.main()
