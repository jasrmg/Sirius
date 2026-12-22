"""copy named secrets into TF_VAR_ environment variables for terraform"""

import os
import sys

from deploy_vars import parse_names, select, write_env


def tf_var_name(name):
    """return the terraform environment name for a secret"""
    if name.startswith("TF_VAR_"):
        return name
    return f"TF_VAR_{name}"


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
        import json

        secrets = json.loads(environ.get("SECRETS_JSON") or "{}")
    except json.JSONDecodeError:
        sys.stderr.write("SECRETS_JSON is not valid JSON\n")
        return 1
    values, errors = select(secrets, names)
    if errors:
        sys.stderr.write("\n".join(errors) + "\n")
        return 1
    mapped = {tf_var_name(name): value for name, value in values.items()}
    write_env(env_file, mapped)
    print("exposed to terraform: " + ", ".join(mapped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
