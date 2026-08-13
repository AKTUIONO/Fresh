"""
relevance_filter.py

Scores a fetched item (podcast episode or article) against the topics in
config/sources.yaml to decide whether it's worth turning into a reel.

Two modes:
  - Keyword matching (default): fast, no API calls, no key required. Counts how
    strongly the item's title + show notes hit the tracked topics.
  - LLM scoring (optional): if ANTHROPIC_API_KEY is set and use_llm=True, asks
    Claude to score relevance and suggest the strongest angle for EFT's
    audience. Falls back to keyword scoring on any error.

Both return the same ScoredItem shape so content_generator can consume either.
"""

import os
import re
from typing import TypedDict


class ScoredItem(TypedDict):
    title: str
    source: str
    score: float           # 0.0 - 1.0
    rationale: str
    angle_suggestion: str  # why this matters for the EFT audience


# Extra keywords per topic so a topic can match without an exact phrase hit.
# Keys are lowercased substrings; values are the topic they credit.
_TOPIC_KEYWORDS = {
    "quantum": "quantum computing",
    "qubit": "quantum computing",
    "biotech": "biotechnology",
    "gene ": "biotechnology",
    "crispr": "biotechnology",
    "genom": "biotechnology",
    "longevity": "longevity science",
    "lifespan": "longevity science",
    "aging": "longevity science",
    "anti-aging": "longevity science",
    "artificial intelligence": "artificial intelligence / AGI",
    " ai ": "artificial intelligence / AGI",
    "agi": "artificial intelligence / AGI",
    "machine learning": "artificial intelligence / AGI",
    "llm": "artificial intelligence / AGI",
    "robot": "emerging tech infrastructure (hardware + software)",
    "chip": "emerging tech infrastructure (hardware + software)",
    "semiconductor": "emerging tech infrastructure (hardware + software)",
    "compute": "emerging tech infrastructure (hardware + software)",
    "education": "future of education",
    "learning": "future of education",
    "singularity": '"the Singularity" / exponential change',
    "exponential": '"the Singularity" / exponential change',
    "abundance": '"the Singularity" / exponential change',
}


def _text_of(item: dict) -> str:
    return f"{item.get('title', '')} {item.get('summary', '')}".lower()


def _keyword_score(item: dict, topics: list) -> ScoredItem:
    text = _text_of(item)

    matched = set()
    # Direct topic-phrase hits (use the first word of each topic as a loose key).
    for topic in topics:
        head = re.split(r"[\s/(]", topic.strip().lower(), maxsplit=1)[0]
        if head and head in text:
            matched.add(topic)
    # Keyword/synonym hits.
    for kw, topic in _TOPIC_KEYWORDS.items():
        if kw in text:
            matched.add(topic)

    # Score: saturating — 2 solid topic hits is already strongly relevant.
    score = min(1.0, len(matched) / 2.0)

    if matched:
        topics_str = ", ".join(sorted(matched))
        rationale = f"Matched {len(matched)} tracked topic(s): {topics_str}."
        angle = (
            f"Ties {item.get('title', 'this item')!r} to {sorted(matched)[0]} — "
            "frame it as what this shift means for the average person's money, "
            "skills, and timing."
        )
    else:
        rationale = "No tracked topics matched title or show notes."
        angle = "Low relevance for EFT's emerging-tech focus; likely skip."

    return ScoredItem(
        title=item.get("title", ""),
        source=item.get("source", ""),
        score=round(score, 2),
        rationale=rationale,
        angle_suggestion=angle,
    )


def _llm_score(item: dict, topics: list) -> ScoredItem:
    """Ask Claude to score relevance + suggest an angle. Raises on any failure
    so the caller can fall back to keyword scoring."""
    import json

    from anthropic import Anthropic

    model = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5")
    client = Anthropic()

    system = (
        "You score how relevant a tech news item or podcast episode is for "
        "Elite Financial Team (EFT), a financial-literacy brand whose Instagram "
        "audience is everyday people trying to position themselves — money, "
        "skills, timing — in a fast-moving tech world. High relevance = the item "
        "clearly connects to one of their tracked topics AND has a concrete "
        '"what this means for you" angle. Respond ONLY with the JSON object.'
    )
    user = (
        f"Tracked topics: {', '.join(topics)}\n\n"
        f"Item title: {item.get('title', '')}\n"
        f"Source: {item.get('source', '')}\n"
        f"Show notes / summary:\n{item.get('summary', '')[:2000]}\n\n"
        "Return JSON with keys: score (0.0-1.0 float), rationale (one sentence), "
        "angle_suggestion (one sentence on why it matters for the EFT audience)."
    )

    resp = client.messages.create(
        model=model,
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = next((b.text for b in resp.content if b.type == "text"), "").strip()
    # Be tolerant of markdown fences around the JSON.
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    data = json.loads(text)

    return ScoredItem(
        title=item.get("title", ""),
        source=item.get("source", ""),
        score=round(float(data["score"]), 2),
        rationale=str(data["rationale"]),
        angle_suggestion=str(data["angle_suggestion"]),
    )


def score_item(item: dict, topics: list, use_llm: bool = False) -> ScoredItem:
    """Score one item against the tracked topics.

    use_llm=True upgrades to a Claude relevance call when ANTHROPIC_API_KEY is
    set, and silently falls back to keyword scoring if the call fails.
    """
    if use_llm and os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return _llm_score(item, topics)
        except Exception as e:  # noqa: BLE001 — any failure → keyword fallback
            print(f"  (LLM scoring failed, using keyword fallback: {e})")
    return _keyword_score(item, topics)


if __name__ == "__main__":
    # Quick self-check against a synthetic item.
    demo = {
        "title": "Quantum computing breakthrough and the future of AI",
        "source": "Moonshots with Peter Diamandis",
        "summary": "Peter and guests discuss qubits, AGI timelines, and longevity science.",
    }
    demo_topics = [
        "quantum computing", "artificial intelligence / AGI", "longevity science",
    ]
    scored = score_item(demo, demo_topics)
    print(f"score={scored['score']}  {scored['rationale']}")
    print(f"angle: {scored['angle_suggestion']}")
