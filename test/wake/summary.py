#!/usr/bin/env python3
"""The table of docs/results.md from the logs of test/wake/compare:

    summary.py LOG...

The first wake of each machine does not count: nothing is learned before it.
"""
import json, re, statistics, sys

rows, awake, program = [], {}, None
for path in sys.argv[1:]:
    way = None
    for line in open(path, errors="replace"):
        if found := re.search(r"== (\w+): worker", line):
            way = found[1]
        elif found := re.search(r"(\w+): 100 answers while awake take (\d+) ms", line):
            awake.setdefault((found[1], way), []).append(int(found[2]))
        elif found := re.search(r'\{"way": .*\}', line):
            rows.append(json.loads(found[0]))

parts = ("sleep", "running", "answered", "hundred", "whole")
print("| Program | Way | Wakes | " + " | ".join(parts) + " | 100 answers awake |")
print("|---|---|---:|" + "---:|" * (len(parts) + 1))
for program in dict.fromkeys(row["program"] for row in rows):
    for way in ("released", "early", "learning", "sealed"):
        later = [row for row in rows if row["program"] == program and row["way"] == way and row["wake"] > 1]
        if not later:
            continue
        cells = []
        for part in parts:
            them = [row[part] for row in later if row[part] is not None]
            cells.append(f"{statistics.median(them):,.0f} ({min(them):,.0f} to {max(them):,.0f})" if them else "")
        them = awake.get((program, way), [])
        cells.append(f"{statistics.median(them):,.0f}" if them else "")
        print(f"| {program} | {way} | {len(later)} | " + " | ".join(cells) + " |")
        if way != "released" and not all(row["early"] for row in later):
            print(f"  NOT EARLY: {sum(not row['early'] for row in later)} of {program}, {way}")
