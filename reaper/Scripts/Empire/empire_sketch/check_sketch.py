#!/usr/bin/env python3
"""Checks a sketch file before anyone waits on it, and can install it where
Empire Build Sketch looks. Exits 1 and lists every problem if it isn't usable.

    check_sketch.py <sketch.json>
    check_sketch.py <sketch.json> --install <song>   (also copies it into
        ~/.empire/reaper/sketches/<song>/ and makes it the latest; a sketch
        already there is kept under a dated name. Then it builds the sketch in
        the REAPER that's open, so Paul can pick: it never starts REAPER, and
        says "not built" with the reason when it can't)
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time

from read_master import ROOTS, SCALES

DRUM_NOTES = {35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 69, 70}
KICKS = {35, 36}
MIN_UNIQUE_CLIPS = 0.75
RING_WARNING = 0.5
SKETCHES = "~/.empire/reaper/sketches"
REAPER = "/Applications/REAPER.app/Contents/MacOS/REAPER"
BUILD_SCRIPT = "~/Library/Application Support/REAPER/Scripts/Empire/Empire Build Sketch.lua"
BUILD_SECONDS = 180


KIT_TEMPLATES = {"Atlas Kit", "Superior Drummer Kit"}


def drum_parts(doc):
    """Parts that play a drum kit: named Drums or "Drums <something>", or on a
    kit template. Their notes are General MIDI drum notes."""
    out = set()
    for p in doc.get("parts") or []:
        if not isinstance(p, dict):
            continue
        name = str(p.get("name") or "")
        if name == "Drums" or name.startswith("Drums ") or p.get("template") in KIT_TEMPLATES:
            out.add(name)
    return out


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def good_tempo(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 20 <= v <= 960


def good_meter(ts):
    return (isinstance(ts, list) and len(ts) == 2 and all(is_int(x) for x in ts)
            and 1 <= ts[0] <= 64 and ts[1] in (1, 2, 4, 8, 16))


def meter(doc, section):
    """A section's tempo, time signature, clip length in bars and bar length in
    ticks: its own where it sets them, otherwise the song's."""
    setup = doc["setup"]
    ts = section.get("time_signature") or setup["time_signature"]
    loop = section.get("loop_bars") or doc["loop_bars"]
    return section.get("tempo") or setup["tempo"], ts, loop, ts[0] * 3840 // ts[1]


def meter_line(doc):
    """One line naming each section's meter, tempo and clip length, when any
    section sets its own."""
    sections = doc["setup"]["sections"]
    if not any(k in s for s in sections for k in ("tempo", "time_signature", "loop_bars")):
        return None
    seen = [meter(doc, s)[:3] for s in sections]
    return "sections: " + ", ".join(f"{s['name']} {ts[0]}/{ts[1]} at {t:g} BPM, {lb}-bar clips"
                                    for s, (t, ts, lb) in zip(doc["setup"]["sections"], seen))


