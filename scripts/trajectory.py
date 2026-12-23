"""Record research-loop runs from a stack started with LOOP_ONLY=1 LOOP_STOP=never LOOP_MAX=<n>.

    OUT=results/x.jsonl MODEL=e2b HW=3050 CRITIQUE=judge REPS=2 JOBS=4 python3 scripts/trajectory.py [topic ...]

One run of n rounds holds the outcome of every smaller cap, because the rounds up to k are the same
whatever the cap is. Each output line has every round's draft, verdict, searches and, with JOBS=1,
seconds. Runs already in OUT are skipped, so a stopped batch can be continued.
"""

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from facts import TOPICS  # noqa: E402

ORCH = "http://localhost:8004"
OUT = os.environ["OUT"]
META = {k.lower(): os.environ[k] for k in ("MODEL", "HW", "CRITIQUE")}
JOBS = int(os.environ.get("JOBS", "1"))
LOCK = Lock()


def rounds_of(events: list, t0: float) -> list[dict]:
    out, cur, start = [], {"searches": [], "results": []}, t0
    for e in events:
        parts = (e.get("content") or {}).get("parts") or []
        if e["author"] == "researcher":
            for p in parts:
                if p.get("functionCall"):
                    cur["searches"].append(p["functionCall"].get("args", {}).get("query"))
                if p.get("functionResponse"):
                    cur["results"].append(json.dumps(p["functionResponse"].get("response"), ensure_ascii=False))
            cur["t_research"] = round(e["timestamp"] - start, 2)
        elif e["author"] == "judge":
            cur["t_judge"] = round(e["timestamp"] - start - cur.get("t_research", 0), 2)
        elif e["author"] == "escalation_checker":
            cur["t_round"] = round(e["timestamp"] - start, 2)
            out.append(cur)
            cur, start = {"searches": [], "results": []}, e["timestamp"]
    return out


def run(topic: str, rep: int) -> None:
    user = f"t-{int(time.time() * 1000)}-{rep}"
    base = f"{ORCH}/apps/orchestrator/users/{user}/sessions"
    try:
        sid = httpx.post(base, json={}).raise_for_status().json()["id"]
        t0 = time.time()
        r = httpx.post(f"{ORCH}/run", timeout=7200, json={
            "app_name": "orchestrator", "user_id": user, "session_id": sid,
            "new_message": {"role": "user", "parts": [{"text": f"Create a short course about {topic}."}]}})
        r.raise_for_status()
        s = httpx.get(f"{base}/{sid}", timeout=60).json()
    except httpx.HTTPError as e:
        print(f"FAILED {topic} rep {rep}: {e!r}", flush=True)
        return
    rounds = rounds_of(s["events"], t0)
    drafts, verdicts = s["state"].get("research_history", []), s["state"].get("judge_history", [])
    if not rounds or not len(rounds) == len(drafts) == len(verdicts):
        print(f"FAILED {topic} rep {rep}: {len(rounds)} rounds, {len(drafts)} drafts, {len(verdicts)} verdicts", flush=True)
        return
    for i, rd in enumerate(rounds):
        rd["draft"], rd["verdict"] = drafts[i], verdicts[i]
    row = {**META, "jobs": JOBS, "topic": topic, "rep": rep, "seconds": round(time.time() - t0, 1), "rounds": rounds}
    with LOCK:
        with open(OUT, "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        st = [v.get("status") if isinstance(v, dict) else "not-json" for v in verdicts]
        print(f"{row['seconds']:7.1f}s {topic} rep {rep}: {len(rounds)} rounds, {st}", flush=True)


def main() -> None:
    done = set()
    if os.path.exists(OUT):
        with open(OUT) as f:
            for line in f:
                r = json.loads(line)
                if all(r[k] == v for k, v in META.items()) and r["jobs"] == JOBS:
                    done.add((r["topic"], r["rep"]))
    todo = [(t, r) for r in range(int(os.environ.get("REPS", "1"))) for t in (sys.argv[1:] or TOPICS) if (t, r) not in done]
    with ThreadPoolExecutor(JOBS) as ex:
        list(ex.map(lambda a: run(*a), todo))


if __name__ == "__main__":
    main()
