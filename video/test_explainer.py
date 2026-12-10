#!/usr/bin/env python3
"""Tests for explainer.py: the cue rules, sync, and what check refuses. Needs node."""

import contextlib
import copy
import io
import json
import os
import tempfile

import explainer as x

with open(os.path.join(x.EXAMPLES, "cues.json")) as fh:
    cues = json.load(fh)
for cue, want in cues["cues"].items():
    got = x.resolve(cue, cues["voice"], {"scenes": cues["scenes"]})
    assert abs(got - want) < 1e-6, f"{cue}: {got}, not {want}"
for cue in cues["errors"]:
    try:
        x.resolve(cue, cues["voice"], {"scenes": cues["scenes"]})
    except x.Problem:
        continue
    raise AssertionError(f"{cue!r} should be an error")

VOICE = {"total_s": 20.0, "narration_file": None, "beats": [
    {"id": "B01", "scene": 1, "start": 0.0, "duration": 8.0, "included": True},
    {"id": "B02", "scene": 2, "start": 9.0, "duration": 11.0, "included": True},
    {"id": "B03", "scene": 2, "included": False, "start": None, "duration": None}]}
EPISODE = {"version": 1, "topic": "t", "title": "T", "channel": "catdevtech", "fps": 30, "width": 1920, "height": 1080,
           "voice": "", "audio": "", "leadIn": 0.6, "tail": 4.0, "scenes": [
               {"id": "S01", "title": "One", "beats": ["B01"], "elements": [
                   {"id": "a", "type": "Pod", "enter": "B01+1", "props": {"name": "etcd"}},
                   {"id": "b", "type": "Pod", "enter": "B01+1", "props": {"name": "api"}},
                   {"id": "l", "type": "Link", "enter": "B01+2", "props": {"from": "a", "to": "b"}}]},
               {"id": "S02", "title": "Two", "beats": ["B02"], "elements": [
                   {"id": "o", "type": "Outro", "enter": "B02", "props": {"lines": [{"text": "Done", "at": "B02+1"}]}}]}]}


def run(change=None, voice=VOICE):
    """Syncs and checks the episode with a change made to it: (errors, warnings, episode)."""
    with tempfile.TemporaryDirectory() as tmp:
        e, v = os.path.join(tmp, "episode", "episode.json"), os.path.join(tmp, "voice", "voice.json")
        doc = copy.deepcopy(EPISODE)
        if change:
            change(doc["scenes"])
        x.save(e, doc)
        x.save(v, voice)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                x.sync(e, v)
        except x.Problem as p:
            return str(p).splitlines(), [], None
        return (*x.check(e), x.load(e))


def refuses(text, change):
    errors = run(change)[0]
    assert any(text in line for line in errors), f"wanted an error with {text!r}, got {errors}"


errors, warnings, doc = run()
assert not errors and not warnings, (errors, warnings)
assert [(s["start"], s["duration"]) for s in doc["scenes"]] == [(0.0, 9.0), (9.0, 15.0)]
assert doc["voice"] == "voice/voice.json"

refuses("isn't in voice.json", lambda s: s[0]["beats"].append("B09"))
refuses("left out of the narration", lambda s: s[1]["beats"].append("B03"))
refuses("is in both", lambda s: s[1]["beats"].append("B01"))
refuses("isn't in any scene", lambda s: s.pop())
refuses("already used", lambda s: s[1]["elements"][0].update(id="a"))
refuses("no element 'zz'", lambda s: s[0]["elements"][2]["props"].update(to="zz"))
refuses("from outside S01", lambda s: s[0]["elements"][0].update(enter="B02"))
refuses("isn't a cue", lambda s: s[0]["elements"][0].update(enter="3 seconds in"))
refuses("is 9 words", lambda s: s[0]["elements"][0]["props"].update(name="one two three four five six seven eight nine"))
refuses('"children"', lambda s: s[0]["elements"][0].update(children=[]))
refuses("off the 12 x 6 grid", lambda s: s[0]["elements"][0].update(place={"col": 10, "row": 1, "w": 4, "h": 1}))
refuses("does not exist in type 'PodProps'", lambda s: s[0]["elements"][0]["props"].update(label="a Node's prop"))
refuses("does not exist in type 'PodProps'", lambda s: s[0]["elements"][0]["props"].update(nmae="x"))
refuses("Type '\"Blob\"'", lambda s: s[0]["elements"][0].update(type="Blob"))
refuses("says 'Red Hat'", lambda s: s[1]["elements"][0]["props"].update(footnote="Not the views of red hat."))
# A citation may name it, and so may any other label, with a warning.
errors, warnings, _ = run(lambda s: (s[0].update(sources=[{"publisher": "Red Hat docs", "title": "Hosted control planes"}]),
                                     s[0]["elements"][0]["props"].update(name="Red Hat account")))
assert not errors and len(warnings) == 1, (errors, warnings)
# Nothing during a beat, and more than 20 seconds without a change.
assert any("nothing happens during B02" in w for w in run(lambda s: s[1].update(elements=[]))[1])
long = copy.deepcopy(VOICE)
long["beats"][1]["duration"], long["total_s"] = 30.0, 39.0
assert any("over 20 s" in w for w in run(voice=long)[1])

# The shipped examples are up to date with their voice file.
errors, warnings = x.check(os.path.join(x.EXAMPLES, "gallery.json"))
assert not errors and not warnings, (errors, warnings)
print("explainer: ok")
