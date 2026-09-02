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
│   ├── video_builder.py        # Renders a faceless vertical reel (captions + ffmpeg)
│   ├── packager.py             # Bundles script + caption + reel for human review
│   └── pipeline.py             # monitor → filter → generate → bundle, end-to-end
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

# Review bundle per episode — script + Instagram caption + faceless reel video,
# dropped in content/output/<date>-<slug>/ for you to approve and post:
python agents/pipeline.py --bundle
python agents/pipeline.py --bundle --no-video   # script + caption only

# Useful flags:
python agents/pipeline.py --limit 3          # cap items processed this run
python agents/pipeline.py --min-score 0.5    # relevance cutoff (0.0–1.0)
python agents/pipeline.py --use-llm-scoring  # score with Claude instead of keywords
```

## Posting (review-first)

`--bundle` produces a folder per episode with the script, a ready-to-paste
Instagram caption + hashtags, and a vertical reel video. **Nothing is posted
automatically** — you review each bundle and post it yourself (per the
`CLAUDE.md` "ask before publishing" rule). The reel is currently silent; a
voiceover drops in by wiring `synthesize_voice()` in `video_builder.py` to a
TTS provider (e.g. ElevenLabs).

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

Also working: `--bundle` turns each relevant episode into a review folder
(script + Instagram caption + faceless reel video) for manual posting.

Not yet wired: voiceover on the reels (TTS hook is stubbed in
`video_builder.py`), news outlets beyond the podcast (Kep to name trusted
sources — see the open questions in `CLAUDE.md`), transcript pulls (scripts
currently work from show notes), auto-posting to Instagram, scheduling, and
batching.
