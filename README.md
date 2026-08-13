# TOJO Signal Engine

Content pipeline that watches the fast-moving world of emergent tech — quantum
computing, biotech, longevity, AI, and "the Singularity" broadly — and turns
verified news + podcast episodes (starting with Peter Diamandis' **Moonshots**)
into reel-ready scripts for Elite Financial Team's Instagram.

Goal: help the average person position themselves in a world that's
compounding faster than most institutions can explain. Signal over noise,
sourced, and framed for people building wealth and faith at the same time.

## How this is meant to be used

The pipeline is wired end-to-end: it fetches the Moonshots podcast feed,
scores new episodes against the tracked topics, and drafts a reel script per
relevant episode using Claude and the EFT style guide.

Point new agents at `CLAUDE.md` first — that's the brief for anyone (human or
agent) working in this repo, including the ground rules every script must
follow (cite sources, no fabricated quotes/stats, drafts only).

## Structure

```
tojo-signal-engine/
├── CLAUDE.md                  # Instructions for Claude Code / agents working here
├── config/
│   └── sources.yaml            # Podcasts, news feeds, and topics to track
├── agents/
│   ├── news_monitor.py         # Pulls new episodes/articles since last run (dedup via run_log.md)
│   ├── relevance_filter.py     # Scores items against config/sources.yaml topics (keyword or LLM)
│   ├── content_generator.py    # Turns a scored item into a reel script via Claude
│   └── pipeline.py             # monitor → filter → generate, end-to-end
├── content/
│   ├── style_guide.md          # Voice, format, and EFT brand rules for reels
│   ├── scripts/                # Generated reel scripts land here
│   └── output/                 # Any rendered assets (captions, thumbnails)
└── logs/
    └── run_log.md              # Simple run history so nothing gets repeated
```

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env      # add ANTHROPIC_API_KEY

# See what's new and how it scores, without calling the API or generating:
python agents/pipeline.py --dry-run

# Full run: fetch new episodes, score them, draft a reel script for each
# relevant one into content/scripts/ (needs ANTHROPIC_API_KEY):
python agents/pipeline.py

# Useful flags:
python agents/pipeline.py --limit 3          # cap scripts generated this run
python agents/pipeline.py --min-score 0.5    # relevance cutoff (0.0–1.0)
python agents/pipeline.py --use-llm-scoring  # score with Claude instead of keywords
```

Each stage is also runnable on its own (`python agents/news_monitor.py`,
`python agents/relevance_filter.py`). The model is configurable via the
`ANTHROPIC_MODEL` env var (defaults to `claude-opus-5`; set `claude-sonnet-5`
to trade some quality for lower cost).

## Status

Working end-to-end for the **Moonshots** podcast feed:
- `news_monitor.py` fetches the live RSS feed and dedups via `logs/run_log.md`.
- `relevance_filter.py` scores episodes against the tracked topics (keyword
  matching by default, optional Claude scoring).
- `content_generator.py` drafts a sourced, style-guide-compliant reel script
  per episode.

Not yet wired: news outlets beyond the podcast (Kep to name trusted sources —
see the open questions in `CLAUDE.md`), transcript pulls (scripts currently
work from show notes), scheduling, and batching.
