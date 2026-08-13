"""
news_monitor.py

Pulls new items (podcast episodes + news articles) from the sources listed
in config/sources.yaml and logs them for downstream processing.

STATUS: stub. Claude Code should:
  - Load config/sources.yaml
  - For each podcast: fetch the RSS feed, find episodes newer than the last
    logged run, pull title/show notes/audio URL
  - For each news source: fetch recent articles matching the listed topics
  - Append new items to logs/run_log.md with a unique ID / hash so repeat
    runs don't reprocess the same item
  - Print a summary of what's new
"""

import yaml
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config" / "sources.yaml"
LOG_PATH = Path(__file__).parent.parent / "logs" / "run_log.md"


def load_config():
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def fetch_podcast_episodes(podcast_config):
    """TODO: fetch and parse the podcast RSS feed, return new episodes."""
    raise NotImplementedError("Wire up RSS fetching for: " + podcast_config.get("name", "unknown"))


def fetch_news_items(source_config):
    """TODO: fetch recent articles for a given news source/topic."""
    raise NotImplementedError("Wire up news fetching for: " + source_config.get("name", "unknown"))


def main():
    config = load_config()

    print(f"Tracking {len(config['podcasts'])} podcast(s) and "
          f"{len(config['news_sources'])} news source(s).")

    # TODO: loop through config['podcasts'] and config['news_sources'],
    # call the fetch functions above, and write results to LOG_PATH.

    print("Stub run complete — no live fetching wired up yet. "
          "See CLAUDE.md for build order.")


if __name__ == "__main__":
    main()
