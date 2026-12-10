#!/usr/bin/env python3
"""Explainer episodes: time them, check them, draw stills, render and verify.

E is the episode's media folder, ~/.empire/explainer/<topic>/ (voice/, episode/, stills/,
renders/). The episode format and the components are in remotion/src/explainer/README.md.

    explainer.py doctor
    explainer.py sync   --episode E/episode/episode.json --voice E/voice/voice.json
    explainer.py check  --episode E/episode/episode.json [--script script-1.md]
    explainer.py stills --episode E/episode/episode.json --dir E --out E/stills [--scenes S01,S03]
    explainer.py sheet  --stills E/stills --episode E/episode/episode.json --out contact-sheet.jpg
    explainer.py sheet  --video E/renders/episode-1.mp4 --episode E/episode/episode.json --out sheet.jpg
    explainer.py render --episode E/episode/episode.json --dir E --out E/renders/episode-1.mp4
                        [--wait 540] [--heartbeat <run folder>/heartbeat.log] [--detach] [--force]
    explainer.py status --dir E
    explainer.py verify --video E/renders/episode-1.mp4 --voice E/voice/voice.json
    explainer.py pilot  --voice voice.json --audio narration.mp3 --dir E

Exit codes: 0 ok, 1 failed, 75 the render is still going (run the same command again).

render works in a process of its own, so it outlives the call that started it. Running it
again waits for the same render; it never overwrites a file.

Needs node and ffmpeg, and Pillow for sheet (use ~/.venvs/video/bin/python).
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
from cut import REMOTION, describe, ffprobe, grab, sheet  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(REMOTION, "examples")
STILL_RUNNING = 75
LEAD_IN, TAIL = 0.6, 4.0
CONTAINERS = ("Cluster", "Node", "Namespace")
CUE = re.compile(r"^([BS]\d+)(?:(\$)|@(\d+(?:\.\d+)?)%)?([+-]\d+(?:\.\d+)?)?$")
# The names of props that hold a cue. stateAt holds a list of {at, state} instead.
CUE_PROP = re.compile(r"^(at|until|enter|exit)$|At$")
DISCLAIMER = re.compile(r"\b(views?|opinions?|employer|personal|disclaimer)\b", re.I)


class Problem(Exception):
    """Something to tell the user, without a traceback."""


def load(path):
    try:
        with open(path) as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise Problem(f"there's no {path}")
    except ValueError as e:
        raise Problem(f"{path} isn't valid JSON: {e}")


def save(path, doc):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(doc, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def media_dir(episode, given=None):
    """E: what was given, or the folder the episode's own folder is in."""
    if given:
        return os.path.abspath(given)
    folder = os.path.dirname(os.path.abspath(episode))
    return os.path.dirname(folder) if os.path.basename(folder) == "episode" else folder


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


# ---------- times ----------

def included(voice):
    return [b for b in voice["beats"] if b.get("included", True)]


def resolve(cue, voice, episode):
    """A cue in seconds of narration. src/explainer/episode.ts has the same rules."""
    m = CUE.match(cue) if isinstance(cue, str) else None
    if not m:
        raise Problem(f"{cue!r} isn't a cue")
    ident, end, percent, offset = m.groups()
    spans = included(voice) if ident[0] == "B" else episode["scenes"]
    span = next((s for s in spans if s["id"] == ident), None)
    if span is None:
        raise Problem(f"cue {cue!r}: there's no {ident} in the narration")
    length = span.get("duration") or 0
    part = length if end else length * float(percent) / 100 if percent else 0
    return (span.get("start") or 0) + part + float(offset or 0)


def beat_errors(episode, voice):
    """Every included beat belongs to exactly one scene, and to the right one."""
    known = {b["id"]: b for b in voice["beats"]}
    errors, owner = [], {}
    for s in episode["scenes"]:
        if not s["beats"]:
            errors.append(f"{s['id']} has no beats")
        for b in s["beats"]:
            if b not in known:
                errors.append(f"{s['id']} names {b}, which isn't in voice.json")
            elif not known[b].get("included", True):
                errors.append(f"{s['id']} names {b}, which was left out of the narration")
            if b in owner:
                errors.append(f"{b} is in both {owner[b]} and {s['id']}")
            owner[b] = s["id"]
    errors += [f"{b['id']} isn't in any scene" for b in included(voice) if b["id"] not in owner]
    order = [b for s in episode["scenes"] for b in s["beats"]]
    if not errors and order != [b["id"] for b in included(voice)]:
        errors.append("the beats aren't in the order they're spoken")
    return errors


