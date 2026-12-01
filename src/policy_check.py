"""Checks for the workflows in this repository.

A remote action must be pinned to a 40-character commit SHA. Each workflow
must set its own permissions, and a run script must not read a secret.
"""

import re
import sys
from pathlib import Path

PINNED_ACTION = re.compile(
    r"[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}"
)
PERMISSION_VALUE = {"read", "write", "none"}


def check_workflows(directory):
    """Return errors for every workflow file in directory."""
    files = sorted(directory.glob("*.yml")) + sorted(directory.glob("*.yaml"))
    if not files:
        return [f"{directory}: no workflow files"]
    errors = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        errors.extend(check_text(text, path.as_posix()))
    return errors


def check_text(text, path):
    errors = []
    errors.extend(_check_uses(text, path))
    errors.extend(_check_permissions(text, path))
    errors.extend(_check_run_secrets(text, path))
    return errors


def _check_uses(text, path):
    errors = []
    for number, line in enumerate(_strip_comments(text).splitlines(), start=1):
        match = re.search(r"uses:\s*(\S+)", line)
        if not match:
            continue
        ref = match.group(1).strip("'\"")
        if ref.startswith("./"):
            continue
        if not PINNED_ACTION.fullmatch(ref):
            errors.append(f"{path}:{number}: pin the action to a 40-character SHA: {ref}")
    return errors


def _check_permissions(text, path):
    lines = _strip_comments(text).splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"^permissions:\s*(.*)$", line)
        if not match:
            continue
        value = match.group(1).strip()
        if value == "{}":
            return []
        if value:
            return [f"{path}:{index + 1}: list each permission instead of {value!r}"]
        for offset, item in enumerate(lines[index + 1 :], start=index + 2):
            if item.strip() == "":
                continue
            if not item.startswith((" ", "\t")):
                break
            entry = re.match(r"^\s+([A-Za-z-]+):\s*(\S+)\s*$", item)
            if not entry or entry.group(2) not in PERMISSION_VALUE:
                return [f"{path}:{offset}: permission must be read, write, or none"]
        return []
    return [f"{path}: set permissions"]


def _check_run_secrets(text, path):
    errors = []
    for number, script in _run_blocks(text):
        if "secrets." in script:
            errors.append(f"{path}:{number}: a run script must not read a secret")
    return errors


def _run_blocks(text):
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        match = re.match(r"^(\s*)run:\s*(.*)$", lines[index])
        if not match:
            index += 1
            continue
        indent = len(match.group(1))
        rest = match.group(2).strip()
        if rest in {"|", ">", "|-", ">-", "|+", ">+"}:
            body = []
            index += 1
            start = index + 1
            while index < len(lines):
                line = lines[index]
                if line.strip() == "":
                    body.append(line)
                    index += 1
                    continue
                leading = len(line) - len(line.lstrip(" "))
                if leading <= indent:
                    break
                body.append(line)
                index += 1
            yield start, "\n".join(body)
            continue
        yield index + 1, rest
        index += 1


def _strip_comments(text):
    cleaned = []
    for line in text.splitlines():
        cleaned.append(re.sub(r"\s+#.*$", "", line))
    return "\n".join(cleaned)


def main():
    errors = check_workflows(Path(".github/workflows"))
    if errors:
        sys.stderr.write("\n".join(errors) + "\n")
        return 1
    print("workflow policy passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
