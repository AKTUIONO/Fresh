"""
relevance_filter.py

Scores a fetched item (podcast episode or article) against the topics in
config/sources.yaml to decide whether it's worth turning into a reel.

STATUS: stub. Claude Code should:
  - Start with simple keyword matching against config['topics']
  - Optionally upgrade to an LLM call (Claude via the Anthropic API) that
    scores relevance + suggests the strongest angle for EFT's audience
  - Return a score + short rationale for each item so low-relevance items
    can be filtered out before content generation
"""

from typing import TypedDict


class ScoredItem(TypedDict):
    title: str
    source: str
    score: float          # 0.0 - 1.0
    rationale: str
    angle_suggestion: str  # why this matters for the EFT audience


def score_item(item: dict, topics: list[str]) -> ScoredItem:
    """TODO: implement real scoring. Currently a placeholder."""
    raise NotImplementedError("Implement relevance scoring against: " + ", ".join(topics))


if __name__ == "__main__":
    print("Stub — see CLAUDE.md for build order.")