def sync(episode_path, voice_path, folder=None):
    episode, voice = load(episode_path), load(voice_path)
    base = media_dir(episode_path, folder)
    errors = beat_errors(episode, voice)
    if errors:
        raise Problem("\n".join(errors))

    def within(path):
        rel = os.path.relpath(os.path.abspath(path), base)
        if rel.startswith(".."):
            raise Problem(f"{path} has to be inside {base}: copy it there first")
        return rel

    episode["voice"] = within(voice_path)
    episode["audio"] = ""
    if voice.get("narration_file"):
        audio = os.path.join(os.path.dirname(os.path.abspath(voice_path)), voice["narration_file"])
        if not os.path.exists(audio):
            raise Problem(f"the narration {audio} isn't there")
        episode["audio"] = within(audio)
    episode.setdefault("leadIn", LEAD_IN)
    episode.setdefault("tail", TAIL)
    beats = {b["id"]: b for b in included(voice)}
    starts = [beats[s["beats"][0]]["start"] for s in episode["scenes"]]
    for s, start, end in zip(episode["scenes"], starts, starts[1:] + [voice["total_s"] + episode["tail"]]):
        s["start"], s["duration"] = round(start, 3), round(end - start, 3)
    save(episode_path, episode)
    total = episode["leadIn"] + voice["total_s"] + episode["tail"]
    print(f"{len(episode['scenes'])} scenes, {len(beats)} beats, {clock(total)} ({round(total * episode['fps'])} frames)")


# ---------- checks ----------

def walk(elements, parent=None):
    for e in elements:
        yield e, parent
        yield from walk(e.get("children") or [], e)


