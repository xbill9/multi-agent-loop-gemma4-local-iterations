"""Offline tests: no model, no server, no network."""

import os
import sys
import unittest
from types import SimpleNamespace

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "shared"))
import otel_compat  # noqa: E402,F401  (before google.adk)

sys.path.insert(0, os.path.join(ROOT, "agents", "researcher"))
from google.genai import types  # noqa: E402

import agent as researcher  # noqa: E402


def request(*contents):
    return SimpleNamespace(contents=list(contents), config=types.GenerateContentConfig())


class SearchFirst(unittest.TestCase):
    def test_user_turn_requires_a_tool_call(self):
        req = request(types.Content(role="user", parts=[types.Part(text="Erie Canal")]))
        researcher.search_first(None, req)
        self.assertEqual(req.config.tool_config.function_calling_config.mode, "ANY")

    def test_after_tool_result_the_model_may_answer(self):
        resp = types.Part(function_response=types.FunctionResponse(name="search_wikipedia", response={}))
        req = request(types.Content(role="user", parts=[resp]))
        researcher.search_first(None, req)
        self.assertIsNone(req.config.tool_config)


class Models(unittest.TestCase):
    def test_researcher_uses_local_gemma(self):
        from gemma import RetryEmptyLiteLlm
        self.assertIsInstance(researcher.root_agent.model, RetryEmptyLiteLlm)
        self.assertEqual(researcher.root_agent.model.model, "openai/gemma-4-e2b")


if __name__ == "__main__":
    unittest.main()
