"""
news_monitor.py

Pulls new items (podcast episodes + news articles) from the sources listed
in config/sources.yaml and logs them so downstream agents don't reprocess
anything twice.

What it does:
  - Loads config/sources.yaml
  - Fetches each podcast RSS feed and each news feed (feedparser handles both
    RSS and Atom), pulling title / show notes / link / audio URL / date
  - Assigns each item a stable ID (hash of its feed GUID, or link+title)
  - Reads logs/run_log.md to see what's already been logged, and returns only
    the items that are new since the last run
  - Appends the new items to logs/run_log.md (with their IDs) so repeat runs
    skip them

Run directly for a quick check:

    python agents/news_monitor.py
"""

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

import feedparser

CONFIG_PATH = Path(__file__).parent.parent / "config" / "sources.yaml"
LOG_PATH = Path(__file__).parent.parent / "logs" / "run_log.md"

# A logged item line looks like:  - `a1b2c3d4e5f6` — 2026-08-13 — [podcast] Title...
# We only need the ID (inside backticks) to dedup.
_LOG_ID_RE = re.compile(r"`([0-9a-f]{12})`")


def load_config():
    import yaml

    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def _item_id(entry) -> str:
    """Stable 12-char ID for a feed entry.

    Prefer the feed's own GUID/id; fall back to link+title so items without a
    guid still dedup consistently.
    """
    basis = entry.get("id") or entry.get("guid") or ""
    if not basis:
        basis = (entry.get("link", "") + "|" + entry.get("title", "")).strip()
    return hashlib.sha1(basis.encode("utf-8")).hexdigest()[:12]


def _clean(text: str, limit: int = 1500) -> str:
    """Strip HTML tags/entities from show notes and collapse whitespace."""
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)          # drop tags
    text = re.sub(r"&[a-zA-Z#0-9]+;", " ", text)  # drop entities
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _published(entry) -> str:
    """Best-effort ISO date for the entry, else empty string."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime(*parsed[:6], tzinfo=timezone.utc).date().isoformat()
    return entry.get("published", "") or entry.get("updated", "")


def _audio_url(entry) -> str:
    """First audio enclosure URL, if any (podcasts)."""
    for enc in entry.get("enclosures", []) or []:
        if str(enc.get("type", "")).startswith("audio") or enc.get("href"):
            return enc.get("href", "") or enc.get("url", "")
    for link in entry.get("links", []) or []:
        if str(link.get("type", "")).startswith("audio"):
            return link.get("href", "")
    return ""


def _fetch_feed(url: str, source_name: str, item_type: str, limit: int = 10):
    """Fetch and normalize a single RSS/Atom feed into item dicts."""
    if not url:
        return []
    feed = feedparser.parse(url)
    if getattr(feed, "bozo", False) and not feed.entries:
        raise RuntimeError(f"Could not parse feed for {source_name!r}: {getattr(feed, 'bozo_exception', '')}")

    items = []
    for entry in feed.entries[:limit]:
        items.append({
            "id": _item_id(entry),
            "type": item_type,
            "source": source_name or feed.feed.get("title", "unknown"),
            "title": entry.get("title", "(untitled)").strip(),
            "published": _published(entry),
            "link": entry.get("link", ""),
            "audio_url": _audio_url(entry),
            "summary": _clean(entry.get("summary", "") or entry.get("description", "")),
        })
    return items


def fetch_podcast_episodes(podcast_config, limit: int = 10):
    """Fetch and parse a podcast RSS feed, return normalized episode items."""
    return _fetch_feed(
        podcast_config.get("rss_url", ""),
        podcast_config.get("name", ""),
        item_type="podcast",
        limit=limit,
    )


def fetch_news_items(source_config, limit: int = 10):
    """Fetch recent articles for a given news source feed."""
    return _fetch_feed(
        source_config.get("url", ""),
        source_config.get("name", ""),
        item_type="news",
        limit=limit,
    )


def load_seen_ids() -> set:
    """IDs of items already recorded in run_log.md."""
    if not LOG_PATH.exists():
        return set()
    return set(_LOG_ID_RE.findall(LOG_PATH.read_text(encoding="utf-8")))


def append_to_log(items) -> None:
    """Append new items to run_log.md as parseable, human-readable lines."""
    if not items:
        return
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"\n## Run {stamp} — {len(items)} new item(s)\n"]
    for it in items:
        lines.append(
            f"- `{it['id']}` — {it.get('published') or '?'} — "
            f"[{it['type']}] {it['title']} — {it['source']}"
        )
    lines.append("")  # trailing newline
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write("\n".join(lines))


def fetch_all_items(config, limit: int = 10):
    """Fetch every configured source (podcasts + news), returning all items."""
    items = []
    for podcast in config.get("podcasts", []) or []:
        items.extend(fetch_podcast_episodes(podcast, limit=limit))
    for source in config.get("news_sources", []) or []:
        items.extend(fetch_news_items(source, limit=limit))
    return items


def get_new_items(config=None, limit: int = 10, record: bool = True):
    """Return items not yet seen in run_log.md, and (by default) log them.

    This is the function downstream agents call.
    """
    config = config or load_config()
    seen = load_seen_ids()
    all_items = fetch_all_items(config, limit=limit)

    # De-dup within this batch too (a feed can list the same guid twice).
    new_items, batch_ids = [], set()
    for it in all_items:
        if it["id"] in seen or it["id"] in batch_ids:
            continue
        new_items.append(it)
        batch_ids.add(it["id"])

    if record:
        append_to_log(new_items)
    return new_items


def main():
    config = load_config()
    n_pods = len(config.get("podcasts", []) or [])
    n_news = len(config.get("news_sources", []) or [])
    print(f"Tracking {n_pods} podcast(s) and {n_news} news source(s).")

    new_items = get_new_items(config)
    if not new_items:
        print("No new items since the last run.")
        return

    print(f"\n{len(new_items)} new item(s):")
    for it in new_items:
        print(f"  [{it['type']}] {it['published'] or '?'} — {it['title']}")
    print(f"\nLogged to {LOG_PATH.relative_to(LOG_PATH.parent.parent)}")


if __name__ == "__main__":
    main()
