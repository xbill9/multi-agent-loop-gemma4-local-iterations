import re

from google.adk.agents import Agent

from gemma import gemma_model


def log_prompt_tokens(callback_context, llm_response):
    """Prints the prompt size of each model call, for comparing what the builder is sent."""
    usage = llm_response.usage_metadata
    if usage and usage.prompt_token_count:
        print(f"[content_builder] prompt_tokens={usage.prompt_token_count}", flush=True)
    return None


def drop_own_name(callback_context, llm_response):
    """Removes text before the course title when its first line names the agent.

    ADK tells each agent its internal name, and Gemma 4 E2B and E4B sometimes open the course with it.
    """
    for p in (llm_response.content.parts or []) if llm_response.content else []:
        if p.text and not p.thought:
            title = re.search(r"^# ", p.text, flags=re.M)
            if title and "content_builder" in p.text[:title.start()].strip().split("\n")[0]:
                p.text = p.text[title.start():]
            break
    return None


# --- Content Builder Agent ---
content_builder = Agent(
    name="content_builder",
    model=gemma_model(),
    description="Transforms research findings into a structured course.",
    instruction="""
    You are an expert course creator.
    Take the approved 'research_findings' and transform them into a well-structured, engaging course module.

    **Formatting Rules:**
    1. Start with a main title using a single `#` (H1).
    2. Use `##` (H2) for main section headings. These will be used for the Table of Contents.
    3. Use bullet points and clear paragraphs.
    4. Maintain a professional but engaging tone.

    Ensure the content directly addresses the user's original request.
    """,
    after_model_callback=[log_prompt_tokens, drop_own_name],
)

root_agent = content_builder
