#!/usr/bin/env python3
"""A small mutation tester for Python projects that use unittest.

It copies a project, applies one textual mutation at a time, runs the test
suite, and records whether the suite noticed. A mutant the tests do not notice
is a hole: code that could be wrong in that way and the suite would still be
green.

Deliberately small. It does not try to be a full mutation framework; it applies
the mutations that catch the mistakes people actually make (comparison flips,
arithmetic flips, off-by-one on constants, boolean flips) and reports the score
so the number can be compared between projects and over time.

    python3 mutate.py --project /path/to/repo --package package_name
"""

from __future__ import annotations

import argparse
import os
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# (regex, replacement, label). Each is applied once per match site.
# Ordered so a two-character operator is replaced before the one-character
# operator it contains, and the single-character patterns refuse to match next
# to another comparison character (otherwise ">=" becomes ">==" and every such
# mutant is a syntax error, which would be counted as a kill it did not earn).
MUTATIONS = [
    (r"<=", "<", "le->lt"),
    (r"(?<![<>=!])<(?![<=])", "<=", "lt->le"),
    (r">=", ">", "ge->gt"),
    (r"(?<![<>=!])>(?![>=])", ">=", "gt->ge"),
    (r"==", "!=", "eq->ne"),
    (r"!=", "==", "ne->eq"),
    (r"\breturn True\b", "return False", "true->false"),
    (r"\breturn False\b", "return True", "false->true"),
    (r" \+ 1\b", " + 2", "plus1->plus2"),
    (r" - 1\b", " - 2", "minus1->minus2"),
]


def python_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if "__pycache__" not in p.parts and "tests" not in p.parts)


def inside_string(line: str, index: int) -> bool:
    """True when the character at `index` sits inside a quoted string.

    Mutating text inside a message or a docstring produces a mutant that cannot
    change behaviour, and counting those as survivors makes the score look worse
    than the tests are. Quote counting is enough for the code this runs on.
    """
    quotes = 0
    for ch in line[:index]:
        if ch in "\"'":
            quotes += 1
    return quotes % 2 == 1


def inside_comment(line: str, index: int) -> bool:
    """True when the character at `index` sits inside a comment.

    A mutation in a comment cannot change behaviour, so it is not a survivor of
    anything; counting it would deflate the score for a reason the tests cannot
    fix. This is the same rule as the string check above, for the same reason.
    """
    quotes = 0
    for position, ch in enumerate(line[:index]):
        if ch in "\"'":
            quotes += 1
        elif ch == "#" and quotes % 2 == 0:
            return True
    return False


def compiles(path: Path) -> bool:
    """A mutant that does not parse is not a mutant; skip it rather than
    counting the syntax error as a kill."""
    proc = subprocess.run([sys.executable, "-m", "py_compile", str(path)],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return proc.returncode == 0


def run_tests(workdir: Path) -> bool:
    """True when the suite passes."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
            cwd=workdir,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20,
        )
    except subprocess.TimeoutExpired:
        # A mutant that makes the suite hang is noticed: the suite does not pass.
        # Counted as killed, and counted separately so the number can be read
        # with that in mind.
        return "timeout"
    return proc.returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="path to the project to mutate")
    ap.add_argument("--package", required=True, help="package directory inside the project")
    ap.add_argument("--limit", type=int, default=0, help="stop after N mutants (0 = all)")
    ap.add_argument("--skip", type=int, default=0, help="skip the first N mutants (for a suite too slow for one run)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    source = Path(args.project).resolve()
    pkg = source / args.package
    if not pkg.is_dir():
        print(f"no package {pkg}", file=sys.stderr)
        return 2

    baseline = tempfile.mkdtemp()
    work = Path(baseline) / "project"
    shutil.copytree(source, work, ignore=shutil.ignore_patterns(".git", "__pycache__", "build", "dist", "*.egg-info"))

    if not run_tests(work):
        print("baseline suite does not pass; nothing to measure", file=sys.stderr)
        return 2

    killed = survived = errors = timeouts = 0
    seen = 0
    survivors: list[str] = []

    for path in python_files(work / args.package):
        original = path.read_text()
        for pattern, replacement, label in MUTATIONS:
            for match in list(re.finditer(pattern, original)):
                line_start = original.rfind("\n", 0, match.start()) + 1
                line = original[line_start : original.find("\n", match.start()) if original.find("\n", match.start()) != -1 else len(original)]
                column = match.start() - line_start
                if inside_string(line, column) or inside_comment(line, column):
                    continue
                seen += 1
                if seen <= args.skip:
                    continue
                if args.limit and seen - args.skip > args.limit:
                    break
                mutant = original[: match.start()] + replacement + original[match.end() :]
                if mutant == original:
                    continue
                path.write_text(mutant)
                if not compiles(path):
                    path.write_text(original)
                    continue
                try:
                    ok = run_tests(work)
                except Exception:
                    errors += 1
                    path.write_text(original)
                    continue
                path.write_text(original)
                if ok == "timeout":
                    timeouts += 1
                    killed += 1
                elif ok:
                    survived += 1
                    survivors.append(f"{path.relative_to(work)}:{original[: match.start()].count(chr(10)) + 1} {label}")
                else:
                    killed += 1
                if args.limit and killed + survived >= args.limit:
                    break
            if args.limit and killed + survived >= args.limit:
                break
        if args.limit and killed + survived >= args.limit:
            break

    total = killed + survived
    score = (killed / total * 100) if total else 0.0
    result = {
        "project": source.name,
        "package": args.package,
        "mutants": total,
        "killed": killed,
        "survived": survived,
        "errors": errors,
        "killed_by_timeout": timeouts,
        "score_percent": round(score, 1),
        "survivors": survivors[:40],
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['project']}: {killed}/{total} mutants killed ({score:.1f}%)")
        for s in survivors[:20]:
            print(f"  survived: {s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
