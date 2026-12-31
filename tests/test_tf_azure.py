import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tf_azure import main, parse_directories, require_override_dirs, state_key


class DirectoryTests(unittest.TestCase):
    def test_platform_folders_come_first(self):
        self.assertEqual(
            parse_directories("workloads/flowtify/dev, platform/prod, platform/dev"),
            ["platform/dev", "platform/prod", "workloads/flowtify/dev"],
        )

    def test_destroy_puts_platform_folders_last(self):
        self.assertEqual(
            parse_directories("platform/dev, workloads/flowtify/dev", destroy=True),
            ["workloads/flowtify/dev", "platform/dev"],
        )

    def test_modules_and_parent_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            parse_directories("modules/network")
        with self.assertRaises(ValueError):
            parse_directories("../platform/dev")

    def test_state_key_defaults_to_the_folder(self):
        self.assertEqual(state_key("platform/dev"), "platform/dev.tfstate")
        self.assertEqual(state_key("platform/dev", "flowtify-pr-12.tfstate"), "flowtify-pr-12.tfstate")

    def test_override_needs_one_folder(self):
        with self.assertRaises(ValueError):
            require_override_dirs(["platform/dev", "platform/prod"], "shared.tfstate")


class MainTests(unittest.TestCase):
    def run_main(self, argv, environ=None):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, environ or {}, clear=False), redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_prints_a_json_list(self):
        code, out, _ = self.run_main(["--directories", "platform/dev"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), ["platform/dev"])

    def test_destroy_prints_workloads_before_platform(self):
        code, out, _ = self.run_main(
            ["--directories", "platform/dev,workloads/flowtify/dev", "--destroy"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), ["workloads/flowtify/dev", "platform/dev"])

    def test_require_settings_fails_when_ids_are_missing(self):
        code, _, err = self.run_main(
            ["--directories", "platform/dev", "--require-settings"],
            {
                "AZURE_CLIENT_ID": "",
                "AZURE_PLAN_CLIENT_ID": "",
                "AZURE_APPLY_CLIENT_ID": "",
                "AZURE_TENANT_ID": "",
                "AZURE_SUBSCRIPTION_ID": "",
                "BACKEND_RESOURCE_GROUP": "",
                "BACKEND_STORAGE_ACCOUNT": "",
                "BACKEND_CONTAINER": "",
            },
        )
        self.assertEqual(code, 1)
        self.assertIn("azure_plan_client_id", err)
        self.assertIn("azure_apply_client_id", err)

    def test_require_settings_accepts_split_client_ids(self):
        code, out, err = self.run_main(
            ["--directories", "platform/dev", "--require-settings"],
            {
                "AZURE_CLIENT_ID": "",
                "AZURE_PLAN_CLIENT_ID": "plan-client",
                "AZURE_APPLY_CLIENT_ID": "apply-client",
                "AZURE_TENANT_ID": "tenant",
                "AZURE_SUBSCRIPTION_ID": "subscription",
                "BACKEND_RESOURCE_GROUP": "rg-carina-tfstate",
                "BACKEND_STORAGE_ACCOUNT": "stcarinatfstate",
                "BACKEND_CONTAINER": "tfstate",
            },
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), ["platform/dev"])

    def test_require_settings_still_accepts_one_client_id(self):
        code, out, err = self.run_main(
            ["--directories", "platform/dev", "--require-settings"],
            {
                "AZURE_CLIENT_ID": "shared-client",
                "AZURE_PLAN_CLIENT_ID": "",
                "AZURE_APPLY_CLIENT_ID": "",
                "AZURE_TENANT_ID": "tenant",
                "AZURE_SUBSCRIPTION_ID": "subscription",
                "BACKEND_RESOURCE_GROUP": "rg-carina-tfstate",
                "BACKEND_STORAGE_ACCOUNT": "stcarinatfstate",
                "BACKEND_CONTAINER": "tfstate",
            },
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), ["platform/dev"])


if __name__ == "__main__":
    unittest.main()
