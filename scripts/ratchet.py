"""Shrink-only baseline shared by the markdown guards (steering paths, em-dashes).

A guard's scan returns {file: [entry, ...]}. An entry not in the baseline fails; a baseline
entry that is gone also fails until the baseline is regenerated, so the baseline only
shrinks. --update-baseline refuses to record a new entry, and refuses to write a baseline
file that does not exist: deleting the file would otherwise let the next --update-baseline
regrow every violation. The first seed is deliberate:
--init --update-baseline. Entries compare as a multiset per file, so a second copy of a
baselined entry is new. Stdlib only.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path

Entries = dict[str, list[str]]

_FENCE = re.compile(r"^ {0,3}(`{3,}(?=[^`]*$)|~{3,})(.*)$")


def prose_lines(text: str) -> Iterator[str]:
    """Lines of markdown `text` outside fenced code blocks (the fence lines are not prose).

    CommonMark rules: a fence is three or more backticks or tildes; it closes on the same
    character, at least as long, with nothing after it; an unclosed fence runs to end of file.
    Indent is 0 to 3 spaces, and a backtick fence's info string holds no backtick. Fences
    inside blockquotes are not recognised.
    """
    fence = ""
    for line in text.splitlines():
        m = _FENCE.match(line)
        if not fence:
            if m:
                fence = m[1]
                continue
            yield line
        elif m and m[1][0] == fence[0] and len(m[1]) >= len(fence) and not m[2].strip():
            fence = ""


def compare(current: Entries, baseline: Entries) -> tuple[list[str], list[str]]:
    """(entries not in the baseline, baseline entries that are gone)."""
    new, gone = [], []
    for f in sorted(current.keys() | baseline.keys()):
        now, then = Counter(current.get(f, [])), Counter(baseline.get(f, []))
        new += [f"{f}: {e}" for e in sorted((now - then).elements())]
        gone += [f"{f}: {e}" for e in sorted((then - now).elements())]
    return new, gone


def run(
    argv: list[str],
    *,
    scan: Callable[[], Entries],
    baseline: Path,
    what: str,
    script: str,
    hint: str = "",
) -> int:
    """Check a scan against its baseline, or rewrite the baseline with --update-baseline.

    Args:
        argv: Command-line flags; `--update-baseline` and `--init` are read.
        scan: Returns the current violations.
        baseline: Path of the committed baseline file.
        what: Singular name of one violation, for messages.
        script: Invocation shown in the "Run:" hint.
        hint: Extra line printed when a new entry is refused.

    Returns:
        0 when clean (or the baseline was written), 1 otherwise.
    """
    current = scan()
    known = json.loads(baseline.read_text()) if baseline.exists() else {}
    new, gone = compare(current, known)
    if "--update-baseline" in argv:
        if not baseline.exists() and "--init" not in argv:
            print(
                f"refusing to write {baseline.name}: it does not exist. If this is the "
                f"first seed, run: python {script} --init --update-baseline. "
                "If it was deleted, restore it from git."
            )
            return 1
        if new and baseline.exists():
            for line in new:
                print(f"refusing to baseline a new {what}: {line}")
            if hint:
                print(hint)
            return 1
        baseline.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n")
        print(f"wrote {baseline.name}: {sum(map(len, current.values()))} entries")
        return 0
    for line in new:
        print(f"new {what}: {line}")
    for line in gone:
        print(f"fixed, remove from baseline: {line}")
    if gone:
        print(f"Run: python {script} --update-baseline")
    return 1 if new or gone else 0
