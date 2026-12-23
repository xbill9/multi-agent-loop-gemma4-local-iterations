"""When to stop the research loop, computed in code from the drafts alone (no model call).

`specifics(text)` is the set of numbers and proper names in a draft. A round's novelty is how many of
its specifics appeared in no earlier draft. The orchestrator uses should_stop() live, and
scripts/analyze.py replays the same function over recorded runs. builder_message() is likewise the one
text both the app and the measurements send to the content builder.
"""

import re

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_NAME = re.compile(r"\b[A-Z][A-Za-z0-9'\u2019-]*[a-z0-9][A-Za-z0-9'\u2019-]*(?:\s+[A-Z][A-Za-z0-9'\u2019-]+)*")


def specifics(text: str) -> set[str]:
    """Numbers, and capitalized words that do not merely open a sentence, bullet or heading."""
    out = {n.replace(",", "") for n in _NUM.findall(text) if len(n.replace(",", "")) > 1}
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        line = re.sub(r"[*_`]", "", line)
        for m in _NAME.finditer(line):
            before = line[:m.start()].rstrip()
            if not before or before[-1] in ".!?:-\u2022\u2013\u2014(\"\u201c":
                continue
            out.add(m.group().lower())
    return out


def novelty(drafts: list[str]) -> list[tuple[int, int]]:
    """Per round: (specifics not in any earlier draft, specifics seen so far including this round)."""
    seen: set[str] = set()
    out = []
    for d in drafts:
        s = specifics(d)
        new = len(s - seen)
        seen |= s
        out.append((new, len(seen)))
    return out


def should_stop(drafts: list[str], min_gain: float) -> bool:
    """True once the latest round added less than min_gain of everything found so far.

    Needs two rounds: the first has nothing to compare with.
    """
    if len(drafts) < 2:
        return False
    new, total = novelty(drafts)[-1]
    return total == 0 or new / total < min_gain


def rounds_in_budget(budget_s: float, first_round_s: float, next_round_s: float, builder_s: float) -> int:
    """Most rounds that fit a time budget; at least 1, because the builder needs one draft."""
    left = budget_s - builder_s - first_round_s
    return 1 if left < 0 else 1 + int(left // next_round_s)


def room_for_another(elapsed_s: float, last_round_s: float, budget_s: float) -> bool:
    """Whether one more round and the builder fit the budget, judged from this machine's own last round.

    The builder is taken as 1.4 times a round: the slowest ratio measured was 1.36 (E2B on a laptop CPU).
    """
    return elapsed_s + last_round_s * (1 + 1.4) <= budget_s


def verdict_line(i: int, v) -> str:
    return f"Round {i}: {v.get('status', 'unknown')}. {v.get('feedback', '')}" if isinstance(v, dict) else f"Round {i}: {v}"


def builder_message(request: str, drafts: list[str], verdicts: list, context: str) -> str:
    """What the content builder reads. context: "drafts" is every draft with its verdict, in order;
    "last" is the last draft plus each round's verdict and feedback."""
    text = f"User request: {request}\n\n"
    if context == "drafts":
        return text + "\n\n".join(f"research_findings, round {i}:\n{d}\n\nJudge, {verdict_line(i, v)}"
                                  for i, (d, v) in enumerate(zip(drafts, verdicts), 1))
    lines = "\n".join(verdict_line(i, v) for i, v in enumerate(verdicts, 1))
    return (text + "Judge feedback on each research round (the research below is the last round):\n"
            + lines + f"\n\nresearch_findings:\n{drafts[-1]}")
