"""Figures the article states that come from arithmetic on results/arms-e2b-i7-1360P.jsonl: python3 docs/evidence/derive.py"""
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
from analyze import covered, unsupported  # noqa: E402

arms = {}
with open(os.path.join(HERE, "..", "..", "results", "arms-e2b-i7-1360P.jsonl")) as f:
    for r in map(json.loads, f):
        arms.setdefault(r["arm"], {})[r["topic"]] = r
with open(os.path.join(HERE, "apollo-3-rounds-rerun.jsonl")) as f:
    rerun = json.loads(f.readline())
secs = {a: {t: r["seconds"] for t, r in rs.items()} for a, rs in arms.items()}
secs["fixed3"][rerun["topic"]] = rerun["seconds"]
print("seconds, median, Apollo's 3-round time from the rerun:", {a: round(statistics.median(s.values())) for a, s in secs.items()})
for a, b in (("fixed", "fixed1"), ("fixed3", "fixed")):
    print(f"{a} over {b}: mean extra {statistics.mean(secs[a][t] - secs[b][t] for t in secs[a]):.0f} s per course")
print("unsourced figures, total:", {a: sum(unsupported(t, r["course"]) for t, r in rs.items()) for a, rs in arms.items()})
print("courses with at least one:", {a: sum(unsupported(t, r["course"]) > 0 for t, r in rs.items()) for a, rs in arms.items()})
found = {a: {t: set(covered(t, " \n".join(map(str, r["drafts"])))) for t, r in rs.items()} for a, rs in arms.items()}
print("facts found in 3-round drafts but missing from the course:",
      sum(len(found["fixed3"][t] - set(covered(t, r["course"]))) for t, r in arms["fixed3"].items()))
print("courses in all:", sum(map(len, arms.values())), " facts checked per setup:", 12 * 10)
print("round 1 judge passes, codelab:", sum(r["verdicts"][0].get("status") == "pass" for r in arms["codelab"].values()), "of 12")
for a, n in (("fixed", 2), ("fixed3", 3)):
    for t, r in arms[a].items():
        seen = set(covered(t, str(r["drafts"][0])))
        for i, d in enumerate(r["drafts"][1:], 2):
            new = set(covered(t, str(d))) - seen
            seen |= new
            if new:
                print(f"{a}: round {i} added {sorted(new)} on {t}")
