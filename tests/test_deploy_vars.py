import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from deploy_vars import main, parse_names, select, write_env


class NameTests(unittest.TestCase):
    def test_commas_spaces_and_repeats(self):
        self.assertEqual(parse_names("A, B  C,A\n D"), ["A", "B", "C", "D"])

    def test_empty_text_has_no_names(self):
        self.assertEqual(parse_names("  "), [])


class SelectTests(unittest.TestCase):
    def test_returns_only_the_named_values(self):
        values, errors = select({"TOKEN": "x", "OTHER": "y"}, ["TOKEN"])
        self.assertEqual(values, {"TOKEN": "x"})
        self.assertEqual(errors, [])

    def test_missing_and_empty_secrets_are_errors_without_values(self):
        values, errors = select({"EMPTY": ""}, ["NOPE", "EMPTY"])
        self.assertEqual(values, {})
        self.assertEqual(len(errors), 2)

    def test_reserved_and_bad_names_are_refused(self):
        secrets = {"GITHUB_TOKEN": "token-value", "PATH": "path-value", "bad-name": "bad-value"}
        values, errors = select(secrets, ["GITHUB_TOKEN", "PATH", "bad-name"])
        self.assertEqual(values, {})
        self.assertEqual(len(errors), 3)
        for secret in secrets.values():
            self.assertFalse(any(secret in error for error in errors))


class WriteTests(unittest.TestCase):
    def test_multiline_value_gets_a_safe_delimiter(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "env"
            write_env(path, {"KEY": "line one\nline two"})
            lines = path.read_text(encoding="utf-8").splitlines()
        self.assertTrue(lines[0].startswith("KEY<<ghadelimiter_"))
        self.assertEqual(lines[1:3], ["line one", "line two"])
        self.assertEqual(lines[3], lines[0].split("<<", 1)[1])


class MainTests(unittest.TestCase):
    def run_main(self, environ):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(environ)
        return code, out.getvalue(), err.getvalue()

    def test_no_names_is_a_no_op(self):
        code, out, _ = self.run_main({"SECRET_NAMES": ""})
        self.assertEqual(code, 0)
        self.assertIn("no deploy secrets", out)

    def test_writes_and_never_prints_the_value(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "env"
            environ = {
                "SECRET_NAMES": "VERCEL_TOKEN",
                "SECRETS_JSON": json.dumps({"VERCEL_TOKEN": "super-secret-value"}),
                "GITHUB_ENV": str(path),
            }
            code, out, err = self.run_main(environ)
            written = path.read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertIn("super-secret-value", written)
        self.assertNotIn("super-secret-value", out + err)

    def test_missing_secret_fails_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "env"
            environ = {
                "SECRET_NAMES": "VERCEL_TOKEN",
                "SECRETS_JSON": "{}",
                "GITHUB_ENV": str(path),
            }
            code, _, err = self.run_main(environ)
            self.assertFalse(path.exists())
        self.assertEqual(code, 1)
        self.assertIn("VERCEL_TOKEN", err)

    def test_bad_json_and_missing_env_file_fail(self):
        code, _, _ = self.run_main({"SECRET_NAMES": "A", "SECRETS_JSON": "{", "GITHUB_ENV": "x"})
        self.assertEqual(code, 1)
        code, _, _ = self.run_main({"SECRET_NAMES": "A", "SECRETS_JSON": "{}"})
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
