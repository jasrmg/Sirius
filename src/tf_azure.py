"""parse azure terraform directories and state keys for the workflow"""

import argparse
import json
import os
import re
import sys

DIRECTORY = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")
STATE_KEY = re.compile(r"^[A-Za-z0-9._/-]+\.tfstate$")


def parse_directories(text, destroy=False):
    """return the caller directory list, platform folders first, or last when destroying"""
    found = []
    for item in re.split(r"[,\s]+", (text or "").strip()):
        if item and item not in found:
            found.append(item)
    errors = []
    for item in found:
        if item.startswith("modules/") or item == "modules":
            errors.append(f"{item}: modules are checked offline and have no state")
        elif not DIRECTORY.fullmatch(item) or ".." in item.split("/"):
            errors.append(f"{item}: not a relative terraform folder")
    if errors:
        raise ValueError("\n".join(errors))
    platform = sorted(item for item in found if item == "platform" or item.startswith("platform/"))
    rest = sorted(item for item in found if item not in platform)
    ordered = platform + rest
    if destroy:
        return list(reversed(ordered))
    return ordered


def state_key(directory, override=""):
    """return the blob key for one folder, or the override when one folder is planned"""
    override = (override or "").strip()
    if override:
        if not STATE_KEY.fullmatch(override) or ".." in override.split("/"):
            raise ValueError(f"{override}: state key must be a relative .tfstate blob name")
        return override
    if not directory or directory == ".":
        return "root.tfstate"
    return f"{directory}.tfstate"


def require_override_dirs(directories, override):
    """a custom state key is only safe when the run touches one folder"""
    if (override or "").strip() and len(directories) != 1:
        raise ValueError("state_key needs exactly one azure directory")


def missing_settings(values):
    """return the names of empty azure settings"""
    return [name for name, value in values.items() if not str(value or "").strip()]


def main(argv=None):
    parser = argparse.ArgumentParser(description="prepare azure terraform workflow values")
    parser.add_argument("--directories", default="", help="folders to plan or apply")
    parser.add_argument("--state-key", default="", help="optional blob key for a single folder")
    parser.add_argument("--directory", default="", help="folder whose default state key is printed")
    parser.add_argument("--require-settings", action="store_true", help="fail when azure settings are empty")
    parser.add_argument("--destroy", action="store_true", help="print folders in destroy order")
    args = parser.parse_args(argv)

    try:
        directories = (
            parse_directories(args.directories, destroy=args.destroy)
            if args.directories or args.require_settings
            else []
        )
        if args.require_settings:
            if not directories:
                raise ValueError("azure_directories must list at least one folder")
            fallback_client_id = os.environ.get("AZURE_CLIENT_ID", "")
            missing = missing_settings(
                {
                    "azure_plan_client_id": os.environ.get("AZURE_PLAN_CLIENT_ID", "") or fallback_client_id,
                    "azure_apply_client_id": os.environ.get("AZURE_APPLY_CLIENT_ID", "") or fallback_client_id,
                    "azure_tenant_id": os.environ.get("AZURE_TENANT_ID", ""),
                    "azure_subscription_id": os.environ.get("AZURE_SUBSCRIPTION_ID", ""),
                    "backend_resource_group": os.environ.get("BACKEND_RESOURCE_GROUP", ""),
                    "backend_storage_account": os.environ.get("BACKEND_STORAGE_ACCOUNT", ""),
                    "backend_container": os.environ.get("BACKEND_CONTAINER", ""),
                }
            )
            if missing:
                raise ValueError("missing azure settings: " + ", ".join(missing))
            require_override_dirs(directories, args.state_key)
        if args.directory:
            print(state_key(args.directory, args.state_key))
            return 0
        print(json.dumps(directories))
        return 0
    except ValueError as error:
        sys.stderr.write(str(error) + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
