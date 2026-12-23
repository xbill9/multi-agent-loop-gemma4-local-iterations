"""Can code tell a thin first draft from a good one? python3 scripts/trigger.py [quality.jsonl]

Each signal is computed from the first draft and its search results only. Reported per split: rank
agreement (chance that a thin draft scores below a good one; 0.5 is a coin flip) with "thin" = THIN
facts or fewer.
"""

import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "shared"), os.path.dirname(os.path.abspath(__file__))]
from facts import TOPICS, covered  # noqa: E402
from loop_policy import specifics  # noqa: E402

THIN = 4
SIGNALS = {
    "specifics in draft": lambda d, s: len(specifics(d)),
    "specifics per 1,000 characters": lambda d, s: 1000 * len(specifics(d)) / max(len(d), 1),
    "draft specifics found in search results": lambda d, s: len(specifics(d) & specifics(s)),
    "share of search-result specifics used": lambda d, s: len(specifics(d) & specifics(s)) / max(len(specifics(s)), 1),
    "draft length": lambda d, s: len(d),
}


def agreement(rows) -> str:
    thin, good = [v for v, t in rows if t], [v for v, t in rows if not t]
    if not thin or not good:
        return f"- ({len(thin)} thin, {len(good)} good)"
    wins = sum((a < b) + 0.5 * (a == b) for a in thin for b in good)
    return f"{wins / len(thin) / len(good):.2f} ({len(thin)} thin, {len(good)} good)"


def main(path: str) -> None:
    with open(path) as f:
        runs = [json.loads(line) for line in f]
    for m in dict.fromkeys(r["model"] for r in runs):
        print(f"\n{m}\n\n| Signal | tune topics | test topics | all |\n| :--- | ---: | ---: | ---: |")
        for name, fn in SIGNALS.items():
            rows = []
            for r in runs:
                if r["model"] == m:
                    x = r["rounds"][0]
                    src = "\n".join(a["text"] for res in x["results"] for a in json.loads(res).get("articles", []))
                    rows.append((TOPICS[r["topic"]][0], (fn(x["draft"], src), len(covered(r["topic"], x["draft"])) <= THIN)))
            print(f"| {name} | " + " | ".join(agreement([v for s, v in rows if split in (s, "all")]) for split in ("tune", "test", "all")) + " |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results", "quality.jsonl"))
