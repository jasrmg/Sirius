import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from require_main_digest import flatten, from_main_build

DIGEST = "sha256:" + "ab" * 32


def version(name, tags):
    return {"name": name, "metadata": {"container": {"tags": tags}}}


class DigestTests(unittest.TestCase):
    def test_main_build_tag_is_accepted(self):
        versions = [version(DIGEST, ["v0.1.0-build45-abcdef0"])]
        self.assertTrue(from_main_build(versions, DIGEST))

    def test_pull_request_tag_is_rejected(self):
        versions = [version(DIGEST, ["v0.1.0-pr12-abcdef0"])]
        self.assertFalse(from_main_build(versions, DIGEST))

    def test_name_without_sha256_prefix(self):
        versions = [version("ab" * 32, ["v0.1.1-build2-abcdef0"])]
        self.assertTrue(from_main_build(versions, DIGEST))

    def test_pages_are_flattened(self):
        pages = [
            [version("sha256:" + "cd" * 32, ["v0.1.0-build1-abcdef0"])],
            [version(DIGEST, ["v0.2.0-build9-abcdef0"])],
        ]
        self.assertTrue(from_main_build(flatten(pages), DIGEST))


if __name__ == "__main__":
    unittest.main()
