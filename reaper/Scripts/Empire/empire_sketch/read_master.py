#!/usr/bin/env python3
"""Reads a saved master .RPP and writes down what is actually in it, per section,
for Song Analysis to work from. It reads the project rather than the sketch, so
hand edits count. It only reads notes: it can't tell what a patch sounds like.

    read_master.py <master.RPP> [out folder]   (default: next to the project)

Writes <name>.facts.json and <name>.facts.md.
"""

import json
import math
import os
import re
import shlex
import sys

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
ROOTS = {n: i for i, n in enumerate(NAMES)}
ROOTS.update({"Db": 1, "Eb": 3, "Gb": 6, "Ab": 8, "Bb": 10, "Cb": 11})
SCALES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10],
          "dorian": [0, 2, 3, 5, 7, 9, 10], "phrygian": [0, 1, 3, 5, 7, 8, 10],
          "lydian": [0, 2, 4, 6, 7, 9, 11], "mixolydian": [0, 2, 4, 5, 7, 9, 10],
          "harmonic minor": [0, 2, 3, 5, 7, 8, 11], "melodic minor": [0, 2, 3, 5, 7, 9, 11],
          "harmonic major": [0, 2, 4, 5, 7, 8, 11], "double harmonic major": [0, 1, 4, 5, 7, 8, 11],
          "phrygian dominant": [0, 1, 4, 5, 7, 8, 10], "locrian": [0, 1, 3, 5, 6, 8, 10],
          "minor pentatonic": [0, 3, 5, 7, 10], "major pentatonic": [0, 2, 4, 7, 9]}
# What each note is on a kit the build mapped. Empire core.lua holds the same.
KIT_NAMES = {"Atlas Kit": {36: "kick", 37: "snare", 38: "clap", 39: "hat", 40: "open hat", 41: "shaker", 42: "tom",
                           43: "other", 48: "crash", 49: "ride", 50: "other 2", 51: "other 3"}}
DRUM_NAMES = {35: "kick2", 36: "kick", 37: "rim", 38: "snare", 39: "clap", 40: "snare2", 41: "tom", 42: "hat",
              43: "tom", 44: "pedal hat", 45: "tom low", 46: "open hat", 47: "tom mid", 48: "tom high",
              49: "crash", 50: "tom", 51: "ride", 69: "shaker", 70: "shaker"}


def note_name(p):
    return f"{NAMES[p % 12]}{p // 12 - 1}"


def parse_midi(lines):
    """Notes as [start, pitch, length, velocity] in source ticks, and the source length."""
    now, held, notes = 0, {}, []
    for line in lines:
        t = line.split()
        if not t or t[0][0] not in "EeXx" or not t[0].rstrip("m").lower() in ("e", "x"):
            continue
        now += int(t[1])
        if t[0][0] in "Xx" or len(t) < 5:
            continue
        status, pitch, value = int(t[2], 16), int(t[3], 16), int(t[4], 16)
        kind, channel = status & 0xF0, status & 0x0F
        if kind == 0x90 and value > 0:
            held[(channel, pitch)] = (now, value, "m" in t[0])
        elif kind in (0x80, 0x90) and (channel, pitch) in held:
            start, velocity, muted = held.pop((channel, pitch))
            if not muted:
                notes.append([start, pitch, now - start, velocity])
    return notes, now


