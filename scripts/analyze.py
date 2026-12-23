"""Every number in the README, computed from results/*.jsonl: python3 scripts/analyze.py [results dir]

Facts are scored out of 10 per topic (scripts/facts.py). Intervals are 95%, from 5,000 resamples of topics.
"""

import glob
import json
import os
import random
import re
import statistics
import sys
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "shared"), os.path.dirname(os.path.abspath(__file__))]
from facts import TOPICS, covered  # noqa: E402
from loop_policy import novelty, rounds_in_budget, should_stop  # noqa: E402

RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results")
NS = [1, 2, 3, 5, 10]
mean = statistics.mean
with open(os.path.join(ROOT, "data", "articles.json")) as fh:
    ARTS = json.load(fh)


def load(pattern: str) -> list[dict]:
    rows = []
    for p in sorted(glob.glob(os.path.join(RES, pattern))):
        with open(p) as f:
            rows += map(json.loads, f)
    return rows


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text) if len(n.replace(",", "")) > 2}


SOURCE_NUMBERS = {t: numbers(" ".join(ARTS[a]["text"] for a in arts)) for t, (_, arts, _) in TOPICS.items()}


def unsupported(topic: str, text: str) -> int:
    """Numbers of three or more digits that appear nowhere in the topic's source articles."""
    return len(numbers(text) - SOURCE_NUMBERS[topic])


def by_topic_ci(pairs: list[tuple[str, float]]) -> str:
    """Mean and 95% interval, resampling topics (runs of one topic are not independent)."""
    g = defaultdict(list)
    for t, v in pairs:
        g[t].append(v)
    ts, rnd = [mean(v) for v in g.values()], random.Random(1)
    b = sorted(mean(rnd.choices(ts, k=len(ts))) for _ in range(5000))
    return f"{mean(ts):+.1f} ({b[125]:+.1f} to {b[4874]:+.1f})"


def table(head: list[str], rows: list[list]) -> None:
    print("| " + " | ".join(head) + " |\n|" + " :--- |" + " ---: |" * (len(head) - 1))
    for r in rows:
        print("| " + " | ".join(map(str, r)) + " |")
    print()


def drafts(r):
    return [x["draft"] for x in r["rounds"]]


def passed(v) -> bool:
    return v.get("status") == "pass" if isinstance(v, dict) else '"status": "pass"' in str(v)


