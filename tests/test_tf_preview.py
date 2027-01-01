import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tf_preview import (
    comment_body,
    leftover_numbers,
    main,
    number_from_key,
    require_image,
    state_key,
)


class PreviewTests(unittest.TestCase):
    def test_state_key_uses_the_pull_request_number(self):
        self.assertEqual(state_key(16), "flowtify-pr-16.tfstate")
        self.assertEqual(number_from_key("flowtify-pr-16.tfstate"), 16)

    def test_rejects_a_tag_and_a_bad_number(self):
        with self.assertRaises(ValueError):
            require_image("ghcr.io/jasrmg/flowtify:v1.1.0")
        with self.assertRaises(ValueError):
            state_key(0)

    def test_comment_holds_the_live_url_or_says_removed(self):
        live = comment_body("sirius-flowtify-preview", 16, url="https://preview.example")
        self.assertIn("<!-- sirius-flowtify-preview -->", live)
        self.assertIn("status: live", live)
        self.assertIn("https://preview.example", live)
        gone = comment_body("sirius-flowtify-preview", 16, removed=True)
        self.assertIn("status: removed", gone)
        self.assertNotIn("url:", gone)

    def test_leftovers_are_closed_preview_states(self):
        self.assertEqual(
            leftover_numbers(
                ["flowtify-pr-16.tfstate", "workloads/flowtify/dev.tfstate", "flowtify-pr-17.tfstate"],
                [17],
            ),
            [16],
        )


class MainTests(unittest.TestCase):
    def run_main(self, argv, environ=None):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, environ or {}, clear=False), redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_apply_rejects_an_image_tag(self):
        code, _, err = self.run_main(
            ["--action", "apply", "--image", "ghcr.io/jasrmg/flowtify:v1.1.0", "--pull-request-number", "16"]
        )
        self.assertEqual(code, 1)
        self.assertIn("digest", err)

    def test_prints_the_state_key(self):
        code, out, _ = self.run_main(["--state-key", "--pull-request-number", "16"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "flowtify-pr-16.tfstate")

    def test_require_settings_fails_when_ids_are_missing(self):
        code, _, err = self.run_main(
            ["--require-settings"],
            {
                "AZURE_CLIENT_ID": "",
                "AZURE_TENANT_ID": "",
                "AZURE_SUBSCRIPTION_ID": "",
                "BACKEND_RESOURCE_GROUP": "",
                "BACKEND_STORAGE_ACCOUNT": "",
                "BACKEND_CONTAINER": "",
            },
        )
        self.assertEqual(code, 1)
        self.assertIn("azure_client_id", err)

    def test_require_settings_passes_when_ids_are_present(self):
        code, _, err = self.run_main(
            ["--require-settings"],
            {
                "AZURE_CLIENT_ID": "client",
                "AZURE_TENANT_ID": "tenant",
                "AZURE_SUBSCRIPTION_ID": "subscription",
                "BACKEND_RESOURCE_GROUP": "rg-state",
                "BACKEND_STORAGE_ACCOUNT": "ststate",
                "BACKEND_CONTAINER": "tfstate",
            },
        )
        self.assertEqual(code, 0)
        self.assertEqual(err, "")

    def test_prints_leftover_numbers(self):
        code, out, _ = self.run_main(
            [
                "--leftovers",
                json.dumps(["flowtify-pr-16.tfstate", "flowtify-pr-17.tfstate"]),
                "--open-prs",
                json.dumps([17]),
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [16])


if __name__ == "__main__":
    unittest.main()
