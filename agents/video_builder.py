"""
video_builder.py

Turns a reel script into a faceless vertical (1080x1920) reel: styled caption
cards over a branded background, with a slow Ken-Burns push so nothing sits
frozen. Text is rendered with Pillow; motion + assembly is ffmpeg. Card kinds
(hook / body / CTA) are styled differently, matching the reel formula in
content/style_guide.md.

Cards come from the script's "ON-SCREEN BEATS:" section when present (that's
what content_generator emits); otherwise the text is parsed heuristically.

By default the reel gets a silent audio track (valid MP4 for Instagram). Wire
synthesize_voice() to a TTS provider for narration.

ffmpeg: system `ffmpeg` if present, else the bundled binary from imageio-ffmpeg.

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

# ---- Brand look ------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
BG_TOP = (13, 27, 48)        # deep navy
BG_BOTTOM = (3, 6, 13)       # near-black
ACCENT = (222, 176, 84)      # warm gold
ACCENT_DIM = (150, 120, 58)
TEXT = (247, 248, 250)       # off-white
MUTED = (150, 160, 175)      # muted slate
FPS = 30
READING_WPS = 2.6
MIN_CARD_SECONDS = 2.4

_FONT_CANDIDATES_BOLD = [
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
        raise RuntimeError("ffmpeg not found. `pip install imageio-ffmpeg`.") from e


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES_BOLD:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


# ---- Script -> caption segments -------------------------------------------

def parse_captions(script_md: str, max_words: int = 11):
    """On-screen caption chunks. Prefer the script's ON-SCREEN BEATS section."""
    m = re.search(r"on-?screen beats?\s*:\s*\n(.*?)(?:\n\s*\n|\Z)",
                  script_md, flags=re.I | re.S)
    if m:
        beats = []
        for line in m.group(1).splitlines():
            line = line.strip()
            line = re.sub(r"^[-*•\d.]+\s*", "", line)          # bullet/number
            line = re.sub(r"[*_`#]", "", line).strip()
            if len(line) >= 3:
                beats.append(line)
        if beats:
            return beats[:12]

    # Fallback: flatten markdown and chunk into short lines.
    lines = []
    for raw in script_md.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ">", "|", "---", "```")):
            continue
        line = re.sub(r"^\**[A-Za-z][A-Za-z /()0-9]{0,30}\**\s*[:\-–]\s*", "", line)
        line = re.sub(r"[*_`#]", "", line)
        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
        line = line.strip(" -–—")
        if len(line) >= 4 and not re.match(r"^\(?(note|disclaimer|source|caption|voiceover|hook options)\b", line, flags=re.I):
            lines.append(line)
    sentences = []
    for line in lines:
        sentences.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip())
    chunks = []
    for sent in sentences:
        words = sent.split()
        for i in range(0, len(words), max_words):
            c = " ".join(words[i:i + max_words]).strip()
            if c:
                chunks.append(c)
    out = []
    for c in chunks:
        if not out or out[-1].lower() != c.lower():
            out.append(c)
    return out[:12] or ["(no caption text found in script)"]


def _card_kind(text: str, index: int) -> str:
    low = text.lower()
    if re.search(r"follow @|save this|send (it|this)", low):
        return "cta"
    return "hook" if index == 0 else "body"


# ---- Card rendering --------------------------------------------------------

def _gradient_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_BOTTOM)
    top, bot = BG_TOP, BG_BOTTOM
    for y in range(HEIGHT):
        t = y / HEIGHT
        img.paste(tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)),
                  (0, y, WIDTH, y + 1))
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


def _draw_centered_block(draw, lines, font, top_y, line_gap=1.24, fill=TEXT):
    line_h = int(font.size * line_gap)
    y = top_y
    for line in lines:
        w = draw.textlength(line, font=font)
        draw.text(((WIDTH - w) / 2, y), line, font=font, fill=fill)
        y += line_h
    return y


