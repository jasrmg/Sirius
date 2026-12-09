"""Next release number and image tag from commit subjects.

The latest exact tag vX.Y.Z is the current release. Subjects since that tag
are scored once: a breaking change bumps the major, feat bumps the minor,
and fix or perf bumps the patch. The other conventional types (refactor, build,
ci, docs, style, test, chore, revert) give no bump, and ref is kept as an alias
of refactor. The highest bump wins. With no tag yet, the version is 0.1.0 and
older subjects are ignored.

The image tag is v<version>-pr<number>-<short-sha> on a pull request and
v<version>-build<run-number>-<short-sha> on main. The short sha is 7 characters.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

RELEASE_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
SUBJECT = re.compile(
    r"^(feat|fix|perf|refactor|ref|build|ci|docs|style|test|chore|revert)"
    r"(\([^)]*\))?(!)?: "
)
BREAKING_FOOTER = re.compile(r"^BREAKING[ -]CHANGE: ", re.MULTILINE)
BUMPS = {"feat": "minor", "fix": "patch", "perf": "patch"}
RANK = {"none": 0, "patch": 1, "minor": 2, "major": 3}


def classify(message):
    """Return none, patch, minor, or major for one commit message."""
    subject, _, body = message.partition("\n")
    match = SUBJECT.match(subject.strip())
    if BREAKING_FOOTER.search(body) or (match and match.group(3)):
        return "major"
    if not match:
        return "none"
    return BUMPS.get(match.group(1), "none")


def next_version(current, messages):
    """Return the next X.Y.Z. current is None when the repo has no release tag."""
    if current is None:
        return "0.1.0"
    major, minor, patch = _parse(current)
    highest = "none"
    for message in messages:
        kind = classify(message)
        if RANK[kind] > RANK[highest]:
            highest = kind
    if highest == "major":
        return f"{major + 1}.0.0"
    if highest == "minor":
        return f"{major}.{minor + 1}.0"
    if highest == "patch":
        return f"{major}.{minor}.{patch + 1}"
    return f"{major}.{minor}.{patch}"


def image_tag(version, event, number, sha):
    """Return the image tag. event is 'pr' or 'build'."""
    _parse(version)
    if event not in ("pr", "build"):
        raise ValueError("event must be pr or build")
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        raise ValueError("number must be a positive integer")
    short = sha.strip().lower()
    if not re.fullmatch(r"[0-9a-f]{7,40}", short):
        raise ValueError("sha must be 7 to 40 hex characters")
    return f"v{version}-{event}{number}-{short[:7]}"


def current_version(repo):
    """Return the latest X.Y.Z release, or an empty string when no tag exists."""
    tag = latest_release_tag(repo)
    if tag is None:
        return ""
    return tag[1:]


def version_from_repo(repo):
    """Read tags and commits in repo and return the next X.Y.Z."""
    tag = latest_release_tag(repo)
    if tag is None:
        return next_version(None, [])
    current = tag[1:]
    messages = commit_messages(repo, tag)
    return next_version(current, messages)


def latest_release_tag(repo):
    """Highest vX.Y.Z tag. Image tags such as v0.1.0-pr1-abcdef0 are skipped."""
    output = _git(repo, "tag", "--list", "v*")
    best = None
    best_key = None
    for line in output.splitlines():
        name = line.strip()
        match = RELEASE_TAG.match(name)
        if not match:
            continue
        key = tuple(int(part) for part in match.groups())
        if best_key is None or key > best_key:
            best = name
            best_key = key
    return best


def commit_messages(repo, tag):
    output = _git(repo, "log", f"{tag}..HEAD", "--format=%B%x1e")
    return [item.strip("\n") for item in output.split("\x1e") if item.strip()]


def _parse(current):
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", current)
    if not match:
        raise ValueError(f"version must be X.Y.Z, got {current!r}")
    return tuple(int(part) for part in match.groups())


def _git(repo, *args):
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def main(argv=None):
    parser = argparse.ArgumentParser(description="Print the next version or image tag.")
    parser.add_argument("--current", action="store_true", help="Print the latest X.Y.Z release.")
    parser.add_argument("--event", choices=("pr", "build"))
    parser.add_argument("--number", type=int)
    parser.add_argument("--sha")
    args = parser.parse_args(argv)
    if args.current:
        print(current_version(Path.cwd()))
        return
    version = version_from_repo(Path.cwd())
    given = (args.event, args.number, args.sha)
    if given == (None, None, None):
        print(version)
        return
    if None in given:
        parser.error("pass --event, --number, and --sha together")
    print(image_tag(version, args.event, args.number, args.sha))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.stderr.write(error.stderr or "git failed\n")
        sys.exit(1)
