"""Generate placeholder sample assets (illustrated frames + a short sample video).

Replace frontend/public/sample/gajar-halwa.mp4 and frame-*.jpg with real footage
whenever you have it; the app only cares about the file names + timestamps in
backend/app/sample_data.py.
"""
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "frontend" / "public" / "sample"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 960, 540
random.seed(7)

# (timestamp_sec, label, scene) -- keep in sync with sample_data.py
SCENES = [
    (12, "Grate the carrots", "raw"),
    (38, "Ghee + carrots, halka bhoono", "ghee"),
    (62, "Roast till rang badal jaaye", "roast"),
    (95, "Doodh: itna ki gaajar doob jaaye", "milk"),
    (122, "Pakao till doodh sookh jaaye", "reduce"),
    (148, "Chini + mawa, mix well", "sugar"),
    (168, "Garnish: kaju, badaam, elaichi", "garnish"),
]
TOTAL = 180


def font(size):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def carrot_bits(d, cx, cy, rx, ry, color, n=900, size=7):
    for _ in range(n):
        import math

        a = random.random() * 6.283
        r = random.random() ** 0.5
        x, y = cx + math.cos(a) * rx * r, cy + math.sin(a) * ry * r
        c = tuple(max(0, min(255, v + random.randint(-18, 18))) for v in color)
        d.ellipse((x, y, x + size, y + size * 0.6), fill=c)


def scene(kind, label):
    im = Image.new("RGB", (W, H), (58, 44, 36))
    d = ImageDraw.Draw(im)
    # countertop
    d.rectangle((0, 380, W, H), fill=(92, 66, 48))
    # kadhai
    cx, cy = W // 2, 290
    d.ellipse((cx - 330, cy - 110, cx + 330, cy + 150), fill=(30, 30, 32))
    d.ellipse((cx - 300, cy - 90, cx + 300, cy + 120), fill=(48, 48, 52))
    # handle
    d.rectangle((cx + 300, cy + 10, cx + 420, cy + 30), fill=(30, 30, 32))
    rx, ry = 280, 100
    if kind == "raw":
        carrot_bits(d, cx, cy + 10, rx, ry, (237, 120, 30), 1400)
    elif kind == "ghee":
        carrot_bits(d, cx, cy + 10, rx, ry, (240, 135, 40), 1400)
        for _ in range(60):  # glossy sheen
            x, y = cx + random.randint(-230, 230), cy + random.randint(-70, 80)
            d.ellipse((x, y, x + 18, y + 6), fill=(255, 226, 150))
    elif kind == "roast":
        carrot_bits(d, cx, cy + 10, rx, ry, (200, 85, 25), 1500)
        for _ in range(40):
            x, y = cx + random.randint(-230, 230), cy + random.randint(-70, 80)
            d.ellipse((x, y, x + 14, y + 5), fill=(250, 205, 120))
    elif kind == "milk":
        d.ellipse((cx - rx, cy - ry + 10, cx + rx, cy + ry + 10), fill=(244, 238, 224))
        carrot_bits(d, cx, cy + 5, rx - 20, ry - 20, (230, 120, 40), 500, 8)
        d.ellipse((cx - rx + 6, cy - ry + 14, cx + rx - 6, cy + ry + 4), outline=(255, 255, 255), width=3)
    elif kind == "reduce":
        d.ellipse((cx - rx, cy - ry + 10, cx + rx, cy + ry + 10), fill=(214, 150, 80))
        carrot_bits(d, cx, cy + 10, rx - 10, ry - 10, (205, 100, 35), 1500, 8)
    elif kind == "sugar":
        carrot_bits(d, cx, cy + 10, rx, ry, (190, 80, 30), 1500, 8)
        for _ in range(180):
            x, y = cx + random.randint(-230, 230), cy + random.randint(-70, 80)
            d.ellipse((x, y, x + 5, y + 5), fill=(255, 250, 240))
        d.ellipse((cx - 70, cy - 20, cx + 70, cy + 45), fill=(235, 215, 170))
    else:  # garnish
        carrot_bits(d, cx, cy + 10, rx, ry, (170, 70, 28), 1500, 8)
        for _ in range(55):
            x, y = cx + random.randint(-200, 200), cy + random.randint(-60, 70)
            d.polygon([(x, y), (x + 14, y + 4), (x + 6, y + 14)], fill=(238, 214, 150))
        for _ in range(8):
            x, y = cx + random.randint(-150, 150), cy + random.randint(-40, 50)
            d.ellipse((x, y, x + 12, y + 12), fill=(60, 120, 60))
    # caption bar
    d.rectangle((0, 0, W, 64), fill=(44, 36, 32))
    d.text((24, 14), "SAMPLE FOOTAGE (placeholder)  |  " + label, font=font(22), fill=(250, 247, 242))
    return im


frames = []
for i, (t, label, kind) in enumerate(SCENES, 1):
    im = scene(kind, label)
    im.save(OUT / f"frame-{i}.jpg", quality=82)
    frames.append((t, i))

# Video: each scene shown from its start until the next scene's start.
# Scene 1 also covers 0..first timestamp.
list_file = OUT / "_concat.txt"
lines = []
for idx, (t, label, kind) in enumerate(SCENES):
    start = 0 if idx == 0 else t
    end = SCENES[idx + 1][0] if idx + 1 < len(SCENES) else TOTAL
    lines.append(f"file 'frame-{idx + 1}.jpg'\nduration {end - start}")
lines.append(f"file 'frame-{len(SCENES)}.jpg'")
list_file.write_text("\n".join(lines))
subprocess.run(
    [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-vf", "fps=4,scale=960:540,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "32", "-movflags", "+faststart", str(OUT / "gajar-halwa.mp4"),
    ],
    check=True,
)
list_file.unlink()
print("wrote", OUT)