def render_card(text: str, index: int, total: int, kind: str, label: str,
                source: str) -> Image.Image:
    img = _gradient_bg()
    draw = ImageDraw.Draw(img)
    margin = 92

    # Kicker + accent rule (top).
    kicker = {"hook": label.upper(), "cta": "YOUR MOVE", "body": label.upper()}[kind]
    draw.text((margin, 118), kicker, font=_font(38), fill=ACCENT)
    draw.rectangle([margin, 178, margin + 128, 187], fill=ACCENT)

    if kind == "cta":
        # Distinct call-to-action card: stacked actions in accent.
        header = _font(72)
        hlines = _wrap(draw, "Get in early. Get involved.", header, WIDTH - 2 * margin)
        y = _draw_centered_block(draw, hlines, header, 560, fill=TEXT)
        actions = [a.strip() for a in re.split(r"[•|]", text) if a.strip()] or [text]
        act_font = _font(58)
        y += 70
        for a in actions:
            for line in _wrap(draw, a, act_font, WIDTH - 2 * margin):
                w = draw.textlength(line, font=act_font)
                draw.text(((WIDTH - w) / 2, y), line, font=act_font, fill=ACCENT)
                y += int(act_font.size * 1.35)
            y += 18
    else:
        # Hook (big) / body caption, centered.
        size = 104 if kind == "hook" else 78
        body = _font(size)
        lines = _wrap(draw, text, body, WIDTH - 2 * margin)
        line_h = int(body.size * 1.26)
        block_h = line_h * len(lines)
        top_y = (HEIGHT - block_h) // 2 - 40
        _draw_centered_block(draw, lines, body, top_y)
        if kind == "hook":
            # Accent underline under the hook block for punch.
            uy = top_y + block_h + 26
            draw.rectangle([margin, uy, margin + 220, uy + 12], fill=ACCENT)

    # Footer: source + disclaimer.
    foot = _font(30)
    if source and kind != "cta":
        draw.text((margin, HEIGHT - 224), (f"Source: {source}")[:74], font=foot, fill=MUTED)
    draw.text((margin, HEIGHT - 176), "Education, not financial advice.",
              font=foot, fill=MUTED)

    # Progress dots.
    dot_y, gap = HEIGHT - 96, 34
    start_x = (WIDTH - (total - 1) * gap) // 2 if total > 1 else WIDTH // 2
    for i in range(total):
        cx, r = start_x + i * gap, 7
        draw.ellipse([cx - r, dot_y - r, cx + r, dot_y + r],
                     fill=ACCENT if i == index else (70, 80, 96))
    return img


# ---- Voiceover (pluggable; silent by default) ------------------------------

def synthesize_voice(captions):
    """Return (audio_path, duration_seconds) or None for a silent reel.

    Wire to a TTS provider (ElevenLabs / OpenAI) to add narration; card timing
    then follows the audio. Left unimplemented so the pipeline runs key-free.
    """
    return None


# ---- Assembly --------------------------------------------------------------

def _card_durations(captions, total_audio=None):
    if total_audio:
        weights = [max(1, len(c.split())) for c in captions]
        tw = sum(weights)
        return [max(MIN_CARD_SECONDS, total_audio * w / tw) for w in weights]
    return [max(MIN_CARD_SECONDS, len(c.split()) / READING_WPS) for c in captions]


