"""
content_generator.py

Turns a scored, relevant item into a 60-second reel script that follows
content/style_guide.md, and saves it to content/scripts/.

Design:
  - Loads content/style_guide.md as the style reference (system prompt).
  - Calls Claude (Anthropic API) with the item's source material and asks for a
    script following the guide's 4-part structure.
  - Enforces the CLAUDE.md ground rules in the system prompt: cite the source
    inline, don't fabricate quotes/stats, flag any claim it can't source, keep
    the tone clear-eyed and useful (not hype).
  - Saves output as content/scripts/<date>-<slug>.md.

Requires ANTHROPIC_API_KEY. Model is configurable via the ANTHROPIC_MODEL env
var (defaults to claude-opus-5).
"""

import os
import re
from datetime import date
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent.parent / "content" / "scripts"
STYLE_GUIDE = Path(__file__).parent.parent / "content" / "style_guide.md"

GROUND_RULES = """
Non-negotiable rules for every script:
- CITE THE SOURCE inline. Name the podcast episode (+ date) or article + outlet
  the claim came from. No claim without a source — credibility is the whole point.
- DO NOT fabricate quotes, numbers, or events. Work only from the source material
  provided below. If the material doesn't contain what a section needs (e.g. no
  transcript, only show notes), say so plainly in a bracketed [NOTE: ...] rather
  than inventing it.
- Tone: clear-eyed, useful, hopeful — never doom ("AI will replace you") or hype
  ("get rich on quantum stocks now"). Both erode trust.
- Include the one-line education-not-financial-advice disclaimer where relevant.
- This is a DRAFT for human review. Do not write anything that assumes it will
  be auto-posted.
""".strip()


def _slug(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return (slug[:60] or "untitled").rstrip("-")


def _load_style_guide() -> str:
    if STYLE_GUIDE.exists():
        return STYLE_GUIDE.read_text(encoding="utf-8")
    return "(style guide missing — write a clear, sourced 60-second reel script)"


def generate_script(scored_item: dict) -> str:
    """Call Claude with the style guide + item material, return a markdown script.

    `scored_item` should carry the monitor/filter fields: title, source, link,
    published, summary, and (optionally) angle_suggestion.
    """
    from anthropic import Anthropic

    model = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5")
    client = Anthropic()

    system = (
        "You are a top short-form strategist writing Instagram reel scripts for "
        "Elite Financial Team (EFT), a financial-literacy brand. You turn "
        "Moonshots (Peter Diamandis) episodes into reels engineered to be SENT, "
        "SAVED, and re-watched — because in 2026 those signals, not follower "
        "count, drive reach. Follow this formula and style guide exactly:\n\n"
        f"{_load_style_guide()}\n\n{GROUND_RULES}"
    )

    source_material = (
        f"Title: {scored_item.get('title', '')}\n"
        f"Source: {scored_item.get('source', '')}\n"
        f"Date: {scored_item.get('published', '') or 'unknown'}\n"
        f"Link: {scored_item.get('link', '') or 'n/a'}\n"
        f"Suggested angle: {scored_item.get('angle_suggestion', '') or 'n/a'}\n\n"
        f"Source material (show notes / summary — this may be all that's "
        f"available, there may be no full transcript):\n"
        f"{scored_item.get('summary', '') or '(no summary provided)'}"
    )

    user = (
        "Write one reel (target 20-30s, never over 90s) from the source "
        "material below, following the formula: hook (lands in <1.7s) → hold → "
        "payoff (money/skills/timing) → move (save/send/follow + timing-based "
        "urgency, never fear or hype) → a looping last line.\n\n"
        "Output EXACTLY these sections, with these headers, and nothing else:\n\n"
        "# <short working title>\n\n"
        "HOOK OPTIONS:\n"
        "1. <hook — one of: cold-open result / contrarian / bold number / "
        "curiosity gap / direct question>\n"
        "2. <different hook type>\n"
        "3. <different hook type>\n\n"
        "ON-SCREEN BEATS:\n"
        "- <the chosen hook, punchy, <=9 words>\n"
        "- <beat 2, one idea>\n"
        "- <beat 3>\n"
        "- <payoff: what it means for you>\n"
        "- Save this • Send it to someone • Follow @eft\n\n"
        "VOICEOVER:\n"
        "<40-70 words of spoken narration matching the beats, conversational, "
        "no stage directions>\n\n"
        "SOURCE: <Moonshots episode name/number + date if known>\n\n"
        "CAPTION:\n"
        "<2-3 line Instagram caption that restates the hook and adds a save "
        "prompt, a 'send this to…' prompt, and 'Follow @eft for…', then 6-10 "
        "relevant hashtags>\n\n"
        "DISCLAIMER: This is education, not financial advice.\n\n"
        "Rules: only use what's in the source material below; if a beat isn't "
        "supported by it, write it as a clearly-labeled [NOTE: not in source] "
        "rather than inventing a quote or stat.\n\n"
        f"---\n{source_material}"
    )

    resp = client.messages.create(
        model=model,
        max_tokens=4000,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    if not text:
        raise RuntimeError(
            f"Model returned no text (stop_reason={resp.stop_reason})."
        )
    return text


def save_script(slug: str, content: str) -> Path:
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = SCRIPTS_DIR / f"{date.today().isoformat()}-{slug}.md"
    out_path.write_text(content, encoding="utf-8")
    return out_path


def generate_and_save(scored_item: dict) -> Path:
    """Generate a script for an item and save it. Returns the output path."""
    content = generate_script(scored_item)
    return save_script(_slug(scored_item.get("title", "untitled")), content)


if __name__ == "__main__":
    print("This module is driven by the pipeline (see agents/pipeline.py) or "
          "imported directly. It needs ANTHROPIC_API_KEY to call Claude.")
