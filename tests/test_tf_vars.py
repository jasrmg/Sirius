import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tf_vars import main, tf_var_name


class NameTests(unittest.TestCase):
    def test_adds_the_terraform_prefix_once(self):
        self.assertEqual(tf_var_name("image"), "TF_VAR_image")
        self.assertEqual(tf_var_name("TF_VAR_image"), "TF_VAR_image")


class MainTests(unittest.TestCase):
    def run_main(self, environ):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(environ)
        return code, out.getvalue(), err.getvalue()

    def test_writes_tf_var_and_never_prints_the_value(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "env"
            environ = {
                "SECRET_NAMES": "image,firebase_api_key",
                "SECRETS_JSON": json.dumps(
                    {"image": "ghcr.io/example/app@sha256:" + ("a" * 64), "firebase_api_key": "secret-value"}
                ),
                "GITHUB_ENV": str(path),
            }
            code, out, err = self.run_main(environ)
            written = path.read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertIn("TF_VAR_image", written)
        self.assertIn("TF_VAR_firebase_api_key", written)
        self.assertIn("secret-value", written)
        self.assertNotIn("secret-value", out + err)

    def test_missing_secret_fails_without_the_value(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "env"
            code, _, err = self.run_main(
                {"SECRET_NAMES": "image", "SECRETS_JSON": "{}", "GITHUB_ENV": str(path)}
            )
            self.assertFalse(path.exists())
        self.assertEqual(code, 1)
        self.assertIn("image", err)


if __name__ == "__main__":
    unittest.main()
