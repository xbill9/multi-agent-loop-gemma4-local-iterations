"""What each round adds in the whole-app runs, counted from the recorded drafts: python3 scripts/rounds.py"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import by_topic_ci, covered, mean  # noqa: E402

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "arms-e2b-i7-1360P.jsonl")


def main() -> None:
    with open(PATH) as f:
        rows = [json.loads(line) for line in f]
    arms = {}
    for r in rows:
        arms.setdefault(r["arm"], {})[r["topic"]] = r
    print("setup | facts found in drafts after round 1, 2, 3 | facts in the course | found but left out of the course")
    for arm, rs in arms.items():
        union = []
        for n in (1, 2, 3):
            if all(len(r["drafts"]) >= n for r in rs.values()):
                union.append(f"{mean(len(covered(t, chr(10).join(map(str, r['drafts'][:n])))) for t, r in rs.items()):.2f}")
        found = {t: set(covered(t, "\n".join(map(str, r["drafts"])))) for t, r in rs.items()}
        course = {t: set(covered(t, r["course"])) for t, r in rs.items()}
        print(arm, "|", ", ".join(union), "|", f"{mean(len(c) for c in course.values()):.2f}",
              "|", f"{mean(len(found[t] - course[t]) for t in rs):.2f}")
    first = {arm: [len(covered(t, str(r["drafts"][0]))) for t, r in rs.items()] for arm, rs in arms.items()}
    print("\nfirst drafts, before any setup differs:", ", ".join(f"{a} {mean(v):.2f}" for a, v in first.items()),
          f"; all {sum(map(len, first.values()))}: {mean(x for v in first.values() for x in v):.2f}")
    print("new facts a round adds to what the same run already had:")
    for n, names in ((2, ("fixed", "sourced", "fixed3")), (3, ("fixed3",))):
        gain = [(t, len(covered(t, "\n".join(map(str, r["drafts"][:n])))) - len(covered(t, "\n".join(map(str, r["drafts"][:n - 1])))))
                for a in names for t, r in arms[a].items()]
        print(f"  round {n}: {by_topic_ci(gain)} over {len(gain)} runs; nothing new in {sum(g == 0 for _, g in gain)} of {len(gain)}")
    print()
    for a, b in (("fixed", "fixed1"), ("fixed3", "fixed"), ("fixed1", "codelab"), ("fixed", "codelab"), ("sourced", "fixed")):
        d = {t: len(covered(t, arms[a][t]["course"])) - len(covered(t, arms[b][t]["course"])) for t in arms[a]}
        s = [v for v in d.values()]
        print(f"{a} against {b}: change {by_topic_ci(list(d.items()))}, more facts on {sum(v > 0 for v in s)} topics, "
              f"same on {sum(v == 0 for v in s)}, fewer on {sum(v < 0 for v in s)}")
    print("\nwithout the topic whose 3-round course came back empty (11 topics):")
    for arm, rs in arms.items():
        print(f"  {arm}: {mean(len(covered(t, r['course'])) for t, r in rs.items() if 'TCP' not in t):.1f}")
    print("\ncodelab judge, first verdict:", Counter(str((r["verdicts"] or [{}])[0].get("status") if isinstance((r["verdicts"] or [{}])[0], dict)
                                                    else r["verdicts"][0])[:40] for r in arms["codelab"].values()),
          "rounds:", Counter(r["rounds"] for r in arms["codelab"].values()))
    for t, r in arms["codelab"].items():
        print(f"  {t}: {len(covered(t, str(r['drafts'][0])))} facts in the first draft, {r['rounds']} round(s)")


if __name__ == "__main__":
    main()
