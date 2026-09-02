"""
packager.py

Bundles a generated script into a review-ready folder so a human can approve
before anything is posted (the CLAUDE.md "ask before publishing" rule):

    content/output/<date>-<slug>/
        script.md     # the reel script
        caption.txt   # ready-to-paste Instagram caption + hashtags
        reel.mp4       # the faceless reel video

Posting stays manual by design — this produces the package, you post it.
"""

import re
from datetime import date
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent.parent / "content" / "output"

# Keyword -> hashtag, so captions get a few topic tags on top of the brand set.
_HASHTAGS = {
    "quantum": "#QuantumComputing",
    "qubit": "#QuantumComputing",
    "ai": "#AI",
    "agi": "#AGI",
    "artificial intelligence": "#ArtificialIntelligence",
    "biotech": "#Biotech",
    "longevity": "#Longevity",
    "crispr": "#Biotech",
    "robot": "#Robotics",
    "chip": "#Semiconductors",
    "education": "#FutureOfWork",
}
_BRAND_TAGS = ["#EliteFinancialTeam", "#FinancialLiteracy", "#EmergingTech", "#WealthBuilding"]


def _slug(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (title or "untitled").lower()).strip("-")
    return (slug[:60] or "untitled").rstrip("-")


def build_caption(item: dict, script_text: str) -> str:
    """Use the script's CAPTION section if present; else derive one."""
    m = re.search(r"caption\s*:\s*\n(.*?)(?:\n\s*\n(?:disclaimer|source|#)|\Z)",
                  script_text, flags=re.I | re.S)
    if m and m.group(1).strip():
        return m.group(1).strip() + "\n"

    from video_builder import parse_captions

    caps = parse_captions(script_text)
    hook = caps[0] if caps else item.get("title", "")

    text = f"{item.get('title', '')} {item.get('summary', '')}".lower()
    tags = []
    for kw, tag in _HASHTAGS.items():
        if kw in text and tag not in tags:
            tags.append(tag)
    tags = (tags + _BRAND_TAGS)[:12]

    source = item.get("source", "")
    published = item.get("published", "")
    src_line = f"Source: {source}" + (f" ({published})" if published else "")

    return (
        f"{hook}\n\n"
        f"Full breakdown in the reel. What this shift means for your money, "
        f"skills, and timing.\n\n"
        f"{src_line}\n"
        f"This is education, not financial advice.\n\n"
        f"{' '.join(tags)}\n"
    )


def build_bundle(item: dict, script_text: str, with_video: bool = True) -> Path:
    """Write a review bundle for one item. Returns the bundle directory."""
    slug = f"{date.today().isoformat()}-{_slug(item.get('title', 'untitled'))}"
    bundle = OUTPUT_DIR / slug
    bundle.mkdir(parents=True, exist_ok=True)

    (bundle / "script.md").write_text(script_text, encoding="utf-8")
    (bundle / "caption.txt").write_text(build_caption(item, script_text), encoding="utf-8")

    if with_video:
        from video_builder import build_reel

        source = item.get("source", "")
        if item.get("published"):
            source = f"{source}, {item['published']}"
        build_reel(script_text, bundle / "reel.mp4", label="EFT Signal", source=source)

    return bundle