def problems(doc):
    out = []
    if not isinstance(doc, dict) or doc.get("schema") != "empire.sketch/v1":
        return ["not an empire.sketch/v1 file"]
    setup = doc.get("setup")
    if not isinstance(setup, dict) or setup.get("schema") != "empire.setup/v1":
        return ["setup isn't an empire.setup/v1 block"]
    if doc.get("ppq") != 960:
        out.append("ppq must be 960")
    if not good_tempo(setup.get("tempo")):
        out.append("bad tempo: a number of BPM from 20 to 960")
    if not good_meter(setup.get("time_signature")):
        return out + ["bad time_signature: [beats, note value], e.g. [5, 4] or [7, 8]"]
    if setup.get("key") not in ROOTS:
        out.append(f"unknown key {setup.get('key')}")
    if setup.get("scale") not in SCALES:
        out.append(f"unknown scale {setup.get('scale')}")
    loop_bars, options = doc.get("loop_bars"), doc.get("options")
    if not is_int(loop_bars) or loop_bars < 1:
        return out + ["bad loop_bars"]
    if not is_int(options) or not 1 <= options <= 26:
        return out + ["bad options"]
    letters = [chr(65 + i) for i in range(options)]

    sections = [s.get("name") for s in setup.get("sections", [])]
    if not sections or len(set(sections)) != len(sections) or not all(sections):
        out.append("sections need unique names")
    bad_meter = []
    for s in setup.get("sections", []):
        if not is_int(s.get("bars")) or s["bars"] < 1:
            out.append(f"section {s.get('name')}: bad bars")
        if "tempo" in s and not good_tempo(s["tempo"]):
            bad_meter.append(f"section {s.get('name')}: bad tempo")
        if "time_signature" in s and not good_meter(s["time_signature"]):
            bad_meter.append(f"section {s.get('name')}: bad time_signature")
        if "loop_bars" in s and (not is_int(s["loop_bars"]) or s["loop_bars"] < 1):
            bad_meter.append(f"section {s.get('name')}: bad loop_bars")
    if bad_meter:
        return out + bad_meter
    loops = {s.get("name"): meter(doc, s) for s in setup.get("sections", [])}
    parts = [p.get("name") for p in doc.get("parts", [])]
    if not parts or len(set(parts)) != len(parts) or not all(parts):
        out.append("parts need unique names")

    harmony = doc.get("harmony")
    if not isinstance(harmony, dict):
        out.append("no harmony: one list of chords per section, a chord per loop bar")
        harmony = {}
    for name in sections:
        chords = harmony.get(name)
        want = loops[name][2]
        if not isinstance(chords, list) or len(chords) != want:
            out.append(f"harmony for {name}: needs {want} chords, one a bar of its {want}-bar clips")

    in_key = None
    if setup.get("key") in ROOTS and setup.get("scale") in SCALES:
        in_key = {(ROOTS[setup["key"]] + i) % 12 for i in SCALES[setup["scale"]]}
    seen = {}
    for clip in doc.get("clips", []):
        where = f"{clip.get('section')}/{clip.get('part')}/{clip.get('option')}"
        if clip.get("section") not in sections:
            out.append(f"{where}: unknown section")
        if clip.get("part") not in parts:
            out.append(f"{where}: unknown part")
        if clip.get("option") not in letters:
            out.append(f"{where}: unknown option")
        if not clip.get("label"):
            out.append(f"{where}: no label")
        cell = (clip.get("section"), clip.get("part"))
        if clip.get("option") in seen.setdefault(cell, set()):
            out.append(f"{where}: appears twice")
        seen[cell].add(clip.get("option"))
        notes = clip.get("notes")
        if not notes:
            out.append(f"{where}: no notes")
            continue
        drums = clip.get("part") in drum_parts(doc)
        _, ts, clip_bars, bar_ticks = loops.get(clip.get("section"), meter(doc, {}))
        loop_ticks = clip_bars * bar_ticks
        for n in notes:
            if not (isinstance(n, list) and len(n) == 5 and all(is_int(x) for x in n)):
                out.append(f"{where}: a note isn't [start, pitch, channel, length, velocity] in whole numbers")
                break
            start, pitch, channel, length, velocity = n
            if start < 0 or length <= 0 or start + length > loop_ticks:
                out.append(f"{where}: note at {start} doesn't fit the {clip_bars}-bar loop of "
                           f"{ts[0]}/{ts[1]} ({loop_ticks} ticks)")
                break
            if not (0 <= pitch <= 127 and 0 <= channel <= 15 and 1 <= velocity <= 127):
                out.append(f"{where}: pitch, channel or velocity out of range at {start}")
                break
            if drums and pitch not in DRUM_NOTES:
                out.append(f"{where}: {pitch} isn't a General MIDI drum note")
                break
            if not drums and in_key is not None and pitch % 12 not in in_key and not clip.get("outside_key"):
                out.append(f"{where}: pitch {pitch} is outside the key (set outside_key on the clip if it's on purpose)")
                break
        same = {json.dumps(sorted(c["notes"])) for c in doc["clips"]
                if (c.get("section"), c.get("part")) == cell and c.get("notes")}
        if clip.get("option") == letters[-1] and len(same) < len(seen[cell]):
            out.append(f"{cell[0]}/{cell[1]}: two options are identical")
    clips = [c for c in doc.get("clips", []) if c.get("notes")]
    unique = len({json.dumps(sorted(c["notes"])) for c in clips if all(isinstance(n, list) for n in c["notes"])})
    if clips and unique / len(clips) < MIN_UNIQUE_CLIPS:
        out.append(f"only {unique} of {len(clips)} clips are different: a section needs its own ideas, not copies")
    labels = {}
    for c in doc.get("clips", []):
        labels.setdefault((c.get("section"), c.get("part")), []).append(c.get("label"))
    for cell, names in labels.items():
        if len(set(names)) < len(names):
            out.append(f"{cell[0]}/{cell[1]}: options need different labels to choose by")
    for cell, have in seen.items():
        missing = [x for x in letters if x not in have]
        if missing:
            out.append(f"{cell[0]}/{cell[1]}: missing option {', '.join(missing)}")
    if not seen:
        out.append("no clips")
    return out


