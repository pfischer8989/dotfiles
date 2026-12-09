#!/usr/bin/env python3
"""The song map for a music video: tempo, beats, downbeats, sections and energy.

    song_map.py <master.wav> --out song-map.json [--bpm 104] [--beats-per-bar 4]
        [--sketch sketch.json] [--sections "Intro:0,Drift:18.5,..."]

Beats come from librosa's beat tracker (seeded with --bpm, or the sketch's bpm, when
given). Downbeats are every Nth beat, starting on the beat whose bars are loudest at
their first beat. Sections come from, in order: --sections, the sketch's sections
(bars at its tempo), or a structural split of the audio snapped to bar lines. Energy is
the RMS loudness per bar, scaled 0-1 over the song. Prints the section table.

Needs librosa (run it with ~/.venvs/video/bin/python).
"""

import argparse
import json
import os
import sys

import numpy as np


def mmss(seconds):
    seconds = max(0.0, float(seconds))
    return f"{int(seconds // 60)}:{seconds % 60:05.2f}"


def downbeat_phase(beat_times, onset_env, sr, hop, per_bar):
    """The beat index (0..per_bar-1) where bars start: the phase with the strongest onsets."""
    import librosa
    frames = librosa.time_to_frames(beat_times, sr=sr, hop_length=hop)
    frames = np.clip(frames, 0, len(onset_env) - 1)
    strength = onset_env[frames]
    scores = [strength[p::per_bar].mean() if len(strength[p::per_bar]) else 0 for p in range(per_bar)]
    return int(np.argmax(scores))


def sections_from_spec(spec, duration):
    """'Intro:0,Drift:18.5' -> [(name, start, end)]"""
    rows = []
    for part in spec.split(","):
        name, _, start = part.rpartition(":")
        rows.append((name.strip() or f"S{len(rows) + 1}", float(start)))
    rows.sort(key=lambda r: r[1])
    return [(n, s, rows[i + 1][1] if i + 1 < len(rows) else duration) for i, (n, s) in enumerate(rows)]


def sections_from_sketch(sketch, duration):
    bpm = float(sketch["bpm"])
    num = int(str(sketch.get("time_signature", "4/4")).split("/")[0])
    bar = 60.0 / bpm * num
    rows, start = [], 0.0
    for sec in sketch.get("sections", []):
        bars = float(sec.get("bars", 0))
        rows.append((sec.get("name") or sec.get("id") or f"S{len(rows) + 1}", start, min(duration, start + bars * bar)))
        start += bars * bar
    if rows and rows[-1][2] < duration - 0.5:
        rows.append(("Tail", rows[-1][2], duration))
    return rows


def sections_from_audio(y, sr, hop, downbeats, duration):
    """Split at structural changes (chroma + MFCC), snapped to downbeats."""
    import librosa
    if len(downbeats) < 8:
        return [("Song", 0.0, duration)]
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, hop_length=hop, n_mfcc=13)
    feats = np.vstack([librosa.util.normalize(chroma, axis=1), librosa.util.normalize(mfcc, axis=1)])
    frames = librosa.time_to_frames(downbeats, sr=sr, hop_length=hop)
    frames = np.clip(frames, 0, feats.shape[1] - 1)
    synced = librosa.util.sync(feats, frames)  # one column per bar
    k = int(np.clip(round(duration / 35.0), 3, 10))  # about one section per 35 s
    k = min(k, synced.shape[1] - 1)
    bounds = librosa.segment.agglomerative(synced, k)
    starts = sorted({0.0} | {float(downbeats[min(b, len(downbeats) - 1)]) for b in bounds if b > 0})
    return [(f"S{i + 1}", s, starts[i + 1] if i + 1 < len(starts) else duration) for i, s in enumerate(starts)]


def build(wav, bpm=None, per_bar=4, sketch=None, spec=None):
    import librosa
    y, sr = librosa.load(wav, sr=22050, mono=True)
    hop = 512
    duration = len(y) / sr
    if sketch and not bpm:
        bpm = float(sketch.get("bpm") or 0) or None
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    kw = {"start_bpm": bpm} if bpm else {}
    tempo, beat_frames = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=hop, units="frames", **kw)
    tempo = float(np.atleast_1d(tempo)[0])
    beats = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop)
    if bpm and abs(tempo - bpm) / bpm > 0.04 and abs(tempo * 2 - bpm) / bpm > 0.04 and abs(tempo / 2 - bpm) / bpm > 0.04:
        print(f"note: the tracker found {tempo:.1f} bpm, not the {bpm:g} given; using the beats it found", file=sys.stderr)
    phase = downbeat_phase(beats, onset_env, sr, hop, per_bar) if len(beats) else 0
    downbeats = beats[phase::per_bar]

    if spec:
        sections = sections_from_spec(spec, duration)
        source = "given"
    elif sketch and sketch.get("sections"):
        sections = sections_from_sketch(sketch, duration)
        source = "sketch"
    else:
        sections = sections_from_audio(y, sr, hop, downbeats, duration)
        source = "audio"

    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    rms_t = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
    bar_edges = list(downbeats) + [duration]
    bar_energy = []
    for a, b in zip(bar_edges[:-1], bar_edges[1:]):
        m = (rms_t >= a) & (rms_t < b)
        bar_energy.append(float(rms[m].mean()) if m.any() else 0.0)
    lo, hi = (min(bar_energy), max(bar_energy)) if bar_energy else (0, 1)
    scale = (hi - lo) or 1.0
    bars = [{"start": round(float(a), 3), "energy": round((e - lo) / scale, 3)}
            for a, e in zip(bar_edges[:-1], bar_energy)]

    sec_rows = []
    for name, start, end in sections:
        inside = [b["energy"] for b in bars if start - 0.05 <= b["start"] < end - 0.05]
        sec_rows.append({"name": name, "start": round(start, 3), "end": round(end, 3),
                         "bars": len(inside), "energy": round(float(np.mean(inside)), 3) if inside else 0.0})

    return {
        "file": os.path.abspath(wav),
        "duration": round(duration, 3),
        "tempo": round(tempo, 2),
        "beats_per_bar": per_bar,
        "sections_from": source,
        "beats": [round(float(t), 3) for t in beats],
        "downbeats": [round(float(t), 3) for t in downbeats],
        "sections": sec_rows,
        "bars": bars,
    }


def table(doc):
    lines = ["| Section | Start | End | Bars | Energy |", "|---|---|---|---|---|"]
    for s in doc["sections"]:
        lines.append(f"| {s['name']} | {mmss(s['start'])} | {mmss(s['end'])} | {s['bars']} | {s['energy']:.2f} |")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("wav")
    p.add_argument("--out", required=True)
    p.add_argument("--bpm", type=float)
    p.add_argument("--beats-per-bar", type=int, default=4)
    p.add_argument("--sketch", help="the song's sketch.json (tempo and sections)")
    p.add_argument("--sections", help='"Name:start_seconds,..." to use instead')
    args = p.parse_args(argv)
    if not os.path.exists(args.wav):
        raise SystemExit(f"no such file: {args.wav}")
    sketch = None
    if args.sketch:
        with open(args.sketch) as f:
            sketch = json.load(f)
    doc = build(args.wav, args.bpm, args.beats_per_bar, sketch, args.sections)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(doc, f, indent=1)
    print(f"{os.path.basename(args.wav)}: {mmss(doc['duration'])}, {doc['tempo']} bpm, "
          f"{len(doc['beats'])} beats, {len(doc['downbeats'])} bars, sections from {doc['sections_from']}")
    print(table(doc))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
