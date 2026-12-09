import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from semver_calc import classify, current_version, image_tag, next_version, version_from_repo


class ClassifyTests(unittest.TestCase):
    def test_feature_fix_and_ignored_types(self):
        self.assertEqual(classify("feat: add voyages"), "minor")
        self.assertEqual(classify("feat(seed): add voyages"), "minor")
        self.assertEqual(classify("fix: close the reset dialog"), "patch")
        self.assertEqual(classify("fix(api): close the reset dialog"), "patch")
        self.assertEqual(classify("perf: cache the lookup"), "patch")
        self.assertEqual(classify("perf(db): cache the lookup"), "patch")
        for subject in (
            "docs: note the flow",
            "test: cover login",
            "chore: tidy imports",
            "refactor: rename the helper",
            "ref: rename the helper",
            "ci: pin an action",
            "build: bump the base image",
            "style: format the file",
            "revert: undo the route change",
        ):
            self.assertEqual(classify(subject), "none", subject)

    def test_breaking_subject_or_footer(self):
        self.assertEqual(classify("feat!: drop the old route"), "major")
        self.assertEqual(classify("fix!: drop the old route"), "major")
        self.assertEqual(classify("refactor(api)!: drop the old route"), "major")
        message = "fix: adjust the payload\n\nBREAKING CHANGE: field id is gone\n"
        self.assertEqual(classify(message), "major")
        message = "fix: adjust the payload\n\nBREAKING-CHANGE: field id is gone\n"
        self.assertEqual(classify(message), "major")
        message = "chore: bump\n\nSigned-off-by: a\nBREAKING CHANGE: field id is gone\n"
        self.assertEqual(classify(message), "major")

    def test_breaking_text_outside_a_footer_does_not_bump(self):
        self.assertEqual(classify("docs: explain BREAKING CHANGE: lines"), "none")
        message = "docs: notes\n\nsee the BREAKING CHANGE: section\n"
        self.assertEqual(classify(message), "none")
        self.assertEqual(classify("feat: bump\n\nbreaking change: lowercase"), "minor")

    def test_plain_sentence_does_not_bump(self):
        self.assertEqual(classify("update firebase creds"), "none")


class NextVersionTests(unittest.TestCase):
    def test_no_tag_stays_at_the_baseline(self):
        self.assertEqual(next_version(None, ["feat: everything", "fix: too"]), "0.1.0")

    def test_each_bump_and_a_docs_only_history(self):
        self.assertEqual(next_version("0.1.0", ["fix: typo"]), "0.1.1")
        self.assertEqual(next_version("0.1.0", ["feat: voyages"]), "0.2.0")
        self.assertEqual(next_version("0.2.0", ["feat!: drop it"]), "1.0.0")
        self.assertEqual(next_version("0.1.0", ["docs: readme", "chore: ignore"]), "0.1.0")
        self.assertEqual(next_version("0.1.0", ["perf: faster", "docs: readme"]), "0.1.1")
        self.assertEqual(next_version("0.1.0", ["perf: faster", "feat: new"]), "0.2.0")

    def test_highest_bump_wins_once(self):
        messages = ["fix: one", "feat: two", "fix: three"]
        self.assertEqual(next_version("0.1.0", messages), "0.2.0")
        messages.append("fix!: break the client")
        self.assertEqual(next_version("0.1.0", messages), "1.0.0")

    def test_rejects_a_bad_current_version(self):
        with self.assertRaises(ValueError):
            next_version("v0.1.0", ["fix: typo"])


class ImageTagTests(unittest.TestCase):
    def test_pull_request_and_main_shapes(self):
        sha = "ab23c01deadbeef"
        self.assertEqual(image_tag("0.1.1", "pr", 123, sha), "v0.1.1-pr123-ab23c01")
        self.assertEqual(image_tag("0.1.1", "build", 123, sha), "v0.1.1-build123-ab23c01")

    def test_accepts_a_seven_character_sha(self):
        self.assertEqual(
            image_tag("0.1.0", "pr", 1, "abcdef0"),
            "v0.1.0-pr1-abcdef0",
        )

    def test_rejects_a_short_or_non_hex_sha(self):
        with self.assertRaises(ValueError):
            image_tag("0.1.0", "pr", 1, "abc")
        with self.assertRaises(ValueError):
            image_tag("0.1.0", "pr", 1, "ab23sh1")


class RepoTests(unittest.TestCase):
    def test_git_history(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            git(repo, "init", "-b", "main")
            git(repo, "config", "user.email", "test@example.com")
            git(repo, "config", "user.name", "Test")

            commit(repo, "feat: history before the first tag")
            self.assertEqual(version_from_repo(repo), "0.1.0")

            self.assertEqual(current_version(repo), "")
            git(repo, "tag", "v0.1.0")
            self.assertEqual(current_version(repo), "0.1.0")
            commit(repo, "docs: only notes")
            self.assertEqual(version_from_repo(repo), "0.1.0")

            commit(repo, "fix: a real bug")
            commit(repo, "feat: a real feature")
            git(repo, "tag", "v0.1.0-pr3-abc1234")
            self.assertEqual(version_from_repo(repo), "0.2.0")


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def commit(repo, message):
    path = repo / "notes.txt"
    path.write_text(message + "\n", encoding="utf-8")
    git(repo, "add", "notes.txt")
    git(repo, "commit", "-m", message)


if __name__ == "__main__":
    unittest.main()
