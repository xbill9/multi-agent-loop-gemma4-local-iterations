"""Offline tests of the orchestrator's loop: the settings, run with stand-in research and judge agents."""

import asyncio
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RUN = """
import asyncio, json, sys, time
sys.path[:0] = [%r, %r]
import otel_compat
from google.adk.agents import BaseAgent
from google.adk.events import Event
from google.adk.runners import InMemoryRunner
from google.genai import types
import agent as o

class Fake(BaseAgent):
    async def _run_async_impl(self, ctx):
        await asyncio.sleep(0.2)
        n = len(ctx.session.state.get("research_history") or [])
        text = f"found in 18{n}5" if self.name == "researcher" else json.dumps({"status": VERDICTS[n - 1], "feedback": "x"})
        yield Event(author=self.name, content=types.Content(role="model", parts=[types.Part(text=text)]))

VERDICTS = ["fail", "pass", "pass"]
loop = o.research_loop
j = Fake(name="judge", before_agent_callback=o.fixed_critique, after_agent_callback=o.record_verdict)
r = Fake(name="researcher", after_agent_callback=o.record_research)
loop.sub_agents = [r, j, o.escalation_checker]

async def main():
    run = InMemoryRunner(agent=loop, app_name="t")
    s = await run.session_service.create_session(app_name="t", user_id="u")
    out = []
    for _ in range(2):
        msg = types.Content(role="user", parts=[types.Part(text="go")])
        async for _ in run.run_async(user_id="u", session_id=s.id, new_message=msg):
            pass
        st = (await run.session_service.get_session(app_name="t", user_id="u", session_id=s.id)).state
        out.append([len(st["research_history"]), len(st["judge_history"])])
    print("RESULT", json.dumps(out))
asyncio.run(main())
""" % (os.path.join(ROOT, "shared"), os.path.join(ROOT, "agents", "orchestrator"))


def rounds(**env) -> list:
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("LOOP_", "BUILDER_"))}
    p = subprocess.run([sys.executable, "-c", RUN], env={**clean, **env}, capture_output=True, text=True, timeout=120)
    for line in p.stdout.splitlines():
        if line.startswith("RESULT"):
            return json.loads(line[7:])
    raise RuntimeError(p.stderr[-1500:])


class Loop(unittest.TestCase):
    """Each case runs two requests in one session; the histories must hold only the latest request's rounds."""

    def test_settings(self):
        judge = {"LOOP_CRITIQUE": "judge", "LOOP_STOP": "judge"}
        cases = [({}, 2), ({"LOOP_MAX": "3"}, 3), ({"LOOP_MAX": "1"}, 1), ({**judge, "LOOP_MAX": "3"}, 2),
                 ({"LOOP_MAX": "5", "LOOP_BUDGET_S": "0.01"}, 1), ({"LOOP_MAX": "3", "LOOP_BUDGET_S": "900"}, 3),
                 ({"LOOP_CRITIQUE": "sourced"}, 2),
                 ({"LOOP_MAX": "5", "LOOP_STOP": "novelty", "LOOP_MIN_GAIN": "0.6"}, 2),  # round 2: 1 new of 2 seen
                 ({"LOOP_MAX": "3", "LOOP_STOP": "novelty", "LOOP_MIN_GAIN": "0.1"}, 3)]

        async def every():
            return await asyncio.gather(*(asyncio.to_thread(rounds, **e) for e, _ in cases))

        for (env, want), got in zip(cases, asyncio.run(every())):
            self.assertEqual(got, [[want, want]] * 2, env)

    def test_judge_rule_with_fixed_critique_is_refused(self):
        with self.assertRaisesRegex(RuntimeError, "LOOP_STOP=judge needs"):
            rounds(LOOP_STOP="judge")
        with self.assertRaisesRegex(RuntimeError, "LOOP_STOP=judge needs"):
            rounds(LOOP_STOP="judge", LOOP_CRITIQUE="sourced")


if __name__ == "__main__":
    unittest.main()
