"""The model every LLM agent here uses: Gemma 4 on the local GPU, served by llama.cpp (./serve.sh).

ADK reaches llama-server's OpenAI-compatible endpoint through LiteLLM.
    GEMMA_MODEL        gemma-4-e2b (default), the alias serve.sh gives the server
    GEMMA_API          http://127.0.0.1:8080/v1
    GEMMA_RETRY_EMPTY  1 (default): ask again, up to twice, when a turn comes back with no text and
                       no tool call. At Gemma 4's sampling settings the model sometimes ends its turn
                       at once after reading tool results; 0 turns the retry off.
"""

import os

from google.adk.models.lite_llm import LiteLlm


class RetryEmptyLiteLlm(LiteLlm):
    """LiteLlm that asks again when the model returns an empty turn: no text and no tool call."""

    async def generate_content_async(self, llm_request, stream=False):
        tries = 3 if os.environ.get("GEMMA_RETRY_EMPTY", "1") == "1" else 1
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
            if (
                any((p.text or "").strip() or p.function_call for p in parts)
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
