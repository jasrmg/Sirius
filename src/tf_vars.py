"""copy named secrets into TF_VAR_ environment variables for terraform"""

import json
import os
import sys

from deploy_vars import NAME, RESERVED_PREFIXES, parse_names, write_env


def tf_var_name(name):
    """return the terraform environment name for a secret"""
    if name.startswith("TF_VAR_"):
        return name
    return f"TF_VAR_{name}"


def select_tf_vars(secrets, names):
    """match secret names without case and keep the caller's spelling for terraform"""
    by_upper = {key.upper(): value for key, value in secrets.items()}
    values = {}
    errors = []
    for name in names:
        if not NAME.fullmatch(name):
            errors.append(f"{name}: not a valid variable name")
        elif name.upper().startswith(RESERVED_PREFIXES):
            errors.append(f"{name}: this name is reserved")
        elif not by_upper.get(name.upper()):
            errors.append(f"{name}: no secret with this name has a value")
        else:
            values[tf_var_name(name)] = by_upper[name.upper()]
    return values, errors


def main(environ=None):
    environ = os.environ if environ is None else environ
    names = parse_names(environ.get("SECRET_NAMES", ""))
    if not names:
        print("no terraform secrets requested")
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
    values, errors = select_tf_vars(secrets, names)
    if errors:
        sys.stderr.write("\n".join(errors) + "\n")
        return 1
    write_env(env_file, values)
    print("exposed to terraform: " + ", ".join(values))
    return 0


if __name__ == "__main__":
    sys.exit(main())
