"""Write the Firebase service account to a file the upload command can read.

The JSON comes from the environment. The file is written for the Firebase CLI
and the value is never printed.
"""

import json
import os
import stat
import sys
from pathlib import Path

REQUIRED = ("project_id", "client_email", "private_key")


def write_account(raw, path):
    """Return an error message, or None after the JSON is stored at path."""
    if not raw or not str(raw).strip():
        return "the firebase service account is empty"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return "the firebase service account is not json"
    if not isinstance(data, dict) or data.get("type") != "service_account":
        return "the firebase service account has the wrong type"
    missing = [key for key in REQUIRED if not data.get(key)]
    if missing:
        return "the firebase service account is missing " + ", ".join(missing)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    text = raw if raw.endswith("\n") else raw + "\n"
    destination.write_text(text, encoding="utf-8")
    destination.chmod(stat.S_IRUSR | stat.S_IWUSR)
    return None


def main(environ=None):
    environ = os.environ if environ is None else environ
    path = environ.get("CREDENTIALS_PATH", "")
    if not path:
        sys.stderr.write("CREDENTIALS_PATH is not set\n")
        return 1
    error = write_account(environ.get("FIREBASE_SERVICE_ACCOUNT", ""), path)
    if error:
        sys.stderr.write(error + "\n")
        return 1
    print("wrote the firebase service account")
    return 0


if __name__ == "__main__":
    sys.exit(main())
