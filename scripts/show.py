"""One line per round of a recorded file: python3 scripts/show.py results/x.jsonl"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from facts import covered  # noqa: E402

for path in sys.argv[1:]:
    with open(path) as f:
        for r in map(json.loads, f):
            print(f"{r['model']} {r['hw']} {r['critique']} {r['topic']} rep {r['rep']}: {r['seconds']} s")
            seen: set[str] = set()
            for i, x in enumerate(r["rounds"], 1):
                c = covered(r["topic"], x["draft"])
                seen |= c
                v = x["verdict"]["status"] if isinstance(x["verdict"], dict) else "not-json"
                print(f"  {i:2} {x['t_round']:6.1f} s  {len(x['draft']):5} chars  facts {len(c):2}  all drafts {len(seen):2}  {v}  {x['searches']}")
