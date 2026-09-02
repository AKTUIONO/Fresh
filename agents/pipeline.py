"""
pipeline.py

End-to-end run of the TOJO Signal Engine:

    monitor (new items)  ->  filter (score)  ->  generator (reel scripts)

    python agents/pipeline.py                # score + generate for new items
    python agents/pipeline.py --dry-run      # monitor + score only, no API/generation
    python agents/pipeline.py --limit 3      # cap how many scripts to generate
    python agents/pipeline.py --min-score 0.5 --use-llm-scoring

Behavior:
  - Loads .env if python-dotenv is installed (so ANTHROPIC_API_KEY is picked up).
  - Fetches items via news_monitor.get_new_items() (which logs them so they're
    not reprocessed next run).
  - Scores each with relevance_filter; keeps those at or above --min-score.
  - Generates a reel script per kept item with content_generator, saved to
    content/scripts/. If ANTHROPIC_API_KEY is missing, it scores and reports but
    skips generation (still a useful dry pass).
"""

import argparse
import os
import sys
from pathlib import Path

# Allow "python agents/pipeline.py" from the repo root.
sys.path.insert(0, str(Path(__file__).parent))

import content_generator
import news_monitor
import relevance_filter


def _load_env() -> None:
    """Load .env if python-dotenv is available; otherwise no-op."""
    try:
        from dotenv import load_dotenv

        load_dotenv(Path(__file__).parent.parent / ".env")
    except Exception:  # noqa: BLE001 — dotenv is optional
        pass


def run(min_score: float, limit: int, dry_run: bool, use_llm_scoring: bool,
        bundle: bool = False, no_video: bool = False) -> int:
    _load_env()
    config = news_monitor.load_config()
    topics = config.get("topics", [])

    print("== TOJO Signal Engine ==")
    new_items = news_monitor.get_new_items(config)
    if not new_items:
        print("No new items since the last run. Nothing to do.")
        return 0
    print(f"{len(new_items)} new item(s) fetched and logged.\n")

    # Score and keep the relevant ones.
    kept = []
    for item in new_items:
        scored = relevance_filter.score_item(item, topics, use_llm=use_llm_scoring)
        marker = "KEEP" if scored["score"] >= min_score else "skip"
        print(f"[{marker}] {scored['score']:.2f} — {item['title']}")
        print(f"        {scored['rationale']}")
        if scored["score"] >= min_score:
            kept.append({**item, **scored})

    if not kept:
        print(f"\nNo items scored at or above {min_score}. Done.")
        return 0

    print(f"\n{len(kept)} item(s) at or above {min_score}.")

    if dry_run:
        print("Dry run — skipping script generation.")
        return 0

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "\nANTHROPIC_API_KEY not set — scored the items but skipping script "
            "generation. Copy .env.example to .env and add your key, then re-run."
        )
        return 0

    # Generate scripts for the kept items (up to --limit).
    to_generate = kept[:limit] if limit else kept
    repo_root = Path(__file__).parent.parent
    verb = "review bundle(s)" if bundle else "script(s)"
    print(f"\nGenerating {len(to_generate)} {verb}...")
    for item in to_generate:
        try:
            script_text = content_generator.generate_script(item)
            if bundle:
                import packager

                out = packager.build_bundle(item, script_text, with_video=not no_video)
            else:
                out = content_generator.save_script(
                    content_generator._slug(item.get("title", "untitled")), script_text
                )
            print(f"  ✓ {out.relative_to(repo_root)}")
        except Exception as e:  # noqa: BLE001 — report and keep going
            print(f"  ✗ {item['title']}: {e}")

    if bundle:
        print("\nReview bundles are drafts — nothing is posted. Open each folder, "
              "check the script/caption, watch the reel, then post it yourself.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the TOJO Signal Engine pipeline.")
    parser.add_argument("--min-score", type=float, default=0.5,
                        help="Keep items scoring at or above this (0.0-1.0). Default 0.5.")
    parser.add_argument("--limit", type=int, default=0,
                        help="Max scripts to generate (0 = no cap). Default 0.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Monitor + score only; don't call the API or generate scripts.")
    parser.add_argument("--use-llm-scoring", action="store_true",
                        help="Use Claude for relevance scoring (needs ANTHROPIC_API_KEY).")
    parser.add_argument("--bundle", action="store_true",
                        help="Produce a review folder per item (script + caption + reel) "
                             "in content/output/, instead of just a script.")
    parser.add_argument("--no-video", action="store_true",
                        help="With --bundle, skip the reel video (script + caption only). "
                             "Use if ffmpeg/Pillow aren't installed.")
    args = parser.parse_args()

    sys.exit(run(args.min_score, args.limit, args.dry_run, args.use_llm_scoring,
                 args.bundle, args.no_video))


if __name__ == "__main__":
    main()
