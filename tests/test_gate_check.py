import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gate_check import main, problems


class GateTests(unittest.TestCase):
    def test_all_success_passes(self):
        self.assertEqual(problems({"build": "success", "test": "success"}, set()), [])

    def test_failed_build_fails_even_when_test_is_skipped(self):
        results = {"build": "failure", "test": "skipped"}
        found = problems(results, set())
        self.assertEqual(len(found), 2)
        self.assertIn("build finished as failure", found)

    def test_skipped_passes_only_when_allowed(self):
        results = {"build": "success", "test": "skipped"}
        self.assertEqual(problems(results, {"test"}), [])
        self.assertEqual(problems(results, set()), ["test finished as skipped"])

    def test_cancelled_fails(self):
        self.assertEqual(problems({"build": "cancelled"}, {"build"}), ["build finished as cancelled"])

    def test_empty_result_fails(self):
        self.assertEqual(problems({"build": ""}, set()), ["build finished as unknown"])

    def test_main_exit_codes(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["build=success", "test=skipped", "--may-skip", "test"]), 0)
            self.assertEqual(main(["build=failure", "test=skipped", "--may-skip", "test"]), 1)

    def test_main_rejects_a_bad_argument(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main(["build"])


if __name__ == "__main__":
    unittest.main()