def _kenburns_clip(ff, card_png, dur, out_mp4):
    """One card -> a short clip with a slow push-in (Ken-Burns)."""
    frames = max(2, int(dur * FPS))
    # Upscale first so the zoom stays sharp, then zoompan the push-in.
    vf = (
        f"scale={int(WIDTH*1.25)}:{int(HEIGHT*1.25)},"
        f"zoompan=z='min(1.0+0.00042*on,1.10)':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d=1:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
    )
    cmd = [ff, "-y", "-loop", "1", "-i", str(card_png), "-t", f"{dur:.3f}",
           "-r", str(FPS), "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p",
           str(out_mp4)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg clip failed:\n{proc.stderr[-1200:]}")


def build_reel(script_text: str, out_path: Path, label: str = "EFT Signal",
               source: str = "") -> Path:
    """Render a faceless reel MP4 from a script. Returns out_path."""
    captions = parse_captions(script_text)
    voice = synthesize_voice(captions)
    audio_path, audio_dur = (voice if voice else (None, None))
    durations = _card_durations(captions, audio_dur)
    total = sum(durations)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ff = _ffmpeg_exe()

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        clips = []
        for i, (cap, dur) in enumerate(zip(captions, durations)):
            kind = _card_kind(cap, i)
            card = render_card(cap, i, len(captions), kind, label, source)
            png = tmp / f"card{i:02d}.png"
            card.save(png)
            try:
                clip = tmp / f"clip{i:02d}.mp4"
                _kenburns_clip(ff, png, dur, clip)
                clips.append(clip)
            except Exception:  # noqa: BLE001 — motion failed; fall back later
                clips = None
                break

        if clips:  # motion path: concat per-card clips, add silent audio + fades
            listing = tmp / "clips.txt"
            listing.write_text("\n".join(f"file '{c}'" for c in clips))
            cmd = [ff, "-y", "-f", "concat", "-safe", "0", "-i", str(listing)]
            if audio_path:
                cmd += ["-i", str(audio_path)]
            else:
                cmd += ["-f", "lavfi", "-i",
                        "anullsrc=channel_layout=stereo:sample_rate=44100"]
            cmd += ["-vf", f"fade=t=in:st=0:d=0.4,fade=t=out:st={max(0, total-0.4):.2f}:d=0.4",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-c:a", "aac", "-b:a", "128k", "-shortest",
                    "-movflags", "+faststart", str(out_path)]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0:
                return out_path
            # else fall through to the simple path

        # Simple fallback: static PNG slideshow (no motion), always works.
        concat = []
        for i, dur in enumerate(durations):
            concat += [f"file '{tmp / f'card{i:02d}.png'}'", f"duration {dur:.3f}"]
        concat.append(f"file '{tmp / f'card{len(durations)-1:02d}.png'}'")
        (tmp / "cards.txt").write_text("\n".join(concat))
        cmd = [ff, "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "cards.txt"),
               "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
               "-vf", f"scale={WIDTH}:{HEIGHT},format=yuv420p",
               "-c:a", "aac", "-b:a", "128k", "-shortest",
               "-movflags", "+faststart", str(out_path)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg failed:\n{proc.stderr[-1500:]}")
    return out_path


if __name__ == "__main__":
    sample = """# Compute goes public

HOOK OPTIONS:
1. Compute is now traded like oil — on the NYSE.
2. Everyone's watching AI stocks. They're missing the real trade.
3. What if the next oil was something you can't even touch?

ON-SCREEN BEATS:
- Compute is now traded like oil.
- On Moonshots #278, Diamandis broke it down.
- The raw power behind AI is becoming an asset class.
- Early understanding is how regular people position themselves.
- Save this • Send it to someone • Follow @eft

VOICEOVER:
Compute just became something you can buy and trade, like oil. On Moonshots
278, Peter Diamandis explained the power behind AI is turning into an asset
class. You don't need to chase a stock — you need to understand the shift
while it's early. That's how regular people position themselves.

SOURCE: Moonshots with Peter Diamandis, EP #278

CAPTION:
Compute is the new oil. Save this, send it to someone who says it's too early,
and follow @eft for plain-English moves on what's coming.
"""
    out = Path(__file__).parent.parent / "content" / "output" / "sample-reel.mp4"
    path = build_reel(sample, out, label="EFT Signal",
                      source="Moonshots w/ Peter Diamandis #278")
    print(f"Wrote {path} ({path.stat().st_size // 1024} KB)")
