"""The model every LLM agent here uses: Gemma 4 on the local GPU, served by llama.cpp (./serve.sh).

ADK reaches llama-server's OpenAI-compatible endpoint through LiteLLM.
    GEMMA_MODEL        gemma-4-e2b (default), the alias serve.sh gives the server
    GEMMA_API          http://127.0.0.1:8080/v1
    GEMMA_RETRY_EMPTY  1 (default): ask again, up to twice, when a turn comes back with no tool call and
                       no text, or no text but the agent's own name. At Gemma 4's sampling settings
                       the model sometimes ends its turn at once; 0 turns the retry off.
"""

import os
import re

from google.adk.models.lite_llm import LiteLlm


def own_name(llm_request) -> str:
    """The agent name ADK puts in the system instruction, or ""."""
    config = getattr(llm_request, "config", None)
    found = re.search(r'Your internal name is "([^"]+)"', str(getattr(config, "system_instruction", "") or ""))
    return found.group(1) if found else ""


class RetryEmptyLiteLlm(LiteLlm):
    """LiteLlm that asks again when the model returns an empty turn: no tool call, and no text beyond
    the agent's own name."""

    async def generate_content_async(self, llm_request, stream=False):
        tries = 3 if os.environ.get("GEMMA_RETRY_EMPTY", "1") == "1" else 1
        name = own_name(llm_request)
        for attempt in range(tries):
            responses = [
                r
                async for r in super().generate_content_async(llm_request, stream=stream)
            ]
            parts = [
                p
                for r in responses
                if r.content and r.content.parts
                for p in r.content.parts
            ]
            text = "".join(p.text or "" for p in parts if not p.thought).strip(" \n\t*`#:.")
            if (
                text not in ("", name)
                or any(p.function_call for p in parts)
                or attempt == tries - 1
            ):
                for r in responses:
                    yield r
                return


def gemma_model() -> LiteLlm:
    return RetryEmptyLiteLlm(
        model="openai/" + os.environ.get("GEMMA_MODEL", "gemma-4-e2b"),
        api_base=os.environ.get("GEMMA_API", "http://127.0.0.1:8080/v1"),
        api_key="local",  # llama-server checks no key; LiteLLM needs one set
    )
