"""Offline stand-in for the Wikipedia search: BM25 over passages of the articles in data/articles.json.

WIKI_CORPUS=<articles.json> makes the researcher's search_wikipedia use it. Same return shape as the
live search (three hits: title, URL, text): the best article's introduction, then the best passages. Every run then sees the same text, and a query that asks
for something more specific can reach a different passage.
"""

import json
import math
import re
from collections import Counter
from functools import lru_cache
from urllib.parse import quote

_STOP = set("a an and are as at by did do does for from how in is it its of on or that the this to was "
            "were what when where which who why with".split())


_SKIP = {"see also", "references", "external links", "further reading", "bibliography", "notes", "sources", "citations"}


def _terms(text: str) -> list[str]:
    return [t[:-1] if len(t) > 3 and t.endswith("s") else t
            for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP]


def passages(title: str, text: str, size: int = 1200) -> list[dict]:
    """Paragraphs joined up to `size` characters, never across a section heading."""
    out, section, buf, skip = [], "", "", False

    def flush():
        nonlocal buf
        if len(buf) > 80:
            out.append({"title": title + (f" ({section})" if section else ""),
                        "url": "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_")), "text": buf.strip()})
        buf = ""

    for para in text.split("\n"):
        head = re.match(r"(=+)\s*(.*?)\s*=+$", para.strip())
        if head:
            flush()
            section = head.group(2)
            if len(head.group(1)) == 2:  # subsections inherit from their section
                skip = section.lower() in _SKIP
            continue
        if skip:
            continue
        while len(para) > size:
            flush()
            cut = para.rfind(". ", 0, size) + 1 or size
            buf, para = para[:cut], para[cut:]
        if len(buf) + len(para) > size:
            flush()
        buf += para + "\n"
    flush()
    return out


@lru_cache
def _index(path: str):
    with open(path) as f:
        arts = json.load(f)
    docs, bags = [], []
    for title, a in arts.items():
        for d in passages(title, a["text"]):
            docs.append(d)
            bags.append(Counter(_terms(d["title"] + " " + a.get("aliases", "") + " " + d["text"])))
    df = Counter(t for b in bags for t in b)
    return docs, bags, df, sum(sum(b.values()) for b in bags) / len(bags)


def search(path: str, query: str, limit: int = 3) -> list[dict]:
    docs, bags, df, avg = _index(path)
    scored = []
    for i, b in enumerate(bags):
        n = sum(b.values())
        s = sum(math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5)) * b[t] * 2.2 / (b[t] + 1.2 * (0.25 + 0.75 * n / avg))
                for t in set(_terms(query)) if b[t])
        if s > 0:
            scored.append((-s, i))
    if not scored:
        return []
    hits = [docs[i] for _, i in sorted(scored)]
    lead = next(d for d in docs if d["url"] == hits[0]["url"])
    return [lead] + [d for d in hits if d is not lead][:limit - 1]
