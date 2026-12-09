"""Pass the pipeline only when every job it waits on finished well.

A result of success passes. A result of skipped passes only for a job named
with --may-skip. Failure, cancelled, and anything else fail the gate. A
skipped job does not fail on its own, so this check keeps a broken build from
hiding behind a skipped test.
"""

import argparse
import sys


def problems(results, may_skip):
    """Return one message for every job that does not pass."""
    found = []
    for name, result in results.items():
        if result == "success":
            continue
        if result == "skipped" and name in may_skip:
            continue
        found.append(f"{name} finished as {result or 'unknown'}")
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fail unless every job passed.")
    parser.add_argument("results", nargs="+", help="job=result, such as build=success")
    parser.add_argument("--may-skip", action="append", default=[], help="job allowed to be skipped")
    args = parser.parse_args(argv)

    results = {}
    for item in args.results:
        name, separator, result = item.partition("=")
        if not separator or not name:
            parser.error(f"expected job=result, got {item!r}")
        results[name] = result.strip()

    found = problems(results, set(args.may_skip))
    if found:
        sys.stderr.write("\n".join(found) + "\n")
        return 1
    print("every job passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
