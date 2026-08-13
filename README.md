# TOJO Signal Engine

Content pipeline that watches the fast-moving world of emergent tech — quantum
computing, biotech, longevity, AI, and "the Singularity" broadly — and turns
verified news + podcast episodes (starting with Peter Diamandis' **Moonshots**)
into reel-ready scripts for Elite Financial Team's Instagram.

Goal: help the average person position themselves in a world that's
compounding faster than most institutions can explain. Signal over noise,
sourced, and framed for people building wealth and faith at the same time.

## How this is meant to be used

This repo is a **scaffold**, not a finished bot. It's built to be handed to
Claude Code, which will:
1. Fill in the actual API integrations (podcast RSS, news APIs, transcript
   pulls)
2. Implement the content-generation prompts in `agents/`
3. Iterate on output format/voice using the style guide in `content/`

Open this folder in Claude Code and point it at `CLAUDE.md` first — that's
the brief for any agent working in this repo.

## Structure

```
tojo-signal-engine/
├── CLAUDE.md                  # Instructions for Claude Code / agents working here
├── config/
│   └── sources.yaml            # Podcasts, news feeds, and topics to track
├── agents/
│   ├── news_monitor.py         # Pulls new episodes/articles since last run
│   ├── relevance_filter.py     # Scores items against config/sources.yaml topics
│   └── content_generator.py    # Turns a scored item into a reel script
├── content/
│   ├── style_guide.md          # Voice, format, and EFT brand rules for reels
│   ├── scripts/                # Generated reel scripts land here
│   └── output/                 # Any rendered assets (captions, thumbnails)
└── logs/
    └── run_log.md              # Simple run history so nothing gets repeated
```

## Quick start (once Claude Code fills in the integrations)

```bash
pip install -r requirements.txt
cp .env.example .env      # add API keys
python agents/news_monitor.py
```

## Status

Scaffold only — no live API calls wired up yet. See `CLAUDE.md` for the
build order.
