import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tf_plan_comment import build_body, clip, find_comment, load_sections, marker_text, plan_summary


class CommentTests(unittest.TestCase):
    def test_marker_defaults_when_empty(self):
        self.assertEqual(marker_text(""), "<!-- sirius-terraform-plan -->")
        self.assertEqual(marker_text("sirius-flowtify-preview"), "<!-- sirius-flowtify-preview -->")

    def test_one_comment_holds_every_folder(self):
        body = build_body(
            "sirius-terraform-plan",
            [
                {
                    "directory": "platform/dev",
                    "status": "changes",
                    "summary": "Plan: 1 to add, 0 to change, 0 to destroy.",
                    "body": "resource will be created",
                }
            ],
        )
        self.assertIn("<!-- sirius-terraform-plan -->", body)
        self.assertIn("platform/dev", body)
        self.assertIn("Plan: 1 to add, 0 to change, 0 to destroy.", body)
        self.assertEqual(body.count("## Terraform plan"), 1)

    def test_long_plans_are_truncated(self):
        text = "a" * 70000
        clipped = clip(text, 60000)
        self.assertLessEqual(len(clipped), 60000)
        self.assertIn("truncated", clipped)

    def test_summary_reads_the_plan_line(self):
        text = "updating\nPlan: 2 to add, 1 to change, 0 to destroy.\n"
        self.assertEqual(plan_summary(text), "Plan: 2 to add, 1 to change, 0 to destroy.")

    def test_finds_the_existing_marker_comment(self):
        comments = [
            {"id": 1, "body": "hello"},
            {"id": 2, "body": "<!-- sirius-terraform-plan -->\nold plan"},
        ]
        found = find_comment(comments, "sirius-terraform-plan")
        self.assertEqual(found["id"], 2)

    def test_load_sections_reads_json_artifacts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "platform-dev.json"
            path.write_text(
                json.dumps(
                    {
                        "directory": "platform/dev",
                        "status": "ok",
                        "body": "No changes. Your infrastructure matches the configuration.\n",
                    }
                ),
                encoding="utf-8",
            )
            sections = load_sections(folder)
        self.assertEqual(sections[0]["directory"], "platform/dev")
        self.assertTrue(sections[0]["summary"].startswith("No changes."))


if __name__ == "__main__":
    unittest.main()
