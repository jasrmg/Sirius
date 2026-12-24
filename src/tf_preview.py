"""prepare preview state keys, inputs, and the pull request comment"""

import argparse
import json
import os
import re
import sys
import urllib.error

from tf_azure import missing_settings
from tf_plan_comment import marker_text, upsert_comment

IMAGE = re.compile(r"^.+@sha256:[0-9a-f]{64}$")
STATE_KEY = re.compile(r"^flowtify-pr-([1-9][0-9]*)\.tfstate$")
DEFAULT_MARKER = "sirius-flowtify-preview"
DESTROY_IMAGE = "ghcr.io/jasrmg/flowtify@sha256:" + ("0" * 64)
ACTIONS = {"apply", "destroy", "cleanup"}


def preview_number(value):
    """return the pull request number as a positive integer"""
    text = str(value or "").strip()
    if not re.fullmatch(r"[1-9][0-9]*", text):
        raise ValueError("pull_request_number must be a whole number of 1 or more")
    return int(text)


def state_key(number):
    """return the blob key for one preview"""
    return f"flowtify-pr-{preview_number(number)}.tfstate"


def number_from_key(key):
    """return the pull request number stored in a preview state key"""
    match = STATE_KEY.fullmatch((key or "").strip())
    if not match:
        raise ValueError(f"{key}: not a preview state key")
    return int(match.group(1))


def require_image(image):
    """fail when the image is not pinned by digest"""
    text = (image or "").strip()
    if not IMAGE.fullmatch(text):
        raise ValueError("image must be pinned by a sha256 digest")
    return text


def comment_body(marker, number, url="", removed=False):
    """return the one preview comment for a pull request"""
    parts = [marker_text(marker or DEFAULT_MARKER), "", "## Flowtify preview", ""]
    parts.append(f"pull request: {preview_number(number)}")
    if removed:
        parts.append("status: removed")
    else:
        if not (url or "").startswith("https://"):
            raise ValueError("preview url must be an https address")
        parts.append("status: live")
        parts.append(f"url: {url}")
    return "\n".join(parts) + "\n"


def leftover_numbers(keys, open_numbers):
    """return preview numbers whose pull request is no longer open"""
    open_set = {preview_number(item) for item in open_numbers}
    found = []
    for key in keys:
        try:
            number = number_from_key(key)
        except ValueError:
            continue
        if number not in open_set and number not in found:
            found.append(number)
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description="prepare a flowtify preview run")
    parser.add_argument("--action", default="", help="apply, destroy, or cleanup")
    parser.add_argument("--pull-request-number", default="", help="pull request number")
    parser.add_argument("--image", default="", help="image pinned by digest")
    parser.add_argument("--state-key", action="store_true", help="print the preview state key")
    parser.add_argument("--require-settings", action="store_true", help="fail when azure settings are empty")
    parser.add_argument("--comment-url", default="", help="live preview url for the comment")
    parser.add_argument("--removed", action="store_true", help="write the removed comment")
    parser.add_argument("--write-comment", action="store_true", help="create or update the preview comment")
    parser.add_argument("--leftovers", default="", help="json list of state blob names")
    parser.add_argument("--open-prs", default="", help="json list of open pull request numbers")
    parser.add_argument("--destroy-image", action="store_true", help="print the placeholder image used for destroy")
    args = parser.parse_args(argv)

    try:
        if args.action and args.action not in ACTIONS:
            raise ValueError("preview_action must be apply, destroy, or cleanup")
        if args.destroy_image:
            print(DESTROY_IMAGE)
            return 0
        if args.require_settings:
            missing = missing_settings(
                {
                    "azure_client_id": os.environ.get("AZURE_CLIENT_ID", ""),
                    "azure_tenant_id": os.environ.get("AZURE_TENANT_ID", ""),
                    "azure_subscription_id": os.environ.get("AZURE_SUBSCRIPTION_ID", ""),
                    "backend_resource_group": os.environ.get("BACKEND_RESOURCE_GROUP", ""),
                    "backend_storage_account": os.environ.get("BACKEND_STORAGE_ACCOUNT", ""),
                    "backend_container": os.environ.get("BACKEND_CONTAINER", ""),
                }
            )
            if missing:
                raise ValueError("missing azure settings: " + ", ".join(missing))
        if args.state_key:
            print(state_key(args.pull_request_number))
            return 0
        if args.leftovers:
            keys = json.loads(args.leftovers)
            open_prs = json.loads(args.open_prs or "[]")
            print(json.dumps(leftover_numbers(keys, open_prs)))
            return 0
        if args.write_comment:
            marker = os.environ.get("COMMENT_MARKER", DEFAULT_MARKER)
            body = comment_body(
                marker,
                args.pull_request_number,
                url=args.comment_url,
                removed=args.removed,
            )
            repo = os.environ.get("GITHUB_REPOSITORY", "")
            token = os.environ.get("GITHUB_TOKEN", "")
            if not repo or not token:
                raise ValueError("GITHUB_REPOSITORY and GITHUB_TOKEN are required")
            upsert_comment(repo, str(preview_number(args.pull_request_number)), token, marker, body)
            return 0
        if args.action == "apply":
            require_image(args.image)
            preview_number(args.pull_request_number)
        elif args.action == "destroy":
            preview_number(args.pull_request_number)
        elif args.image:
            print(require_image(args.image))
        return 0
    except (ValueError, json.JSONDecodeError, urllib.error.HTTPError) as error:
        sys.stderr.write(str(error) + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
