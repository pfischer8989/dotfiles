#!/usr/bin/env python3
"""Makes short promo videos of a finished song: its strongest stretch over the cover
art, slowly zooming, with a thin waveform. For Reels, Shorts, TikTok and Meta ads.

    promo_clips.py <master.wav> <cover.jpg> --out <folder> [--title "Drift"]
        [--seconds 15,30] [--start 62.5] [--count 2]

It picks the loudest windows by short-term loudness (EBU R128), at least a window
apart, unless --start is given. For each window and length it renders 9:16
(1080x1920), 4:5 (1080x1350) and 1:1 (1080x1080) MP4s, fading the audio in and out,
and writes clips.json with every file, its start and its loudness. Needs ffmpeg.
"""

import argparse
import json
import os
import re
import subprocess
import sys

SIZES = {"9x16": (1080, 1920), "4x5": (1080, 1350), "1x1": (1080, 1080)}
FPS = 30


def loudness_curve(wav):
    """Short-term loudness (3 s windows) every 0.1 s, as [(seconds, LUFS)]."""
    run = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True)
    if run.returncode != 0:
        raise SystemExit(f"ffmpeg couldn't read {wav}: {run.stderr.strip()[-300:]}")
    return [(float(t), float(s)) for t, s in re.findall(r"t:\s*([\d.]+).*?S:\s*(-?[\d.]+|-inf)", run.stderr)
            if s != "-inf"]


def best_windows(curve, seconds, count, duration):
    """The `count` loudest `seconds`-long windows (mean short-term loudness), not overlapping."""
    if duration <= seconds:
        return [(0.0, max((s for _, s in curve), default=-70.0))]
    starts = [t for t, _ in curve if t + seconds <= duration]
    scored = []
    for start in starts[::10]:  # every second is plenty
        inside = [s for t, s in curve if start <= t < start + seconds]
        if inside:
            scored.append((sum(inside) / len(inside), start))
    picked = []
    for score, start in sorted(scored, reverse=True):
        if all(abs(start - other) >= seconds for other, _ in picked):
            picked.append((start, score))
        if len(picked) == count:
            break
    return sorted(picked)


def duration_of(wav):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def filter_graph(size, seconds):
    w, h = size
    frames = int(seconds * FPS)
    side = max(w, h)
    fade = min(1.0, seconds / 6)
    wave_h = h // 8
    return (
        f"[0:v]scale={side * 2}:{side * 2}:force_original_aspect_ratio=increase,"
        f"zoompan=z='1+0.12*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={side}x{side}:fps={FPS},"
        f"crop={w}:{h},setsar=1[bg];"
        f"[1:a]asplit[a1][a2];"
        f"[a1]showwaves=s={w}x{wave_h}:mode=cline:colors=white@0.55:rate={FPS},format=rgba[wave];"
        f"[bg][wave]overlay=0:H-h-{h // 10}:shortest=1,format=yuv420p[v];"
        f"[a2]afade=t=in:d={fade},afade=t=out:st={seconds - fade}:d={fade}[a]"
    )


def render(wav, cover, start, seconds, size, path):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-loop", "1", "-framerate", str(FPS), "-i", cover,
           "-ss", f"{start:.2f}", "-t", f"{seconds}", "-i", wav,
           "-filter_complex", filter_graph(size, seconds), "-map", "[v]", "-map", "[a]",
           "-t", f"{seconds}", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", path]
    run = subprocess.run(cmd, capture_output=True, text=True)
    if run.returncode != 0:
        raise SystemExit(f"ffmpeg failed on {os.path.basename(path)}: {run.stderr.strip()[-400:]}")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "song"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("wav")
    p.add_argument("cover")
    p.add_argument("--out", required=True)
    p.add_argument("--title", help="used in file names (default: the wav's name)")
    p.add_argument("--seconds", default="15,30", help="clip lengths, comma separated")
    p.add_argument("--start", type=float, help="start here instead of finding the loudest stretch")
    p.add_argument("--count", type=int, default=2, help="how many different stretches per length")
    args = p.parse_args(argv)
    for path in (args.wav, args.cover):
        if not os.path.exists(path):
            raise SystemExit(f"no such file: {path}")
    os.makedirs(args.out, exist_ok=True)
    name = slug(args.title or os.path.splitext(os.path.basename(args.wav))[0])
    duration = duration_of(args.wav)
    curve = None if args.start is not None else loudness_curve(args.wav)
    clips = []
    for seconds in [int(s) for s in args.seconds.split(",") if s.strip()]:
        if args.start is not None:
            windows = [(min(args.start, max(0.0, duration - seconds)), None)]
        else:
            windows = best_windows(curve, seconds, args.count, duration)
        for n, (start, lufs) in enumerate(windows, 1):
            for shape, size in SIZES.items():
                path = os.path.join(args.out, f"{name}-{seconds}s-{n}-{shape}.mp4")
                render(args.wav, args.cover, start, seconds, size, path)
                clips.append({"file": os.path.basename(path), "seconds": seconds, "start": round(start, 1),
                              "shape": shape, "loudness_lufs": None if lufs is None else round(lufs, 1)})
                print(f"{os.path.basename(path)}  start {start:6.1f}s")
    with open(os.path.join(args.out, "clips.json"), "w") as f:
        json.dump({"song": args.title or name, "master": args.wav, "cover": args.cover,
                   "duration": round(duration, 1), "clips": clips}, f, indent=2)
    print(f"{len(clips)} clips in {args.out}")


if __name__ == "__main__":
    sys.exit(main())
