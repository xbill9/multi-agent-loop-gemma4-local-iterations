import os
import time
from typing import Any

import httpx
from google.adk.agents import Agent
from google.genai import types

import local_search
from gemma import gemma_model

# google_search is a Gemini built-in tool, so with a local model the researcher
# searches Wikipedia instead: a plain function tool, no API key.
WIKI_API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "adk-research-demo/1.0"


# WIKI_CORPUS=<articles.json> searches that file instead of the network (shared/local_search.py).
WIKI_CORPUS = os.environ.get("WIKI_CORPUS")


def _wiki_pages(query: str) -> list[dict]:
    with httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT}) as client:
        for attempt in range(5):
            r = client.get(WIKI_API, params={
                "action": "query", "format": "json", "formatversion": 2,
                "generator": "search", "gsrsearch": query, "gsrlimit": 3,
                "prop": "extracts|info", "exintro": 1, "explaintext": 1,
                "exchars": 1200, "inprop": "url",
            })
            if r.status_code != 429 or attempt == 4:
                break
            wait = r.headers.get("retry-after", "")
            time.sleep(min(int(wait) if wait.isdigit() else 2 ** (attempt + 1), 60))
        r.raise_for_status()
    pages = sorted(r.json().get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
    return [{"title": p["title"], "url": p.get("fullurl", ""), "text": p.get("extract", "")} for p in pages]


def search_wikipedia(query: str) -> dict[str, Any]:
    """Searches English Wikipedia and returns the introductions of the top articles.

    Args:
        query (str): What to search for, in a few words.
    Returns:
        Up to three articles, each with its title, URL and introduction text.
    """
    try:
        articles = local_search.search(WIKI_CORPUS, query) if WIKI_CORPUS else _wiki_pages(query)
    except httpx.HTTPError as e:
        return {"status": "error", "error_message": f"Wikipedia search failed: {e}"}
    if not articles:
        return {"status": "error", "error_message": f"No Wikipedia articles found for '{query}'."}
    return {"status": "success", "articles": articles}


def search_first(callback_context, llm_request):
    """Requires a tool call when the latest turn is a request rather than a search result.

    Asked in words alone, Gemma 4 E2B sometimes answers from its own knowledge without searching.
    """
    last = llm_request.contents[-1] if llm_request.contents else None
    if last and not any(p.function_response for p in last.parts or []):
        llm_request.config.tool_config = types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(mode="ANY"))
    return None


# --- Researcher Agent ---
researcher = Agent(
    name="researcher",
    model=gemma_model(),
    description="Gathers information on a topic using Wikipedia search.",
    instruction="""
    You are an expert researcher. Your goal is to find comprehensive and accurate information on the user's topic.
    Always call the search_wikipedia tool first, even when you already know the topic, then summarize what it returned clearly.
    If you receive feedback that your research is insufficient, use the feedback to refine your next search.
    After searching, provide your research directly as text.
    """,
    tools=[search_wikipedia],
    before_model_callback=search_first,
)

root_agent = researcher
