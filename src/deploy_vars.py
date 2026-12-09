"""Copy the named secrets into the job environment for the deploy command.

SECRETS_JSON holds the secrets context. SECRET_NAMES lists the names to
expose, separated by commas or spaces. Each one is written to the GITHUB_ENV
file, so later steps read it as an environment variable. Values are never
printed. Names that GitHub or the template already use are refused.
"""

import json
import os
import re
import sys
import uuid

NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RESERVED_PREFIXES = ("GITHUB_", "RUNNER_")
RESERVED_NAMES = {"PATH", "BASH_ENV", "NODE_OPTIONS", "IMAGE", "ENVIRONMENT"}


def parse_names(text):
    """Split a comma or space separated list and drop repeats."""
    names = []
    for name in re.split(r"[,\s]+", text.strip()):
        if name and name not in names:
            names.append(name)
    return names


def select(secrets, names):
    """Return the values for names and a list of errors that never hold a value."""
    values = {}
    errors = []
    for name in names:
        if not NAME.fullmatch(name):
            errors.append(f"{name}: not a valid variable name")
        elif name.startswith(RESERVED_PREFIXES) or name in RESERVED_NAMES:
            errors.append(f"{name}: this name is reserved")
        elif not secrets.get(name):
            errors.append(f"{name}: no secret with this name has a value")
        else:
            values[name] = secrets[name]
    return values, errors


def write_env(path, values):
    """Append NAME values to the GITHUB_ENV file with a delimiter no value contains."""
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        for name, value in values.items():
            delimiter = f"ghadelimiter_{uuid.uuid4().hex}"
            while delimiter in value:
                delimiter = f"ghadelimiter_{uuid.uuid4().hex}"
            handle.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")


def main(environ=None):
    environ = os.environ if environ is None else environ
    names = parse_names(environ.get("SECRET_NAMES", ""))
    if not names:
        print("no deploy secrets requested")
        return 0
    env_file = environ.get("GITHUB_ENV")
    if not env_file:
        sys.stderr.write("GITHUB_ENV is not set\n")
        return 1
    try:
        secrets = json.loads(environ.get("SECRETS_JSON") or "{}")
    except json.JSONDecodeError:
        sys.stderr.write("SECRETS_JSON is not valid JSON\n")
        return 1
    values, errors = select(secrets, names)
    if errors:
        sys.stderr.write("\n".join(errors) + "\n")
        return 1
    write_env(env_file, values)
    print("exposed to the deploy command: " + ", ".join(values))
    return 0


if __name__ == "__main__":
    sys.exit(main())
