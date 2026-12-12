import io
import json
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from firebase_account import main, write_account

SECRET = "-----BEGIN PRIVATE KEY-----\nsecret-key-material\n-----END PRIVATE KEY-----\n"


def account(**overrides):
    data = {
        "type": "service_account",
        "project_id": "juan-by-juan",
        "client_email": "github-actions@juan-by-juan.iam.gserviceaccount.com",
        "private_key": SECRET,
    }
    data.update(overrides)
    return json.dumps(data)


class WriteTests(unittest.TestCase):
    def test_writes_the_json_and_keeps_it_private(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "account.json"
            error = write_account(account(), path)
            written = path.read_text(encoding="utf-8")
            mode = path.stat().st_mode
        self.assertIsNone(error)
        self.assertEqual(json.loads(written)["private_key"], SECRET)
        self.assertEqual(mode & 0o777, stat.S_IRUSR | stat.S_IWUSR)

    def test_empty_invalid_and_incomplete_json_fail_without_the_key(self):
        raw = account(client_email="")
        for value in ("", "   ", "not-json", "[]", raw):
            error = write_account(value, "unused.json")
            self.assertIsNotNone(error)
            self.assertNotIn("secret-key-material", error)


class MainTests(unittest.TestCase):
    def run_main(self, environ):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(environ)
        return code, out.getvalue(), err.getvalue()

    def test_writes_and_never_prints_the_key(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "account.json"
            code, out, err = self.run_main(
                {"FIREBASE_SERVICE_ACCOUNT": account(), "CREDENTIALS_PATH": str(path)}
            )
            written = path.read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(written)["private_key"], SECRET)
        self.assertNotIn("secret-key-material", out + err)

    def test_missing_path_fails(self):
        code, out, err = self.run_main({"FIREBASE_SERVICE_ACCOUNT": account()})
        self.assertEqual(code, 1)
        self.assertIn("CREDENTIALS_PATH", err)
        self.assertNotIn("secret-key-material", out + err)
