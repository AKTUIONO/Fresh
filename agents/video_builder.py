"""
video_builder.py

Turns a reel script into a faceless vertical (1080x1920) reel video: styled
caption cards over a branded background, assembled with ffmpeg. Text is
rendered with Pillow (reliable, good-looking) and sequenced by ffmpeg, so
there's no fragile drawtext escaping.

By default the reel gets a silent audio track (so it's a valid MP4 for
Instagram). Drop in a voiceover by wiring synthesize_voice() to a TTS provider
(ElevenLabs / OpenAI / etc.) — the card timing then follows the narration.

ffmpeg: uses the system `ffmpeg` if present, else the bundled binary from the
`imageio-ffmpeg` package (pip install imageio-ffmpeg).

Standalone smoke test (no API keys needed):

    python agents/video_builder.py
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---- Brand look (tweak to match EFT's palette) -----------------------------
WIDTH, HEIGHT = 1080, 1920
BG_TOP = (11, 22, 40)        # deep navy
BG_BOTTOM = (4, 8, 16)       # near-black
ACCENT = (214, 168, 78)      # warm gold
TEXT = (245, 246, 248)       # off-white
MUTED = (150, 160, 175)      # muted slate
READING_WPS = 2.6            # words/sec for silent-timing fallback
MIN_CARD_SECONDS = 2.2

_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:\\Windows\\Fonts\\arialbd.ttf",
]


def _ffmpeg_exe() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            "ffmpeg not found. Install it, or `pip install imageio-ffmpeg`."
        ) from e


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


# ---- Script -> caption segments -------------------------------------------

def parse_captions(script_md: str, max_words: int = 12):
    """Turn a script into short on-screen caption chunks.

    Strips markdown, drops obvious stage-direction/label lines, and splits the
    remaining prose into ~max_words chunks suitable for a reel overlay.
    """
    text = script_md

    # Prefer an explicit on-screen hook overlay if the script names one.
    hook = ""
    m = re.search(r"(?:on-?screen|overlay|hook)[^:\n]*:\s*(.+)", text, flags=re.I)
    if m:
        hook = re.sub(r"[*_`>#\"]", "", m.group(1)).strip()

    # Flatten markdown to plain lines.
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(("#", ">", "|", "---", "```")):
            continue
        # Drop "**Label:** ..." style prefixes but keep the content after them.
        line = re.sub(r"^\**[A-Za-z][A-Za-z /()0-9]{0,30}\**\s*[:\-–]\s*", "", line)
        line = re.sub(r"[*_`#]", "", line)                      # md emphasis
        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)     # md links -> text
        line = re.sub(r"\((?:0?\d[:s].*?)\)", "", line)          # (0-3s) timestamps
        line = line.strip(" -–—")
        if len(line) < 4:
            continue
        if re.match(r"^\(?(note|disclaimer|source)\b", line, flags=re.I):
            continue
        lines.append(line)

    # Sentence-split, then group into chunks of ~max_words.
    sentences = []
    for line in lines:
        sentences.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip())

    chunks = []
    for sent in sentences:
        words = sent.split()
        for i in range(0, len(words), max_words):
            chunk = " ".join(words[i:i + max_words]).strip()
            if chunk:
                chunks.append(chunk)

    captions = ([hook] if hook else []) + chunks
    # De-dup consecutive repeats, cap length so a reel stays ~30-60s.
    out = []
    for c in captions:
        if not out or out[-1].lower() != c.lower():
            out.append(c)
    return out[:14] or ["(no caption text found in script)"]


# ---- Card rendering --------------------------------------------------------

def _gradient_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_BOTTOM)
    top, bot = BG_TOP, BG_BOTTOM
    for y in range(HEIGHT):
        t = y / HEIGHT
        img.paste(
            tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)),
            (0, y, WIDTH, y + 1),
        )
    return img


def _wrap(draw, text, font, max_width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render_card(text: str, index: int, total: int, label: str, source: str) -> Image.Image:
    img = _gradient_bg()
    draw = ImageDraw.Draw(img)
    margin = 96
    is_hook = index == 0

    # Top label + accent rule.
    label_font = _font(38)
    draw.text((margin, 120), label.upper(), font=label_font, fill=ACCENT)
    draw.rectangle([margin, 180, margin + 120, 188], fill=ACCENT)

    # Body text, centered vertically.
    body_font = _font(96 if is_hook else 76)
    lines = _wrap(draw, text, body_font, WIDTH - 2 * margin)
    line_h = int(body_font.size * 1.28)
    block_h = line_h * len(lines)
    y = (HEIGHT - block_h) // 2 - 40
    for line in lines:
        w = draw.textlength(line, font=body_font)
        draw.text(((WIDTH - w) / 2, y), line, font=body_font, fill=TEXT)
        y += line_h

    # Footer: source citation + disclaimer.
    foot_font = _font(30)
    if source:
        src = f"Source: {source}"
        draw.text((margin, HEIGHT - 220), src[:70], font=foot_font, fill=MUTED)
    draw.text((margin, HEIGHT - 170), "Education, not financial advice.",
              font=foot_font, fill=MUTED)

    # Progress dots.
    dot_y = HEIGHT - 90
    gap = 34
    start_x = (WIDTH - (total - 1) * gap) // 2 if total > 1 else WIDTH // 2
    for i in range(total):
        cx = start_x + i * gap
        r = 7
        fill = ACCENT if i == index else (70, 80, 96)
        draw.ellipse([cx - r, dot_y - r, cx + r, dot_y + r], fill=fill)

    return img


# ---- Voiceover (pluggable; silent by default) ------------------------------

def synthesize_voice(captions):
    """Return (audio_path, duration_seconds) or None for a silent reel.

    Wire this to a TTS provider to add narration. Example providers:
      - ElevenLabs  (ELEVENLABS_API_KEY)   — best quality, ~$5/mo entry tier
      - OpenAI TTS  (OPENAI_API_KEY)
    When it returns None, the reel is built silent (still a valid MP4) and card
    timing falls back to a reading pace. Left unimplemented on purpose so the
    pipeline runs with zero extra keys until you choose a voice.
    """
    return None


# ---- Assembly --------------------------------------------------------------

def _card_durations(captions, total_audio=None):
    if total_audio:  # allocate by word share of the narration
        weights = [max(1, len(c.split())) for c in captions]
        total_w = sum(weights)
        return [max(MIN_CARD_SECONDS, total_audio * w / total_w) for w in weights]
    return [max(MIN_CARD_SECONDS, len(c.split()) / READING_WPS) for c in captions]


def build_reel(script_text: str, out_path: Path, label: str = "EFT Signal",
               source: str = "") -> Path:
    """Render a faceless reel MP4 from a script. Returns out_path."""
    captions = parse_captions(script_text)
    voice = synthesize_voice(captions)
    audio_path, audio_dur = (voice if voice else (None, None))
    durations = _card_durations(captions, audio_dur)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        concat_lines = []
        for i, (cap, dur) in enumerate(zip(captions, durations)):
            card = render_card(cap, i, len(captions), label, source)
            card_path = tmp / f"card{i:02d}.png"
            card.save(card_path)
            concat_lines.append(f"file '{card_path}'")
            concat_lines.append(f"duration {dur:.3f}")
        # concat demuxer needs the last file repeated (no trailing duration).
        concat_lines.append(f"file '{tmp / f'card{len(captions) - 1:02d}.png'}'")
        list_file = tmp / "cards.txt"
        list_file.write_text("\n".join(concat_lines))

        ff = _ffmpeg_exe()
        cmd = [ff, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file)]
        if audio_path:
            cmd += ["-i", str(audio_path)]
        else:
            cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        cmd += [
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
            "-vf", f"scale={WIDTH}:{HEIGHT},format=yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            "-movflags", "+faststart", str(out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed:\n{proc.stderr[-1500:]}")

    return out_path


if __name__ == "__main__":
    sample = """
    # Reel script (SAMPLE)

    On-screen hook: Quantum just went from lab toy to Wall Street ticker.

    Hook: A qubit chip is now being traded like a commodity at the NYSE.

    Context: On the Moonshots podcast, Peter Diamandis and Kush Bavaria
    discussed compute itself starting to trade on public exchanges.

    Why it matters: When a technology becomes something you can buy, price,
    and hold, ordinary people finally get a way to participate in it.

    Call to position: Don't chase a hot stock. Learn what "compute as an
    asset" means, and ask your advisor how you'd even get exposure.
    """
    out = Path(__file__).parent.parent / "content" / "output" / "sample-reel.mp4"
    path = build_reel(sample, out, label="EFT Signal",
                      source="Moonshots with Peter Diamandis, EP #278")
    print(f"Wrote {path} ({path.stat().st_size // 1024} KB)")