def warnings(doc):
    """Things worth looking at that don't stop the sketch being built."""
    out = []
    for s in doc["setup"]["sections"]:
        loop_bars = meter(doc, s)[2]
        if s["bars"] % loop_bars:
            out.append(f"{s['name']}: {s['bars']} bars isn't a whole number of {loop_bars}-bar loops")
    for section in {c["section"] for c in doc["clips"]}:
        kicks = {n[0] for c in doc["clips"] if c["section"] == section and c["part"] in drum_parts(doc)
                 for n in c["notes"] if n[1] in KICKS}
        for c in doc["clips"]:
            if c["section"] == section and c["part"] == "Bass":
                hits = sum(1 for n in c["notes"] if n[0] in kicks)
                if hits:
                    out.append(f"{section}/Bass/{c['option']}: {hits} notes start on a kick")
                rung = sum(1 for k in kicks if any(n[0] < k < n[0] + n[3] for n in c["notes"]))
                if kicks and rung / len(kicks) > RING_WARNING:
                    out.append(f"{section}/Bass/{c['option']}: rings through {rung} of {len(kicks)} kicks")
    return sorted(out)


def slug(song):
    """A song's folder name. A run's folder is called "Song Sketch - <song>", and
    that name means the same song."""
    name = re.sub(r"[^a-z0-9]+", "-", song.lower()).strip("-")
    return re.sub(r"^song-(sketch|analysis)-", "", name)


def install(path, song, root=SKETCHES):
    root = os.path.expanduser(root)
    name = slug(song)
    if not name:
        raise ValueError(f"no usable song name in {song!r}")
    folder = os.path.join(root, name)
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, "sketch.json")
    if os.path.exists(target):
        os.rename(target, os.path.join(folder, time.strftime("sketch-%Y%m%d-%H%M%S.json")))
    shutil.copyfile(path, target)
    with open(os.path.join(root, "latest"), "w") as f:
        f.write(target + "\n")
    return target


def reaper_running():
    try:
        return subprocess.run(["pgrep", "-x", "REAPER"], stdout=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


def start_build():
    """Hands Empire Build Sketch to the REAPER that's open (-nonewinst never starts one)."""
    try:
        subprocess.run([REAPER, "-nonewinst", os.path.expanduser(BUILD_SCRIPT)], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=60, check=False)
    except subprocess.TimeoutExpired:
        pass  # REAPER has it; sketch.log says when it's built


def build(target, root=SKETCHES, running=reaper_running, start=start_build, wait=BUILD_SECONDS, pause=1):
    """Builds the installed sketch in REAPER and waits for Empire Build Sketch to log
    it. Returns the log line, or raises BuildError saying why it isn't built."""
    if not running():
        raise BuildError("REAPER isn't open on this machine. Open it and run Empire Build Sketch.")
    log = os.path.join(os.path.expanduser(root), "sketch.log")
    seen = os.path.getsize(log) if os.path.exists(log) else 0
    start()
    end = time.time() + wait
    while True:
        if os.path.exists(log):
            with open(log) as f:
                f.seek(seen)
                for line in f.read().splitlines():
                    if f" built {target}:" in line:
                        return line.split(" built ", 1)[1]
        if time.time() >= end:
            raise BuildError(f"REAPER didn't finish building it in {wait} seconds. Look at REAPER's "
                             "console window, then run Empire Build Sketch.")
        time.sleep(pause)


class BuildError(Exception):
    pass


def main():
    args = sys.argv[1:]
    if len(args) not in (1, 3) or (len(args) == 3 and args[1] != "--install"):
        raise SystemExit(__doc__)
    with open(args[0]) as f:
        doc = json.load(f)
    found = problems(doc)
    if found:
        print("\n".join("PROBLEM " + p for p in found))
        sys.exit(1)
    for w in warnings(doc):
        print("WARNING " + w)
    print(f"ok: {len(doc['clips'])} clips, {len(doc['setup']['sections'])} sections, {len(doc['parts'])} parts")
    if meter_line(doc):
        print(meter_line(doc))
    if len(args) == 3:
        target = install(args[0], args[2])
        print("installed " + target)
        try:
            print("built in REAPER: " + build(target))
        except BuildError as why:
            print("NOT BUILT: " + str(why))


if __name__ == "__main__":
    main()