def cues_in(value, key=""):
    """Every cue inside an element, wherever its props put it (children have their own)."""
    if isinstance(value, dict):
        for k, v in value.items():
            if k != "children":
                yield from cues_in(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from cues_in(v)
    elif isinstance(value, str) and CUE_PROP.search(key):
        yield value


def labels(e):
    """The words an element puts on screen: (where, text, whether the 8-word limit applies)."""
    p, kind = e["props"], e["type"]
    plain = {"TitleCard": ("title", "subtitle", "eyebrow"), "Cluster": ("label", "chip"), "Node": ("label", "role"),
             "Namespace": ("name",), "Pod": ("name",), "ResourceCard": ("kind", "name", "badge"), "Operator": ("name",),
             "Link": ("label",), "Counter": ("label", "unit"), "Callout": ("text",), "CodeBlock": ("title",),
             "Outro": ("footnote",)}.get(kind, ())
    for k in plain:
        if p.get(k):
            yield k, p[k], k != "footnote"
    for b in p.get("badges") or []:
        yield "badge", b, True
    for k in ("items", "lines"):
        for item in p.get(k) or []:
            yield k, item["text"], True
    for k in ("left", "right") if kind == "Compare" else ():
        yield f"{k} heading", p[k]["heading"], True
        for item in p[k]["items"]:
            yield f"{k} item", item["text"], True
    if (p.get("capacity") or {}).get("label"):
        yield "capacity", p["capacity"]["label"], True
    if kind == "CodeBlock":
        for line in p["code"].splitlines():
            yield "code", line, False
    for f in p.get("fields") or []:
        yield "field", f["v"], False


def flat(text):
    """Text without its punctuation, spacing or case, to look for it in the script."""
    return re.sub(r"[^\w]+", " ", text.lower()).strip()


def forbidden_terms():
    with open(os.path.join(HERE, "forbidden-terms.txt")) as fh:
        return [t.strip() for t in fh if t.strip() and not t.startswith("#")]


def check(episode_path, script=None, folder=None):
    """(errors, warnings)"""
    run = subprocess.run(["node", os.path.join(REMOTION, "scripts", "check-json.mjs"), os.path.abspath(episode_path)],
                         capture_output=True, text=True)
    if run.returncode:
        # Wrong types make the checks below meaningless, so stop here.
        return (run.stdout + run.stderr).strip().splitlines(), []
    episode = load(episode_path)
    base = media_dir(episode_path, folder)
    voice = load(os.path.join(base, episode["voice"]))
    errors, warnings = beat_errors(episode, voice), []
    if any("start" not in s or "duration" not in s for s in episode["scenes"]):
        errors.append("the scenes have no times: run sync")
    if errors:
        return errors, warnings
    if episode["audio"] and not os.path.exists(os.path.join(base, episode["audio"])):
        errors.append(f"the narration {episode['audio']} isn't in {base}")

    terms = forbidden_terms()
    words = flat(open(script).read()) if script else None
    beats = {b["id"]: b for b in included(voice)}
    seen = {}
    for s in episode["scenes"]:
        own = {e["id"] for e, _ in walk(s["elements"])}
        moments = []
        for e, parent in walk(s["elements"]):
            here = f"{s['id']} {e['id']}"
            if e["id"] in seen:
                errors.append(f"{here}: the id is already used in {seen[e['id']]}")
            seen[e["id"]] = s["id"]
            p = e["props"]
            targets = {"Link": [p.get("from"), p.get("to")], "Callout": [p.get("anchor")],
                       "Operator": p.get("reconciles"), "Focus": p.get("target")}.get(e["type"]) or []
            for t in [targets] if isinstance(targets, str) else targets:
                if t is not None and t not in own:
                    errors.append(f"{here}: there's no element {t!r} in {s['id']}")
            for cue in cues_in(e):
                try:
                    when = resolve(cue, voice, episode)
                except Problem as problem:
                    errors.append(f"{here}: {problem}")
                    continue
                ident = CUE.match(cue).group(1)
                if ident != s["id"] and ident not in s["beats"]:
                    errors.append(f"{here}: the cue {cue!r} is from outside {s['id']}")
                moments.append(when)
            if parent and "place" in e:
                errors.append(f"{here}: only top-level elements take a place")
            place = e.get("place")
            if place and (place["col"] < 1 or place["row"] < 1 or place["w"] < 1 or place["h"] < 1
                          or place["col"] + place["w"] > 13 or place["row"] + place["h"] > 7):
                errors.append(f"{here}: its place is off the 12 x 6 grid")
            if e["type"] == "Compare" and any(len(p[k]["items"]) > 6 for k in ("left", "right")):
                warnings.append(f"{here}: more than 6 items on a side")
            if e["type"] == "CodeBlock":
                lines = p["code"].splitlines()
                if len(lines) > 10 or max(map(len, lines), default=0) > 60:
                    warnings.append(f"{here}: the code is over 10 lines or 60 columns")
            for where, text, limited in labels(e):
                count = len(re.findall(r"\w[\w'’./-]*", text))
                if limited and count > 8:
                    errors.append(f"{here}: {where} {text!r} is {count} words (8 at most)")
                for term in terms:
                    if term.lower() not in text.lower():
                        continue
                    disclaims = where == "footnote" or e["type"] == "TitleCard" or (
                        e["type"] == "Callout" and p["kind"] == "note" and DISCLAIMER.search(text))
                    (errors if disclaims else warnings).append(f"{here}: {where} says {term!r}"
                                                               + ("" if disclaims else " (fine in a citation)"))
                if words is not None and flat(text) and flat(text) not in words:
                    warnings.append(f"{here}: {where} {text!r} isn't in the script")
        for term in terms:
            if term.lower() in s["title"].lower() or term.lower() in episode["title"].lower():
                warnings.append(f"{s['id']}: a title says {term!r}")
        for b in s["beats"]:
            a, z = beats[b]["start"], beats[b]["start"] + beats[b]["duration"]
            inside = sorted(m for m in moments if a - 0.01 <= m <= z)
            if not inside:
                warnings.append(f"{s['id']}: nothing happens during {b} ({z - a:.0f} s)")
            elif max(y - x for x, y in zip([a, *inside], [*inside, z])) > 20:
                warnings.append(f"{s['id']}: over 20 s without a change in {b}")
    return errors, warnings


# ---------- pictures ----------

def node_stills(episode_path, base, frames):
    """Renders frames in one go; gives back the lines the page logged (fonts, layout)."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump({"episode": os.path.abspath(episode_path), "publicDir": base, "frames": frames}, fh)
    try:
        run = subprocess.run(["node", os.path.join(REMOTION, "scripts", "stills.mjs"), fh.name],
                             capture_output=True, text=True, cwd=REMOTION)
    finally:
        os.unlink(fh.name)
    if run.returncode:
        raise Problem("the stills failed:\n" + (run.stdout + run.stderr).strip()[-3000:])
    return run.stdout.splitlines()


def need_modules():
    if not os.path.isdir(os.path.join(REMOTION, "node_modules", "@remotion", "renderer")):
        raise Problem(f"run npm install in {REMOTION} first")


def middle(scene):
    return scene["start"] + scene["duration"] / 2


def still_name(scene):
    t = int(middle(scene))
    return f"{scene['id']}-{t // 60}m{t % 60:02d}s.png"


def stills(episode_path, folder, out, only=None):
    """A still of each scene at its middle. Also looks at each scene near its end, where
    everything has entered, for layout problems. Gives back those problems."""
    need_modules()
    episode = load(episode_path)
    base, out = media_dir(episode_path, folder), os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    scenes = [s for s in episode["scenes"] if not only or s["id"] in only]
    if only and len(scenes) != len(only):
        raise Problem(f"there's no scene {', '.join(sorted(set(only) - {s['id'] for s in scenes}))}")
    if any("start" not in s for s in scenes):
        raise Problem("the scenes have no times: run sync")
    frames = []
    for s in scenes:
        for old in os.listdir(out):
            if re.fullmatch(re.escape(s["id"]) + r"-\d+m\d+s\.png", old):
                os.unlink(os.path.join(out, old))
        fps, lead = episode["fps"], episode["leadIn"]
        frames.append({"frame": round((lead + middle(s)) * fps), "out": os.path.join(out, still_name(s))})
        frames.append({"frame": round((lead + s["start"] + s["duration"] - 1) * fps)})
    said = node_stills(episode_path, base, frames)
    for line in said:
        if not line.startswith("FONT OK"):
            print(line)
    if any(line.startswith("FONT FAIL") for line in said):
        raise Problem("a font didn't load, so the stills aren't right")
    found = [line for line in said if line.startswith("LAYOUT")]
    print(f"{len(scenes)} stills in {out}, {len(found)} layout problem{'' if len(found) == 1 else 's'}")
    return found


def still_sheet(folder, episode_path, out):
    episode = load(episode_path)
    frames, names = [], []
    for s in episode["scenes"]:
        f = os.path.join(folder, still_name(s))
        if os.path.exists(f):
            frames.append(f)
            span = s["beats"][0] + (f"-{s['beats'][-1]}" if len(s["beats"]) > 1 else "")
            names.append(f"{s['id']} {span} {clock(middle(s))}")
    if not frames:
        raise Problem(f"there are no stills in {folder}")
    with tempfile.TemporaryDirectory() as tmp:
        small = []
        for i, f in enumerate(frames):
            small.append(os.path.join(tmp, f"{i}.png"))
            grab(f, 0, small[-1], width=640)
        sheet(small, names, out, cols=3)


def video_sheet(video, episode_path, out, folder=None):
    episode = load(episode_path)
    voice = load(os.path.join(media_dir(episode_path, folder), episode["voice"]))
    with tempfile.TemporaryDirectory() as tmp:
        frames, names = [], []
        for b in included(voice):
            f = os.path.join(tmp, f"{b['id']}.png")
            t = episode["leadIn"] + b["start"] + b["duration"] / 2
            grab(video, t, f)
            frames.append(f)
            names.append(f"{b['id']} {clock(t)}")
        sheet(frames, names, out)


# ---------- the render ----------

def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def read_status(path):
    """A render's status, with one that died without saying so marked as failed."""
    if not os.path.exists(path):
        return None
    doc = load(path)
    if doc["state"] in ("rendering", "encoding") and not alive(doc["pid"]):
        time.sleep(1)  # it may have finished between the two looks
        doc = load(path)
        if doc["state"] in ("rendering", "encoding"):
            doc.update(state="failed", exit_code=1, error="the render process died without saying why; see the .log beside it")
            save(path, doc)
    return doc


def one_line(doc):
    eta = f", about {clock(doc['eta_s'])} left" if doc.get("eta_s") else ""
    return (f"{os.path.basename(doc['out'])} {doc['state']} {doc['percent']}%, frame {doc['frames']} of "
            f"{doc['total'] or '?'}, {clock(doc['elapsed_s'])} so far{eta}")


def render(episode_path, folder, out, wait=540, heartbeat=None, force=False, concurrency=None):
    need_modules()
    episode = load(episode_path)
    base, out = media_dir(episode_path, folder), os.path.abspath(out)
    if not out.endswith(".mp4"):
        raise Problem("--out has to end in .mp4")
    if any("start" not in s for s in episode["scenes"]):
        raise Problem("the scenes have no times: run sync")
    digest = hashlib.sha256()
    for path in (episode_path, os.path.join(base, episode["voice"])):
        with open(path, "rb") as fh:
            digest.update(fh.read())
    digest = digest.hexdigest()
    stem = out[:-len(".mp4")]
    status = stem + ".status.json"
    doc = read_status(status)
    running = doc and doc["state"] in ("rendering", "encoding")
    if running and doc["hash"] != digest:
        raise Problem(f"{out} is being rendered from an earlier version of the episode: wait for it, then use the next number")
    if os.path.exists(out):
        if doc and doc["state"] == "done" and doc["hash"] == digest:
            print(f"{out} is already rendered\n{describe(out)}")
            return 0
        raise Problem(f"{out} exists, and every round gets a new file: use the next number")
    if doc and doc["state"] == "failed" and not force:
        raise Problem(f"the last try failed (--force tries again): {doc['error']}")
    if not running:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        job = stem + ".job.json"
        save(job, {"episode": os.path.abspath(episode_path), "publicDir": base, "out": out, "status": status, "hash": digest,
                   **({"concurrency": concurrency} if concurrency else {})})
        if os.path.exists(status):
            os.unlink(status)
        with open(stem + ".log", "w") as log:
            child = subprocess.Popen(["node", os.path.join(REMOTION, "scripts", "render.mjs"), job], cwd=REMOTION,
                                     stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        for _ in range(100):
            if os.path.exists(status):
                break
            if child.poll() is not None:
                raise Problem(f"the render didn't start; see {stem}.log")
            time.sleep(0.2)
        print(f"started {os.path.basename(out)} (process {child.pid})")
    until, told = time.time() + wait, 0.0
    while True:
        doc = read_status(status)
        if doc is None:
            raise Problem(f"the render didn't start; see {stem}.log")
        ended = doc["state"] in ("done", "failed")
        if ended or time.time() - told >= 30:
            told = time.time()
            line = one_line(doc)
            print(line, flush=True)
            if heartbeat:
                with open(heartbeat, "a") as fh:
                    fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {line}\n")
        if doc["state"] == "failed":
            raise Problem(f"the render failed: {doc['error']}")
        if doc["state"] == "done":
            per = doc["elapsed_s"] / doc["total"]
            print(f"{describe(out)}\n{doc['total']} frames in {clock(doc['elapsed_s'])}, {per:.3f} s a frame, "
                  f"{doc['concurrency']} at a time")
            return 0
        if time.time() >= until:
            print("still rendering: run the same command again")
            return STILL_RUNNING
        time.sleep(2)


def newest_status(folder):
    renders = os.path.join(folder, "renders")
    found = [os.path.join(renders, f) for f in os.listdir(renders) if f.endswith(".status.json")] if os.path.isdir(renders) else []
    return read_status(max(found, key=os.path.getmtime)) if found else None


def verify(video, voice_path, episode_path=None):
    """Prints the render's report; True if everything passed."""
    voice = load(voice_path)
    if episode_path is None:
        guess = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(video))), "episode", "episode.json")
        episode_path = guess if os.path.exists(guess) else None
    episode = load(episode_path) if episode_path else {"leadIn": LEAD_IN, "tail": TAIL, "fps": 30, "width": 1920, "height": 1080}
    doc = ffprobe(video)
    kinds = [s["codec_type"] for s in doc["streams"]]
    pic = next((s for s in doc["streams"] if s["codec_type"] == "video"), {})
    got, want = float(doc["format"]["duration"]), episode["leadIn"] + voice["total_s"] + episode["tail"]
    num, den = (int(x) for x in pic.get("r_frame_rate", "0/1").split("/"))
    ok = True

    def report(good, text):
        nonlocal ok
        ok = ok and good
        print(("OK    " if good else "FAIL  ") + text)

    print(f"{describe(video)}\n  {os.path.getsize(video) / 1e6:.1f} MB")
    size = (pic.get("width"), pic.get("height"))
    report(size == (episode["width"], episode["height"]), f"size {size[0]}x{size[1]}")
    report(den and num / den == episode["fps"], f"{num / (den or 1):g} fps")
    report(sorted(kinds) == ["audio", "video"], f"streams: {', '.join(kinds)}")
    report(abs(got - want) <= 1, f"length {got:.2f} s (narration, lead-in and tail: {want:.2f} s)")
    if "audio" in kinds:
        heard = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vn", "-af", "silencedetect=noise=-50dB:d=2,ebur128",
                                "-f", "null", "-"], capture_output=True, text=True).stderr
        pairs = zip(re.findall(r"silence_start: ([-\d.]+)", heard), [*re.findall(r"silence_end: ([\d.]+)", heard), str(got)])
        gaps = [(float(a), float(z)) for a, z in pairs]
        # The lead-in and the tail are meant to be quiet.
        mid = [(a, z) for a, z in gaps if a > episode["leadIn"] + 0.5 and a < episode["leadIn"] + voice["total_s"] - 1]
        report(not mid, "no silence over 2 s in the narration" if not mid
               else "silence in the narration: " + ", ".join(f"{clock(a)} for {z - a:.1f} s" for a, z in mid))
        loud = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", heard)
        print(f"INFO  loudness {loud[-1] if loud else '?'} LUFS")
    return bool(ok)


