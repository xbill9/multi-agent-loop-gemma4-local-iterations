"""Offline tests: no model, no server, no network."""

import importlib.util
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


class BuilderTitle(unittest.TestCase):
    def setUp(self):
        path = os.path.join(ROOT, "agents", "content_builder", "agent.py")
        spec = importlib.util.spec_from_file_location("builder_agent", path)
        self.builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.builder)

    def clean(self, text):
        r = SimpleNamespace(content=types.Content(role="model", parts=[types.Part(text=text)]))
        self.builder.drop_own_name(None, r)
        return r.content.parts[0].text

    def test_own_name_before_the_title_is_removed(self):
        self.assertEqual(self.clean("content_builder\n# T\nbody"), "# T\nbody")
        self.assertEqual(self.clean("content_builder: I will now write.\n\n# T\n## A"), "# T\n## A")

        self.assertEqual(self.clean("As **content_builder**, I have written it.\n\n# T"), "# T")

    def test_other_text_is_kept(self):
        for text in ("# T\ncontent_builder\n# U", "content_builder with no title", "## A\ntext"):
            self.assertEqual(self.clean(text), text)


if __name__ == "__main__":
    unittest.main()
