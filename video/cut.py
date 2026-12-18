#!/usr/bin/env python3
"""Contact sheets, the Remotion render and the final mix for a music video.

    cut.py sheet  --clips V/clips --out sheet.jpg            one frame per shot, numbered
    cut.py sheet  --video V/cuts/cut-1.mp4 --timeline T --out sheet.jpg
                                                             one frame per shot of a cut, with timecodes
    cut.py render --dir V --timeline V/timeline/cut-1.json --out V/cuts/cut-1.mp4
    cut.py mix    --cut V/cuts/cut-1.mp4 --master V/song.wav --start 62.3 --end 104.1
                  --out V/cuts/final-1.mp4 [--voice V/voice/vo.wav] [--fade 1.0]
    cut.py probe  FILE

render: the Remotion project beside this script (remotion/, composition "MusicVideo")
reads the timeline JSON (see remotion/README.md) with the video folder V as its public
folder, so timeline paths are relative to V. Clip audio is always muted.
mix: the song master, trimmed to the section with short fades, under the cut's picture
(the cut's own audio is dropped), plus the voiceover if given; the master's level is
not changed. Neither command overwrites a file that exists.

Needs ffmpeg, node (render) and Pillow (sheet: run it with ~/.venvs/video/bin/python).
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REMOTION = os.path.join(HERE, "remotion")


def mmss(seconds):
    return f"{int(seconds // 60)}:{seconds % 60:05.2f}"


def ffprobe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def describe(path):
    doc = ffprobe(path)
    lines = [f"{os.path.basename(path)}: {float(doc['format']['duration']):.2f} s"]
    for s in doc.get("streams", []):
        if s["codec_type"] == "video":
            num, den = (int(x) for x in s["r_frame_rate"].split("/"))
            lines.append(f"  video {s['codec_name']} {s['width']}x{s['height']} {num / den:g} fps")
        elif s["codec_type"] == "audio":
            lines.append(f"  audio {s['codec_name']} {s.get('sample_rate')} Hz {s.get('channels')} ch")
    if not any(s["codec_type"] == "audio" for s in doc.get("streams", [])):
        lines.append("  no audio")
    return "\n".join(lines)


def duration(path):
    return float(ffprobe(path)["format"]["duration"])


def grab(video, t, out, width=480):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, t):.3f}", "-i", video, "-frames:v", "1",
                    "-vf", f"scale={width}:-2", out], check=True)


def sheet(frames, labels, out, cols=4):
    from PIL import Image, ImageDraw, ImageFont
    imgs = [Image.open(f).convert("RGB") for f in frames]
    cols = min(cols, len(imgs))
    w, h = imgs[0].size
    rows = (len(imgs) + cols - 1) // cols
    pad = 8
    canvas = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + pad) + pad), (16, 16, 20))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:
        font = ImageFont.load_default()
    for i, (img, label) in enumerate(zip(imgs, labels)):
        x, y = pad + (i % cols) * (w + pad), pad + (i // cols) * (h + pad)
        canvas.paste(img, (x, y))
        box = draw.textbbox((0, 0), label, font=font)
        draw.rectangle((x, y, x + box[2] + 16, y + box[3] + 12), fill=(0, 0, 0))
        draw.text((x + 8, y + 5), label, fill=(255, 255, 255), font=font)
    canvas.save(out, quality=88)
    print(f"contact sheet {out}: {len(imgs)} frames")


def cmd_sheet(args):
    with tempfile.TemporaryDirectory() as tmp:
        frames, labels = [], []
        if args.clips:
            clips = sorted(p for p in glob.glob(os.path.join(args.clips, "shot-*.mp4"))
                           if re.fullmatch(r"shot-\d+(-cloud|-blender)?\.mp4", os.path.basename(p)))
            if not clips:
                raise SystemExit(f"no shot-NN.mp4 clips in {args.clips}")
            for c in clips:
                f = os.path.join(tmp, os.path.basename(c) + ".png")
                grab(c, duration(c) / 2, f)
                frames.append(f)
                labels.append(os.path.basename(c)[5:-4].replace("-cloud", " cloud").replace("-blender", " blender"))
        else:
            with open(args.timeline) as fh:
                tl = json.load(fh)
            for i, s in enumerate(tl["shots"], 1):
                t = s["start"] + s["duration"] / 2
                f = os.path.join(tmp, f"{i}.png")
                grab(args.video, t, f)
                frames.append(f)
                labels.append(f"{s.get('shot', i)}  {mmss(s['start'])}")
        sheet(frames, labels, args.out)
    return 0


def cmd_render(args):
    if os.path.exists(args.out):
        raise SystemExit(f"{args.out} exists; every round gets a new file")
    if not os.path.isdir(os.path.join(REMOTION, "node_modules")):
        raise SystemExit(f"run npm install in {REMOTION} first")
    with open(args.timeline) as fh:
        tl = json.load(fh)
    missing = [s["file"] for s in tl["shots"] if not os.path.exists(os.path.join(args.dir, s["file"]))]
    if missing:
        raise SystemExit("missing in the video folder: " + ", ".join(missing))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    cmd = ["npx", "remotion", "render", "src/index.ts", "MusicVideo", os.path.abspath(args.out),
           f"--props={os.path.abspath(args.timeline)}", f"--public-dir={os.path.abspath(args.dir)}",
           "--codec=h264", "--crf=18", "--log=warn"]
    run = subprocess.run(cmd, cwd=REMOTION)
    if run.returncode != 0:
        return run.returncode
    print(describe(args.out))
    return 0


def cmd_mix(args):
    if os.path.exists(args.out):
        raise SystemExit(f"{args.out} exists; every round gets a new file")
    length = args.end - args.start
    pic = duration(args.cut)
    if abs(pic - length) > 0.1:
        print(f"warning: the cut is {pic:.2f} s, the section {length:.2f} s; the output follows the section",
              file=sys.stderr)
    fade = min(args.fade, length / 4)
    song = (f"[1:a]atrim=start={args.start:.3f}:end={args.end:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:d={fade:.3f},afade=t=out:st={length - fade:.3f}:d={fade:.3f}")
    inputs = ["-i", args.cut, "-i", args.master]
    if args.voice:
        inputs += ["-i", args.voice]
        graph = song + "[s];[2:a]apad[v];[s][v]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        graph = song + "[a]"
    cmd = ["ffmpeg", "-v", "error", "-n", *inputs, "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
           "-t", f"{length:.3f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", args.out]
    subprocess.run(cmd, check=True)
    print(describe(args.out))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--clips")
    g.add_argument("--video")
    s.add_argument("--timeline")
    s.add_argument("--out", required=True)
    r = sub.add_parser("render")
    r.add_argument("--dir", required=True)
    r.add_argument("--timeline", required=True)
    r.add_argument("--out", required=True)
    m = sub.add_parser("mix")
    m.add_argument("--cut", required=True)
    m.add_argument("--master", required=True)
    m.add_argument("--start", type=float, required=True)
    m.add_argument("--end", type=float, required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--voice")
    m.add_argument("--fade", type=float, default=1.0)
    pr = sub.add_parser("probe")
    pr.add_argument("file")
    args = p.parse_args(argv)
    if args.cmd == "sheet" and args.video and not args.timeline:
        p.error("--video needs --timeline")
    if args.cmd == "probe":
        print(describe(args.file))
        return 0
    return {"sheet": cmd_sheet, "render": cmd_render, "mix": cmd_mix}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
