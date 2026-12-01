import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from policy_check import check_text, check_workflows

CHECKOUT = "actions/checkout@11d5960a326750d5838078e36cf38b85af677262"


class PolicyTests(unittest.TestCase):
    def test_sirius_workflows_pass(self):
        directory = Path(__file__).resolve().parents[1] / ".github" / "workflows"
        self.assertEqual(check_workflows(directory), [])

    def test_unpinned_action_is_rejected(self):
        text = f"""
        permissions:
          contents: read
        jobs:
          check:
            steps:
              - uses: actions/checkout@v4
              - uses: {CHECKOUT}
        """
        errors = check_text(textwrap.dedent(text), "demo.yml")
        self.assertTrue(any("40-character SHA" in error for error in errors))

    def test_local_action_is_allowed(self):
        text = """
        permissions:
          contents: read
        steps:
          - uses: ./.github/actions/local
        """
        self.assertEqual(check_text(textwrap.dedent(text), "demo.yml"), [])

    def test_missing_or_broad_permissions_are_rejected(self):
        self.assertTrue(any("set permissions" in error for error in check_text("name: Demo\n", "demo.yml")))
        text = """
        permissions: write-all
        steps:
          - run: python3 -m unittest
        """
        errors = check_text(textwrap.dedent(text), "demo.yml")
        self.assertTrue(any("list each permission" in error for error in errors))

    def test_run_script_must_not_read_a_secret(self):
        text = """
        permissions:
          contents: read
        steps:
          - name: Show the token
            run: echo ${{ secrets.GITHUB_TOKEN }}
        """
        errors = check_text(textwrap.dedent(text), "demo.yml")
        self.assertTrue(any("must not read a secret" in error for error in errors))

    def test_secret_in_an_env_assignment_is_allowed(self):
        text = f"""
        permissions:
          contents: read
        steps:
          - uses: {CHECKOUT}
            env:
              TOKEN: ${{{{ secrets.GITHUB_TOKEN }}}}
            run: python3 -m unittest
        """
        self.assertEqual(check_text(textwrap.dedent(text), "demo.yml"), [])

    def test_directory_scan(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "check.yml").write_text(
                "permissions:\n  contents: read\n",
                encoding="utf-8",
            )
            self.assertEqual(check_workflows(path), [])


if __name__ == "__main__":
    unittest.main()
