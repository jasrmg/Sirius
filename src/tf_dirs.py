"""print folders that hold terraform files as a json list"""

import argparse
import json
import os
import sys


def find_dirs(root):
    """return the folder under root that holds a .tf file, sorted"""
    found = []
    for current, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if not name.startswith(".")]
        if any(name.endswith(".tf") for name in filenames):
            found.append(os.path.relpath(current, root).replace(os.sep, "/"))
    return sorted(found)

def main(argv=None):
    parser = argparse.ArgumentParser(description="list folders that hold terraform files")
    parser.add_argument("--root", default=".", help="folder to search")
    args = parser.parse_args(argv)
    print(json.dumps(find_dirs(args.root)))
    return 0


if __name__ == "__main__":
    sys.exit(main())