"""
content_generator.py

Turns a scored, relevant item into a reel script following
content/style_guide.md, and saves it to content/scripts/.

STATUS: stub. Claude Code should:
  - Load content/style_guide.md as the system prompt / style reference
  - Call Claude (Anthropic API) with the item's source material (transcript
    excerpt, article summary) and ask for a script following the 4-part
    structure in the style guide
  - Require the model to cite its source inline and flag any claim it
    can't source
  - Save output as content/scripts/<date>-<slug>.md
"""

from pathlib import Path
from datetime import date

SCRIPTS_DIR = Path(__file__).parent.parent / "content" / "scripts"
STYLE_GUIDE = Path(__file__).parent.parent / "content" / "style_guide.md"


def generate_script(scored_item: dict) -> str:
    """TODO: call the Anthropic API with style_guide.md + scored_item,
    return a markdown script."""
    raise NotImplementedError("Wire up script generation for: " + scored_item.get("title", "unknown"))


def save_script(slug: str, content: str) -> Path:
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = SCRIPTS_DIR / f"{date.today().isoformat()}-{slug}.md"
    out_path.write_text(content)
    return out_path


if __name__ == "__main__":
    print("Stub — see CLAUDE.md for build order.")