# ---------- the machine, and the pilot ----------

def doctor():
    ok = True

    def report(good, text):
        nonlocal ok
        ok = ok and bool(good)
        print(("OK    " if good else "FAIL  ") + text)

    for tool in ("node", "ffmpeg", "ffprobe"):
        report(shutil.which(tool), tool)
    try:
        import PIL  # noqa: F401
        report(True, "Pillow")
    except ImportError:
        report(False, "Pillow: run this with ~/.venvs/video/bin/python")
    pins = load(os.path.join(REMOTION, "package.json"))["dependencies"]
    for name, want in pins.items():
        if "remotion" not in name:
            continue
        path = os.path.join(REMOTION, "node_modules", name, "package.json")
        got = load(path)["version"] if os.path.exists(path) else "not installed (npm install)"
        report(got == want, f"{name} {got}" + ("" if got == want else f", wanted {want}"))
    if not ok:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "still.png")
        try:
            said = node_stills(os.path.join(EXAMPLES, "gallery.json"), EXAMPLES, [{"frame": 60, "out": out}])
        except Problem as e:
            report(False, str(e))
            return False
        for line in said:
            if line.startswith("FONT"):
                report(line.startswith("FONT OK"), "font " + line.split(" ", 2)[2])
        report(sum(line.startswith("FONT OK") for line in said) == 3, "all three fonts")
        report(os.path.exists(out), "a still renders")
    return ok


