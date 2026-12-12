import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from android_dist import apk_path, main, problems

APP_ID = "1:123456789012:android:abcdef0123456789"


class ProblemTests(unittest.TestCase):
    def test_known_good_request_has_no_problems(self):
        self.assertEqual(problems("dev", APP_ID, "juan-dev"), [])

    def test_flavor_group_and_app_id_are_checked(self):
        found = problems("Dev", "app-id", "juan dev")
        self.assertEqual(len(found), 3)

    def test_flavor_rejects_path_characters(self):
        self.assertTrue(problems("../dev", APP_ID, "juan-dev"))

    def test_apk_path_uses_the_flavor(self):
        self.assertEqual(
            apk_path("qat"),
            "build/app/outputs/flutter-apk/app-qat-release.apk",
        )


class MainTests(unittest.TestCase):
    def test_prints_the_apk_path(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--flavor", "dev", "--app-id", APP_ID, "--group", "juan-dev"])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().strip(), apk_path("dev"))
        self.assertEqual(err.getvalue(), "")

    def test_bad_input_fails_without_a_path(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--flavor", "dev", "--app-id", "nope", "--group", "juan-dev"])
        self.assertEqual(code, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("firebase app id", err.getvalue())