def main() -> None:
    runs = load("quality.jsonl")
    groups = defaultdict(list)
    for r in runs:
        groups[(r["model"], r["critique"])].append(r)

    print("#### Facts in the drafts after N rounds (of 10)\n")
    rows = []
    for (m, c), rs in groups.items():
        n_max = min(len(r["rounds"]) for r in rs)
        for label, pick in (("last draft", lambda d, n: d[n - 1]), ("all drafts", lambda d, n: "\n".join(d[:n]))):
            rows.append([f"{m}, {c} critique, {label}", len(rs)] +
                        [f"{mean(len(covered(r['topic'], pick(drafts(r), n))) for r in rs):.1f}" if n <= n_max else "-" for n in NS])
    table(["Setup", "Runs"] + [f"N={n}" for n in NS], rows)

    print("#### Judge verdicts\n")
    rows = []
    for (m, c), rs in groups.items():
        if c != "judge":
            continue
        first = [next((i for i, x in enumerate(r["rounds"], 1) if passed(x["verdict"])), None) for r in rs]
        ok1 = [len(covered(r["topic"], drafts(r)[0])) for r in rs if passed(r["rounds"][0]["verdict"])]
        rows.append([m, len(rs), sum(f == 1 for f in first), sum(f in (2, 3) for f in first),
                     sum(f is None or f > 3 for f in first), f"{min(ok1)}-{max(ok1)}" if ok1 else "-"])
    table(["Model", "Runs", "First pass in round 1", "in round 2 or 3", "later or never", "Facts in drafts passed in round 1"], rows)

    courses = load("courses.jsonl")
    print("#### Facts in the finished course\n")
    cg = defaultdict(list)
    for c in courses:
        cg[(c["model"], c["critique"], c["context"], c["n"])].append(c)
        if c["n"] == 1:
            cg[(c["model"], c["critique"], "all", 1)].append(c)
    rows, diffs = [], []
    for m, cr in groups:
        for ctx in ("last", "all"):
            cells = {n: cg.get((m, cr, ctx, n), []) for n in NS}
            if not cells[1]:
                continue
            f = {n: {(c["topic"], c["rep"]): len(covered(c["topic"], c["course"])) for c in cs} for n, cs in cells.items()}
            rows.append([f"{m}, {cr} critique, builder reads {ctx}"] + [f"{mean(f[n].values()):.1f}" if f[n] else "-" for n in NS])
            diffs.append([rows[-1][0]] + [by_topic_ci([(k[0], v - f[a][k]) for k, v in f[b].items() if k in f[a]])
                                          if f[a] and f[b] else "-" for a, b in ((1, 2), (2, 3), (3, 5), (5, 10), (3, 10))])
    table(["Setup"] + [f"N={n}" for n in NS], rows)
    print("Change in course facts, 95% interval:\n")
    table(["Setup", "1 to 2", "2 to 3", "3 to 5", "5 to 10", "3 to 10"], diffs)
    print("The codelab's loop (judge decides, cap 3) against 2 rounds with the fixed critique, builder reads all:\n")
    rows = []
    for m in dict.fromkeys(m for m, _ in groups):
        def score(cr, n):
            ctx = "last" if n == 1 else "all"
            return {(c["topic"], c["rep"]): len(covered(c["topic"], c["course"])) for c in cg[(m, cr, ctx, n)]}
        stop = {(r["topic"], r["rep"]): next((i for i, x in enumerate(r["rounds"][:3], 1) if passed(x["verdict"])), 3)
                for r in groups[(m, "judge")]}
        old = {k: score("judge", n)[k] for k, n in stop.items()}
        new = score("fixed", 2)
        d = [(k[0], new[k] - old[k]) for k in new if k in old]
        rows.append([m, f"{mean(old.values()):.1f}", f"{mean(new.values()):.1f}", by_topic_ci(d),
                     f"{sum(v > 0 for _, v in d)} / {sum(v == 0 for _, v in d)} / {sum(v < 0 for _, v in d)}"])
    table(["Model", "Codelab loop", "2 rounds, fixed critique", "Change, 95% interval", "Topics better / same / worse"], rows)
    print("Numbers in the course found nowhere in the source articles, mean per course; builder prompt tokens, median:\n")
    rows = []
    for m, cr in groups:
        for ctx in ("last", "all"):
            cells = [cg.get((m, cr, ctx, n), []) for n in NS]
            rows.append([f"{m}, {cr}, {ctx}"] + [(f"{mean(unsupported(c['topic'], c['course']) for c in cs):.1f} / "
                        f"{statistics.median(c['prompt_tokens'] or 0 for c in cs):.0f}") if cs else "-" for cs in cells])
    table(["Setup"] + [f"N={n}" for n in NS], rows)

    print("#### New specifics per round, share of everything found so far (median)\n")
    rows = []
    for (m, c), rs in groups.items():
        nov = [[a / b if b else 0 for a, b in novelty(drafts(r))] for r in rs]
        rows.append([f"{m}, {c}"] + [f"{statistics.median(v[i] for v in nov):.0%}" for i in range(1, min(map(len, nov)))])
    table(["Setup"] + [f"round {i}" for i in range(2, 11)], rows)

    print("#### Stopping rules, replayed (facts across the drafts the builder would read / rounds run)\n")

    def rule_fixed(n):
        return lambda r: min(n, len(r["rounds"]))

    def rule_judge(cap):
        return lambda r: next((i for i, x in enumerate(r["rounds"][:cap], 1) if passed(x["verdict"])), min(cap, len(r["rounds"])))

    def rule_novelty(g, cap=10):
        return lambda r: next((n for n in range(2, min(cap, len(r["rounds"])) + 1) if should_stop(drafts(r)[:n], g)), min(cap, len(r["rounds"])))

    rules = [("judge, cap 3", rule_judge(3)), ("judge, cap 10", rule_judge(10))] + [(f"always {n}", rule_fixed(n)) for n in NS] + \
            [(f"novelty < {g:.0%}", rule_novelty(g)) for g in (0.1, 0.15, 0.2, 0.25, 0.3, 0.4)]
    for split in ("tune", "test"):
        rows = []
        for name, rule in rules:
            row = [name]
            for key, rs in groups.items():
                rs = [r for r in rs if TOPICS[r["topic"]][0] == split]
                if name.startswith("judge") and key[1] == "fixed":
                    row.append("-")
                    continue
                k = [rule(r) for r in rs]
                facts = [len(covered(r["topic"], "\n".join(drafts(r)[:n]))) for r, n in zip(rs, k)]
                row.append(f"{mean(facts):.1f} / {mean(k):.1f}" if rs else "-")
            rows.append(row)
        print(f"{split} topics:\n")
        table(["Rule"] + [f"{m}, {c}" for m, c in groups], rows)

    print("#### Seconds, one request at a time (median)\n")
    rows, tg = [], defaultdict(lambda: defaultdict(list))
    for r in load("timing-[!c]*.jsonl") + load("timing-cpu*.jsonl"):
        t = tg[(r["model"], r["hw"])]
        if r["critique"] == "judge":
            t["judge"].append(r["rounds"][0]["t_judge"])
            t["first"].append(r["rounds"][0]["t_research"])
        else:
            t["first"].append(r["rounds"][0]["t_research"])
            t["next"] += [x["t_research"] for x in r["rounds"][1:]]
    for c in load("timing-courses-*.jsonl"):
        tg[(c["model"], c["hw"])]["builder"].append(c["seconds"])
    for (m, hw), t in sorted(tg.items()):
        if not all(t[k] for k in ("first", "next", "judge", "builder")):
            continue
        a, b, j, w = (statistics.median(t[k]) for k in ("first", "next", "judge", "builder"))
        rows.append([f"{m} on {hw}", f"{a:.1f}", f"{b:.1f}", f"{j:.1f}", f"{w:.1f}"] +
                    [f"{a + j + (n - 1) * (b + j) + w:.0f}" for n in NS] + [f"{a + w:.0f}", f"{a + b + w:.0f}", f"{a + 2 * b + w:.0f}", f"{b:.0f}"] +
                    [rounds_in_budget(s, a + j, b + j, w) if a + j + w <= s else 0 for s in (60, 120, 300)])
    table(["Setup", "First research", "Later research", "Judge", "Builder"] + [f"Total N={n}" for n in NS] +
          ["Fixed critique: 1 round", "2", "3", "Each extra round", "Rounds in 60 s", "in 120 s", "in 300 s"], rows)


if __name__ == "__main__":
    main()