def pilot(voice_path, audio, folder, episode_path, wait):
    """Cuts an episode's own beats out of a longer narration and renders them as a short."""
    folder = os.path.abspath(folder)
    full = load(voice_path)
    wanted = {b for s in load(episode_path)["scenes"] for b in s["beats"]}
    groups = {}
    for b in included(full):
        if b["id"] in wanted:
            groups.setdefault(b["scene"], []).append(b)
    gap, at, beats, parts = full.get("gap_scene_s", 0.9), 0.0, [], []
    for group in groups.values():
        a, z = group[0]["start"], group[-1]["start"] + group[-1]["duration"]
        beats += [{**b, "start": round(at + b["start"] - a, 3)} for b in group]
        parts.append((a, z))
        at += z - a + gap
    total = round(at - gap, 3)
    chain = "".join(f"[0:a]atrim={a}:{z},asetpts=PTS-STARTPTS,apad=pad_dur={gap}[p{i}];" for i, (a, z) in enumerate(parts))
    chain += "".join(f"[p{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1,atrim=0:{total}[a]"
    os.makedirs(os.path.join(folder, "voice"), exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", audio, "-filter_complex", chain, "-map", "[a]",
                    os.path.join(folder, "voice", "narration-pilot.wav")], check=True)
    voice = os.path.join(folder, "voice", "voice.json")
    save(voice, {**{k: v for k, v in full.items() if k != "beats"}, "total_s": total, "narration_file": "narration-pilot.wav", "beats": beats})
    episode = os.path.join(folder, "episode", "episode.json")
    save(episode, load(episode_path))
    sync(episode, voice)
    errors, warnings = check(episode)
    for line in errors + warnings:
        print(line)
    if errors:
        return 1
    stills(episode, folder, os.path.join(folder, "stills"))
    still_sheet(os.path.join(folder, "stills"), episode, os.path.join(folder, "contact-sheet.jpg"))
    out, n = os.path.join(folder, "renders", "pilot-1.mp4"), 1
    while os.path.exists(out):
        n += 1
        out = os.path.join(folder, "renders", f"pilot-{n}.mp4")
    code = render(episode, folder, out, wait)
    if code == 0:
        verify(out, voice, episode)
        doc = load(out[:-len(".mp4")] + ".status.json")
        frames = round((LEAD_IN + full["total_s"] + TAIL) * 30)
        print(f"a full episode of {frames} frames would take about {clock(frames * doc['elapsed_s'] / doc['total'])}")
    return code


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def command(name, *required, **optional):
        c = sub.add_parser(name)
        for o in required:
            c.add_argument(f"--{o}", required=True)
        for o, default in optional.items():
            flag = f"--{o}"
            if default is False:
                c.add_argument(flag, action="store_true")
            else:
                c.add_argument(flag, type=type(default) if default is not None else str, default=default)
        return c

    command("doctor")
    command("sync", "episode", "voice", dir=None)
    command("check", "episode", script=None, dir=None)
    command("stills", "episode", "out", dir=None, scenes=None)
    command("sheet", "episode", "out", stills=None, video=None, dir=None)
    command("render", "episode", "out", dir=None, heartbeat=None, detach=False, force=False).add_argument("--wait", type=int)
    sub.choices["render"].add_argument("--concurrency", type=int)
    command("status", "dir")
    command("verify", "video", "voice", episode=None)
    command("pilot", "voice", "audio", "dir", episode=os.path.join(EXAMPLES, "pilot-ep001.json"), wait=3600)
    a = p.parse_args(argv)
    try:
        if a.cmd == "doctor":
            return 0 if doctor() else 1
        if a.cmd == "sync":
            sync(a.episode, a.voice, a.dir)
        elif a.cmd == "check":
            errors, warnings = check(a.episode, a.script, a.dir)
            for line in errors:
                print("ERROR  " + line)
            for line in warnings:
                print("WARN   " + line)
            print(f"{len(errors)} errors, {len(warnings)} warnings")
            return 1 if errors else 0
        elif a.cmd == "stills":
            stills(a.episode, a.dir, a.out, [s.strip() for s in a.scenes.split(",")] if a.scenes else None)
        elif a.cmd == "sheet":
            if bool(a.stills) == bool(a.video):
                p.error("sheet takes --stills or --video")
            os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
            if a.stills:
                still_sheet(a.stills, a.episode, a.out)
            else:
                video_sheet(a.video, a.episode, a.out, a.dir)
        elif a.cmd == "render":
            wait = a.wait if a.wait is not None else 0 if a.detach else 540
            return render(a.episode, a.dir, a.out, wait, a.heartbeat, a.force, a.concurrency)
        elif a.cmd == "status":
            doc = newest_status(a.dir)
            print(one_line(doc) + (f"\n{doc['error']}" if doc["error"] else "") if doc else f"no renders in {a.dir}")
        elif a.cmd == "verify":
            return 0 if verify(a.video, a.voice, a.episode) else 1
        elif a.cmd == "pilot":
            return pilot(a.voice, a.audio, a.dir, a.episode, a.wait)
        return 0
    except Problem as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
