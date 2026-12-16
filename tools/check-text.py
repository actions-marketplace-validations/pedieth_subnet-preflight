"""Fail if user-visible prose contains an underscore or an em dash.

Code fences are exempt because identifiers and file paths live there.
Usage: python3 tools/check-text.py README.md PITCH.md DEMO.md
"""

import re
import sys


def check(path):
    problems = []
    in_fence = False
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            prose = re.sub(r"`[^`]*`", "", line)
            prose = re.sub(r"https?://\S+", "", prose)
            if "_" in prose:
                problems.append(f"{path}:{number}: underscore in prose")
            if "—" in prose:
                problems.append(f"{path}:{number}: em dash in prose")
    return problems


def main(argv):
    problems = []
    for path in argv:
        problems.extend(check(path))
    for problem in problems:
        print(problem)
    print("FAIL" if problems else "PASS")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
