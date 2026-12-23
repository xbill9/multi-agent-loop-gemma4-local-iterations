"""Build courses from the first N rounds of recorded runs, with the real content builder agent.

    python3 scripts/build_courses.py results/runs.jsonl results/courses.jsonl

For each run and each N in ROUNDS (default 1,2,3,5,10) the builder gets either
  last  the request, the last draft and each round's verdict and feedback (BUILDER_CONTEXT=last)
  all   the request, then every draft with its verdict, in order (BUILDER_CONTEXT=drafts)
At N=1 the two are built once, as "last". Courses already in the output are skipped.
"""

import asyncio
import json
import os
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, "shared"), os.path.join(ROOT, "agents", "content_builder")]
import otel_compat  # noqa: E402,F401  (before google.adk)
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402
from loop_policy import builder_message  # noqa: E402

ROUNDS = [int(n) for n in os.environ.get("ROUNDS", "1,2,3,5,10").split(",")]
JOBS = int(os.environ.get("JOBS", "4"))


def message(run: dict, n: int, context: str) -> str:
    rounds = run["rounds"][:n]
    return builder_message(f"Create a short course about {run['topic']}.", [r["draft"] for r in rounds],
                           [r["verdict"] for r in rounds], "drafts" if context == "all" else "last")


async def main(src: str, dst: str) -> None:
    os.environ.setdefault("GEMMA_MODEL", "gemma-4-" + os.environ["MODEL"])
    from agent import root_agent
    keys = ("model", "hw", "critique", "topic", "rep")
    done = set()
    if os.path.exists(dst):
        with open(dst) as f:
            done = {(*(r[k] for k in keys), r["n"], r["context"]) for r in map(json.loads, f)}
    with open(src) as f:
        runs = [r for r in map(json.loads, f) if r["model"] == os.environ["MODEL"]]
    todo = [(r, n, c) for r in runs for n in ROUNDS if n <= len(r["rounds"])
            for c in (("last",) if n == 1 else ("last", "all")) if (*(r[k] for k in keys), n, c) not in done]
    print(f"{len(todo)} courses to build", flush=True)
    runner, gate = InMemoryRunner(agent=root_agent, app_name="b"), asyncio.Semaphore(JOBS)

    async def one(run, n, context):
        async with gate:
            t0, course, tokens = time.monotonic(), "", None
            s = await runner.session_service.create_session(app_name="b", user_id="u")
            msg = types.Content(role="user", parts=[types.Part(text=message(run, n, context))])
            async for e in runner.run_async(user_id="u", session_id=s.id, new_message=msg):
                if e.usage_metadata:
                    tokens = e.usage_metadata.prompt_token_count
                if e.content and e.content.parts:
                    course = "".join(p.text or "" for p in e.content.parts) or course
            row = {**{k: run[k] for k in keys}, "n": n, "context": context, "prompt_tokens": tokens, "jobs": JOBS,
                   "seconds": round(time.monotonic() - t0, 1), "course": course}
            with open(dst, "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    results = await asyncio.gather(*(one(*t) for t in todo), return_exceptions=True)
    failed = [r for r in results if isinstance(r, BaseException)]
    print(f"done, {len(failed)} failed", *map(repr, failed[:3]), flush=True)


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:3]))
