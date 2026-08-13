# Brief for Claude Code

You're building out `tojo-signal-engine`, a pipeline that watches emergent-tech
news and podcasts and turns them into Instagram reel scripts for **Elite
Financial Team (EFT)**.

## Priority build order

1. **`agents/news_monitor.py`** — Wire up real fetching:
   - Moonshots Podcast (Peter Diamandis) RSS feed — find the current feed URL,
     don't guess it.
   - 2–3 verified news sources for quantum computing, biotech/longevity, and
     frontier AI (e.g. established outlets, not aggregators or blogs).
   - Store fetched items in `logs/run_log.md` with a hash/ID so nothing gets
     processed twice.

2. **`agents/relevance_filter.py`** — Score each item against the topics in
   `config/sources.yaml`. Keep it simple at first (keyword match), then
   optionally upgrade to an LLM relevance call.

3. **`agents/content_generator.py`** — Turn a scored item into a script
   following `content/style_guide.md`. Output should be a single markdown
   file per script, saved to `content/scripts/`.

4. Only after 1–3 work end-to-end on a single item: add scheduling (cron or a
   simple loop), then batching.

## Ground rules

- **Cite sources.** Every script must name where the claim came from
  (podcast episode + timestamp, or article + outlet). No claim without a
  source — this is going on a financial literacy brand's page, credibility is
  the whole point.
- **No hype for hype's sake.** The audience is people trying to figure out
  how to actually position themselves — money, skills, timing — not people
  who want to be scared or hyped about "the Singularity." Tone: clear-eyed,
  useful, hopeful.
- **Don't fabricate quotes or stats.** If a transcript isn't available, say
  so in the script draft rather than inventing what was said.
- **Ask before publishing.** This pipeline should produce drafts. Actually
  posting to Instagram is a separate, explicit step — don't wire up
  auto-posting unless asked directly.

## Open questions to raise with the user (Kep) before building further

- Which specific news sources/outlets does he trust for quantum, biotech,
  and AI coverage?
- Does he have Moonshots Podcast transcripts available, or should the agent
  work from show notes / audio-to-text?
- What's the EFT Instagram's current posting cadence and reel length target?
- Any existing EFT brand voice doc beyond what's drafted in
  `content/style_guide.md`?
