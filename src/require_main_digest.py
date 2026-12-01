"""Accept an image digest only when a main build pushed it.

The package version name from GitHub is the digest. A main build tag looks
like v0.1.0-build45-abcdef0. A pull-request tag does not qualify.
"""

import json
import re
import sys

BUILD_TAG = re.compile(r"^v\d+\.\d+\.\d+-build\d+-[0-9a-f]{7}$")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


def flatten(payload):
    """Accept one versions list, or a list of pages from gh --slurp."""
    if not payload:
        return []
    if isinstance(payload[0], list):
        versions = []
        for page in payload:
            versions.extend(page)
        return versions
    return payload


def from_main_build(versions, digest):
    """Return True when digest belongs to a version tagged by the main build."""
    bare = digest[7:]
    for version in versions:
        name = version.get("name") or ""
        tags = ((version.get("metadata") or {}).get("container") or {}).get("tags") or []
        names = {name, name.removeprefix("sha256:")}
        if digest not in names and bare not in names:
            continue
        if any(BUILD_TAG.fullmatch(tag) for tag in tags):
            return True
    return False


def main(argv):
    if len(argv) != 2 or not DIGEST.fullmatch(argv[1]):
        sys.stderr.write("image_digest must look like sha256 and 64 hex characters\n")
        return 1
    versions = flatten(json.load(sys.stdin))
    if not from_main_build(versions, argv[1]):
        sys.stderr.write("digest was not pushed by the main build\n")
        return 1
    print("digest is from the main build")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
