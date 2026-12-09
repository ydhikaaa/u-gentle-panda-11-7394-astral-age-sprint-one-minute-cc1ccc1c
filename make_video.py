#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic — video builder.

Builds video.mp4 (1080x1920, 57 s, H.264 + AAC) from the eight original
stills in stills/scene-01.png .. scene-08.png, then makes keyframes.jpg
with the exact ffmpeg/ffprobe commands from the competition RULES.txt.

Each still becomes an 8-second shot with a slow Ken Burns move (alternating
zoom-in / zoom-out with a gentle sideways drift), joined by 1-second
crossfades, over an original synthesized ambient New Age pad (layered sine
drones + filtered pink-noise wind, composed here with ffmpeg only — no
borrowed music, no borrowed footage, no borrowed art).

Run from the repository root:  python3 make_video.py
Requires: ffmpeg + ffprobe on PATH.
"""

import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
STILLS = [os.path.join(ROOT, "stills", "scene-%02d.png" % (i + 1)) for i in range(8)]
VIDEO = os.path.join(ROOT, "video.mp4")
SHEET = os.path.join(ROOT, "keyframes.jpg")

SHOT = 8.0          # seconds per still
FADE = 1.0          # crossfade seconds
FPS = 30
W, H = 1080, 1920
FRAMES = int(SHOT * FPS)


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def build_video():
    for p in STILLS:
        if not os.path.exists(p):
            sys.exit("missing still: %s" % p)

    # Per-shot Ken Burns: even shots zoom in and drift left->right,
    # odd shots zoom out and drift right->left.
    filter_parts = []
    for i in range(8):
        if i % 2 == 0:
            zoom = "1+0.10*on/%d" % (FRAMES - 1)
            xexpr = "(iw-iw/zoom)*on/%d" % (FRAMES - 1)
        else:
            zoom = "1.10-0.10*on/%d" % (FRAMES - 1)
            xexpr = "(iw-iw/zoom)*(1-on/%d)" % (FRAMES - 1)
        filter_parts.append(
            "[%d:v]zoompan=z='%s':x='%s':y='(ih-ih/zoom)/2':d=1:s=%dx%d:fps=%d,"
            "settb=AVTB[v%d];" % (i, zoom, xexpr, W, H, FPS, i)
        )
    # Chain 1 s crossfades: offsets 7, 14, 21, 28, 35, 42, 49.
    chain = "[v0][v1]xfade=transition=fade:duration=1:offset=7[x1];"
    prev = "x1"
    for i in range(2, 8):
        offset = SHOT * i - FADE * i
        chain += "[%s][v%d]xfade=transition=fade:duration=1:offset=%g[x%d];" % (
            prev, i, offset, i)
        prev = "x%d" % i
    chain = chain.rstrip(";")
    filters = "".join(filter_parts) + chain
    # The final xfade output label is [x7]; map it.
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for p in STILLS:
        # -framerate 30 is essential: bare PNG inputs default to 25 fps,
        # which shortens each 8 s shot to 200 frames / 6.67 s and breaks
        # the xfade offsets (first attempt produced a 6.73 s video).
        cmd += ["-framerate", str(FPS), "-loop", "1", "-t", str(SHOT), "-i", p]
    # Original ambient pad: layered sine drones + pink-noise wind.
    cmd += [
        "-f", "lavfi", "-t", "57",
        "-i", "sine=frequency=110:duration=57",
        "-f", "lavfi", "-t", "57",
        "-i", "sine=frequency=164.81:duration=57",
        "-f", "lavfi", "-t", "57",
        "-i", "sine=frequency=220:duration=57",
        "-f", "lavfi", "-t", "57",
        "-i", "sine=frequency=277.18:duration=57",
        "-f", "lavfi", "-t", "57",
        "-i", "anoisesrc=color=pink:duration=57",
    ]
    audio = (
        "[8:a]volume=0.22[dr1];[9:a]volume=0.16[dr2];[10:a]volume=0.16[dr3];"
        "[11:a]volume=0.12[dr4];[12:a]lowpass=f=400,volume=0.07[wind];"
        "[dr1][dr2][dr3][dr4][wind]amix=inputs=5:normalize=0,"
        "tremolo=f=0.1:d=0.25,lowpass=f=1400,volume=1.4,"
        "afade=t=in:st=0:d=3,afade=t=out:st=54:d=3[aout]"
    )
    full_filter = filters + ";" + audio
    cmd += [
        "-filter_complex", full_filter,
        "-map", "[x7]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", "-shortest", VIDEO,
    ]
    run(cmd)

    info = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,codec_name,width,height",
         "-of", "json", VIDEO],
        check=True, capture_output=True, text=True).stdout)
    print("VIDEO:", json.dumps(info))
    size = os.path.getsize(VIDEO)
    assert size <= 100 * 1024 * 1024, "video over 100 MiB"
    dur = float(info["format"]["duration"])
    assert 30.0 <= dur <= 90.0, "duration out of range: %s" % dur
    return dur, size


def build_sheet():
    # EXACT commands from RULES.txt (run in the repository root).
    script = (
        'D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)\n'
        'for i in 0 1 2 3 4 5 6 7; do\n'
        '  T=$(awk -v i=$i -v d="$D" \'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }\')\n'
        '  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \\\n'
        '    -vf "scale=248:441:force_original_aspect_ratio=decrease,'
        'pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png\n'
        'done\n'
        'ffmpeg -v error -y -i still-%d.png '
        '-vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg\n'
    )
    run(["bash", "-c", script], cwd=ROOT)
    from PIL import Image
    im = Image.open(SHEET)
    print("SHEET:", im.size, os.path.getsize(SHEET), "bytes")
    assert im.size == (1004, 886), "sheet size wrong: %s" % (im.size,)
    assert os.path.getsize(SHEET) <= 1048576, "sheet over 1 MiB"
    for i in range(8):
        os.remove(os.path.join(ROOT, "still-%d.png" % i))
    return im.size, os.path.getsize(SHEET)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


if __name__ == "__main__":
    dur, vsize = build_video()
    ssize, sbytes = build_sheet()
    print("DONE duration=%.2fs video=%d bytes sha256=%s" % (dur, vsize, sha256(VIDEO)))
    print("DONE sheet=%s %d bytes sha256=%s" % (ssize, sbytes, sha256(SHEET)))
