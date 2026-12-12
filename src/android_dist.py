"""Checks an Android App Distribution request and names the apk to upload."""

import argparse
import re
import sys

FLAVOR = re.compile(r"^[a-z][a-z0-9_]*$")
APP_ID = re.compile(r"^1:[0-9]+:android:[0-9a-f]+$")
GROUP = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def problems(flavor, app_id, group):
    """Return one message for every input that cannot be passed to the build."""
    found = []
    if not FLAVOR.fullmatch(flavor or ""):
        found.append("flavor must be a lowercase name")
    if not APP_ID.fullmatch(app_id or ""):
        found.append("firebase app id must look like 1:<number>:android:<hex>")
    if not GROUP.fullmatch(group or ""):
        found.append("tester group must be a group name")
    return found


def apk_path(flavor):
    """Return the apk path Flutter writes for a release build of flavor."""
    return f"build/app/outputs/flutter-apk/app-{flavor}-release.apk"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check an Android distribution request.")
    parser.add_argument("--flavor", required=True)
    parser.add_argument("--app-id", required=True)
    parser.add_argument("--group", required=True)
    args = parser.parse_args(argv)
    found = problems(args.flavor, args.app_id, args.group)
    if found:
        sys.stderr.write("\n".join(found) + "\n")
        return 1
    print(apk_path(args.flavor))
    return 0


if __name__ == "__main__":
    sys.exit(main())