class TimeMap:
    """Seconds to project ticks (960 a quarter note) and ticks to bars, from the
    project's tempo and time signature markers. A point is (seconds, bpm, linear,
    time signature or None); a ramp's tempo moves linearly to the next point."""

    def __init__(self, tempo, time_signature, points=()):
        points = sorted(points, key=lambda p: p[0])
        if not points or points[0][0] > 0:
            points.insert(0, (0.0, tempo, False, None))
        self.points, at, ts = [], 0.0, list(time_signature)
        for i, (sec, bpm, linear, sig) in enumerate(points):
            if i:
                prev = self.points[-1]
                at = prev["tick"] + self._span(prev, sec, bpm)
            self.points.append({"sec": sec, "bpm": bpm, "linear": linear, "tick": at, "next_bpm": bpm})
            if i:
                self.points[-2]["next_bpm"] = bpm
        self.ramps = any(p["linear"] and p["next_bpm"] != p["bpm"] for p in self.points[:-1])
        # meters: each starts a bar where it's set
        self.meters, bar = [], 0
        for (sec, bpm, linear, sig), point in zip(points, self.points):
            if sig is None and self.meters:
                continue
            ts = list(sig or ts)
            tick = round(point["tick"])
            if self.meters:
                last = self.meters[-1]
                if ts == last["ts"]:
                    continue
                bar = last["bar"] + -(-(tick - last["tick"]) // last["bar_ticks"])
            self.meters.append({"tick": tick, "ts": ts, "bar": bar, "bar_ticks": round(ts[0] * 4 / ts[1] * 960)})

    @staticmethod
    def _span(point, sec, end_bpm):
        """Ticks from a point to `sec`, which is before the next point."""
        d = sec - point["sec"]
        if point["linear"] and d > 0:
            return d * (point["bpm"] + end_bpm) / 2 / 60 * 960
        return d * point["bpm"] / 60 * 960

    def ticks(self, sec):
        i = max((k for k, p in enumerate(self.points) if p["sec"] <= sec), default=0)
        p = self.points[i]
        end_bpm = p["bpm"]
        if p["linear"] and i + 1 < len(self.points):
            nxt = self.points[i + 1]
            end_bpm = p["bpm"] + (nxt["bpm"] - p["bpm"]) * (sec - p["sec"]) / (nxt["sec"] - p["sec"])
        return round(p["tick"] + self._span(p, sec, end_bpm))

    def meter_at(self, tick):
        return [m for m in self.meters if m["tick"] <= tick][-1] if tick >= 0 else self.meters[0]

    def bar_at(self, tick):
        """The bar (from 0) a tick is in, the tick it starts at, and its length in ticks."""
        m = self.meter_at(tick)
        n = (tick - m["tick"]) // m["bar_ticks"]
        return m["bar"] + n, m["tick"] + n * m["bar_ticks"], m["bar_ticks"]

    def bar_tick(self, bar):
        """The tick a bar (from 0) starts at."""
        m = [m for m in self.meters if m["bar"] <= bar][-1]
        return m["tick"] + (bar - m["bar"]) * m["bar_ticks"]

    def tempo_at(self, tick):
        return [p for p in self.points if round(p["tick"]) <= tick][-1]["bpm"] if tick >= 0 else self.points[0]["bpm"]


def time_map(project):
    return TimeMap(project["tempo"], project["time_signature"], project.get("tempo_map", []))


def parse_project(path):
    project = {"tempo": None, "time_signature": [4, 4], "markers": [], "tracks": [], "state": {},
               "tempo_map": []}
    stack, track, item, midi = [], None, None, None
    with open(path, errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if line.startswith("<"):
                tag = line[1:].split()[0] if line[1:] else ""
                stack.append(tag)
                if tag == "TRACK" and len(stack) == 2:
                    track = {"name": "", "instrument": "", "items": [], "muted": False, "audio": False, "kit": ""}
                    project["tracks"].append(track)
                elif tag == "ITEM" and track is not None:
                    item = {"position": 0.0, "length": 0.0, "muted": False, "loop": False, "offset": 0.0,
                            "name": "", "notes": [], "source_ticks": 0, "ppq": 960}
                    track["items"].append(item)
                elif tag == "SOURCE" and item is not None and "MIDI" in line:
                    midi = []
                elif tag == "SOURCE" and item is not None and "SECTION" not in line and track is not None:
                    track["audio"] = True
                elif tag.startswith("VST") or tag.startswith("AU") or tag == "JS":
                    if track is not None and not track["instrument"] and re.match(r'<(VST3?i|AUi)|<VST "VST3?i:|<AU "AUi:', line):
                        track["instrument"] = re.sub(r" \(.*", "", shlex.split(line[1:], posix=True)[1]).split(": ")[-1]
                continue
            if line == ">":
                tag = stack.pop() if stack else ""
                if tag == "SOURCE" and midi is not None:
                    item["notes"], item["source_ticks"] = parse_midi(midi)
                    midi = None
                elif tag == "ITEM":
                    item = None
                elif tag == "TRACK" and len(stack) == 1:
                    track = None
                continue
            if midi is not None:
                if line.startswith("HASDATA"):
                    item["ppq"] = int(line.split()[2])
                else:
                    midi.append(line)
                continue
            parent = stack[-1] if stack else ""
            if parent == "EXT" and len(stack) == 3 and track is not None and line.startswith("empire_drums "):
                track["kit"] = line.split(" ", 1)[1].strip('"')
                continue
            word = line.split(" ", 1)
            key, rest = word[0], word[1] if len(word) > 1 else ""
            if parent == "EMPIRE":
                project["state"][key] = rest.strip('"')  # REAPER quotes values with spaces
            elif parent == "REAPER_PROJECT":
                if key == "TEMPO":
                    t = rest.split()
                    project["tempo"], project["time_signature"] = float(t[0]), [int(t[1]), int(t[2])]
                elif key == "MARKER":
                    t = shlex.split(rest)
                    if t[3] == "0":  # regions come as pairs and set this flag
                        project["markers"].append({"name": t[2], "time": float(t[1])})
            elif parent == "TEMPOENVEX" and key == "PT":
                # PT seconds bpm shape [time signature as num + 65536 * den]
                t = rest.split()
                sig = int(t[3]) if len(t) > 3 else 0
                project["tempo_map"].append((float(t[0]), float(t[1]), len(t) > 2 and t[2] == "0",
                                             [sig & 0xFFFF, sig >> 16] if sig > 0 else None))
            elif parent == "TRACK" and track is not None:
                if key == "NAME":
                    track["name"] = shlex.split(rest)[0] if rest else ""
                elif key == "MUTESOLO":
                    track["muted"] = rest.split()[0] == "1"
            elif parent == "ITEM" and item is not None:
                if key == "POSITION":
                    item["position"] = float(rest)
                elif key == "LENGTH":
                    item["length"] = float(rest)
                elif key == "MUTE":
                    item["muted"] = rest.split()[0] == "1"
                elif key == "LOOP":
                    item["loop"] = rest.strip() == "1"
                elif key == "SOFFS":
                    item["offset"] = float(rest.split()[0])
                elif key == "NAME":
                    item["name"] = shlex.split(rest)[0] if rest else ""
    return project


def expand(item, tmap):
    """The notes an item really plays, in project ticks, looped and trimmed. tmap is
    a TimeMap, or ticks per second for a song with one tempo."""
    if not isinstance(tmap, TimeMap):
        tmap = TimeMap(tmap / 960 * 60, [4, 4])
    start = tmap.ticks(item["position"])
    length = tmap.ticks(item["position"] + item["length"]) - start
    offset = tmap.ticks(item["position"] + item["offset"]) - start
    source = item["source_ticks"]
    out = []
    repeats = (length + offset) // source + 1 if item["loop"] and source > 0 else 1
    for k in range(repeats):
        for s, p, l, v in item["notes"]:
            at = s + k * source - offset
            if 0 <= at < length:
                out.append([start + at, p, min(l, length - at), v])
    return out


def is_drums(notes, name, instrument, kit=""):
    if kit:
        return True
    named = "drum" in name.lower() or "atlas" in instrument.lower()
    return named and bool(notes) and all(35 <= n[1] <= 51 or n[1] in (69, 70) for n in notes)


def analyse(project, source_name=""):
    if not project["tempo"]:
        raise ValueError("no tempo in the project")
    if not project["markers"]:
        raise ValueError("no section markers in the project")
    ppq = 960
    tmap = time_map(project)
    key, scale = project["state"].get("KEY"), project["state"].get("SCALE")
    in_key = None
    if key in ROOTS and scale in SCALES:
        in_key = {(ROOTS[key] + i) % 12 for i in SCALES[scale]}

    marks = sorted(project["markers"], key=lambda m: m["time"])
    bounds = [tmap.ticks(m["time"]) for m in marks]
    has_end = marks[-1]["name"].lower() == "end"
    sections = []
    for i, m in enumerate(marks[:-1] if has_end else marks):
        sections.append({"name": m["name"], "start": bounds[i], "end": bounds[i + 1] if i + 1 < len(bounds) else None})

    parts = []
    for t in project["tracks"]:
        live = [i for i in t["items"] if not i["muted"] and i["notes"]]
        if not live or t["muted"]:
            continue
        notes = []
        for i in live:
            notes += expand(i, tmap)
        parts.append({"name": t["name"], "instrument": t["instrument"], "items": live, "notes": notes,
                      "drums": is_drums(notes, t["name"], t["instrument"], t.get("kit", "")),
                      "names": KIT_NAMES.get(t.get("kit", ""), DRUM_NAMES)})
    song_end = max((n[0] + n[2] for p in parts for n in p["notes"]), default=0)
    if sections and sections[-1]["end"] is None:
        last = sections[-1]["start"]
        sections[-1]["end"] = max(song_end, last + tmap.bar_at(last)[2])

    first = tmap.meters[0]
    facts = {"schema": "empire.song-facts/v1", "project": source_name, "tempo": tmap.points[0]["bpm"],
             "time_signature": first["ts"], "key": key, "scale": scale,
             "tempo_ramps": tmap.ramps,
             "audio_not_read": [t["name"] for t in project["tracks"] if t.get("audio")],
             "tracks": [{"name": p["name"], "instrument": p["instrument"], "drums": p["drums"]} for p in parts],
             "sections": []}
    for s in sections:
        facts["sections"].append(section_facts(s, parts, tmap, in_key))
    facts["changes"] = len({(s["tempo"], tuple(s["time_signature"])) for s in facts["sections"]}) > 1
    return facts


def section_facts(section, parts, tmap, in_key):
    start, end = section["start"], section["end"]
    first_bar, _, bar = tmap.bar_at(start)
    meter = tmap.meter_at(start)["ts"]
    step = math.gcd(bar, 240)  # a sixteenth, when the bar holds whole ones
    steps_per_bar = bar // step
    bars = max(1, round((end - start) / bar))
    out = {"name": section["name"], "first_bar": first_bar + 1, "bars": bars, "tempo": tmap.tempo_at(start),
           "time_signature": meter, "parts": {}, "pairs": []}
    pitched = {}
    kicks = set()
    for p in parts:
        notes = sorted(n for n in p["notes"] if start <= n[0] < end)
        if not notes:
            continue
        clips = [i["name"] for i in p["items"]
                 if tmap.ticks(i["position"]) < end and tmap.ticks(i["position"] + i["length"]) > start]
        fact = {"clips": clips, "notes_per_bar": round(len(notes) / bars, 1),
                "velocity": [min(n[3] for n in notes), max(n[3] for n in notes)]}
        by_bar = {}
        for n in notes:
            by_bar.setdefault((n[0] - start) // bar, []).append(((n[0] - start) % bar, n[1], n[2], n[3]))
        shapes = [tuple(sorted(by_bar.get(b, []))) for b in range(bars)]
        fact["distinct_bars"] = len(set(shapes))
        fact["repeats_every_bars"] = next((c for c in range(1, bars + 1)
                                           if all(shapes[b] == shapes[b % c] for b in range(bars))), bars)
        if p["drums"]:
            hits = {}
            for n in notes:
                hits[n[1]] = hits.get(n[1], 0) + 1
            names = p["names"]
            fact["hits_per_bar"] = {names.get(k, str(k)): round(v / bars, 1) for k, v in sorted(hits.items())}
            kicks |= {n[0] for n in notes if names.get(n[1], "").startswith("kick")}
            last = [n for n in notes if n[0] >= end - bar]
            fact["last_bar_snares"] = sum(1 for n in last if names.get(n[1], "").startswith("snare"))
        else:
            fact["range"] = [note_name(min(n[1] for n in notes)), note_name(max(n[1] for n in notes))]
            fact["pitch_classes"] = sorted({NAMES[n[1] % 12] for n in notes}, key=NAMES.index)
            if in_key is not None:
                fact["out_of_key"] = sum(1 for n in notes if n[1] % 12 not in in_key)
            fact["root_per_bar"] = [NAMES[min(x[1] for x in by_bar[b]) % 12] if b in by_bar else "-"
                                    for b in range(min(bars, fact["repeats_every_bars"]))]
            hit = [False] * steps_per_bar
            for b in by_bar.values():
                for x in b:
                    hit[x[0] // step] = True
            fact["onsets_across_bars"] = "".join("x" if h else "." for h in hit)
            fact["sustain"] = round(sum(n[2] for n in notes) / (end - start), 2)
            pitched[p["name"]] = notes
        out["parts"][p["name"]] = fact
    out["notes_per_bar"] = round(sum(f["notes_per_bar"] for f in out["parts"].values()), 1)

    # bass against kick, and each pair of pitched parts against each other
    grid = {}
    steps = (end - start) // step
    for name, notes in pitched.items():
        g = [set() for _ in range(steps)]
        for n in notes:
            for i in range((n[0] - start) // step, min(steps, (n[0] + max(n[2] - 1, 0) - start) // step + 1)):
                g[i].add(n[1])
        grid[name] = g
        if kicks:
            on = sum(1 for n in notes if n[0] in kicks)
            over = sum(1 for k in kicks if any(n[0] < k < n[0] + n[2] for n in notes))
            out["parts"][name]["onsets_on_kick"] = on
            out["parts"][name]["held_across_kick"] = over
    names = list(grid)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = clash = tight = 0
            clash_bars = set()
            for at, (x, y) in enumerate(zip(grid[a], grid[b])):
                if not x or not y:
                    continue
                both += 1
                ic = {min((m - n) % 12, (n - m) % 12) for m in x for n in y}
                if 1 in ic:
                    clash += 1
                    clash_bars.add(out["first_bar"] + at // steps_per_bar)
                if any(abs(m - n) in (1, 2) and min(m, n) < 60 for m in x for n in y):
                    tight += 1
            ra, rb = out["parts"][a]["range"], out["parts"][b]["range"]
            la, lb = pitched[a], pitched[b]
            overlap = min(max(n[1] for n in la), max(n[1] for n in lb)) - max(min(n[1] for n in la), min(n[1] for n in lb))
            out["pairs"].append({"a": a, "b": b, "shared_steps": both, "semitone_clash_pct": round(100 * clash / both) if both else 0,
                                 "close_low_pct": round(100 * tight / both) if both else 0,
                                 "clash_bars": sorted(clash_bars),
                                 "range_overlap_semitones": max(overlap, 0), "ranges": [ra, rb]})
    return out


def to_markdown(facts):
    lines = [f"# Facts: {facts['project']}", "",
             f"{facts['tempo']:g} BPM, {facts['time_signature'][0]}/{facts['time_signature'][1]}, {facts['key']} {facts['scale']}"
             + (" at the start; tempo or meter changes by section (in each heading)" if facts["changes"] else ""), ""]
    if facts["tempo_ramps"]:
        lines += ["NOTE: the project has tempo ramps; a section's tempo is the one at its first bar.", ""]
    if facts["audio_not_read"]:
        lines += ["WARNING: audio on these tracks wasn't read: " + ", ".join(facts["audio_not_read"]), ""]
    lines.append("Tracks: " + ", ".join(f"{t['name']} ({t['instrument'] or 'no instrument'})" for t in facts["tracks"]))
    for s in facts["sections"]:
        meter = f", {s['time_signature'][0]}/{s['time_signature'][1]} at {s['tempo']:g} BPM" if facts["changes"] else ""
        lines += ["", f"## {s['name']}: bar {s['first_bar']}, {s['bars']} bars{meter}, {s['notes_per_bar']} notes a bar"]
        for name, f in s["parts"].items():
            lines.append(f"- {name}: {'; '.join(f['clips'])}. {f['notes_per_bar']}/bar, vel {f['velocity'][0]}-{f['velocity'][1]}, "
                         f"repeats every {f['repeats_every_bars']} bars ({f['distinct_bars']} distinct)")
            if "hits_per_bar" in f:
                lines.append(f"    hits/bar {f['hits_per_bar']}; last bar snares {f['last_bar_snares']}")
            else:
                lines.append(f"    range {f['range'][0]}-{f['range'][1]}, sustain {f['sustain']}, out of key {f.get('out_of_key')}, "
                             f"pcs {' '.join(f['pitch_classes'])}")
                lines.append(f"    roots {' '.join(f['root_per_bar'])}; grid {f['onsets_across_bars']}; "
                             f"on kick {f.get('onsets_on_kick')}, across kick {f.get('held_across_kick')}")
        for p in s["pairs"]:
            lines.append(f"- {p['a']}/{p['b']}: semitone clash {p['semitone_clash_pct']}% of {p['shared_steps']} shared 16ths, "
                         f"close low {p['close_low_pct']}%, range overlap {p['range_overlap_semitones']} st, "
                         f"bars {' '.join(map(str, p['clash_bars'])) or 'none'}")
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) == 3 else os.path.dirname(os.path.abspath(path))
    base = os.path.join(out, os.path.splitext(os.path.basename(path))[0])
    facts = analyse(parse_project(path), os.path.basename(path))
    with open(base + ".facts.json", "w") as f:
        json.dump(facts, f, indent=1)
    with open(base + ".facts.md", "w") as f:
        f.write(to_markdown(facts))
    print(base + ".facts.md")


if __name__ == "__main__":
    main()
