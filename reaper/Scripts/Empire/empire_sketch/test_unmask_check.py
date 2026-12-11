#!/usr/bin/env python3
"""python3 empire_sketch/test_unmask_check.py"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_changes as ac
import unmask_check as u

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


def track(name, notes, kit="", clip="Hook", muted=False):
    return {"name": name, "kit": kit, "muted": muted, "audio": False, "items": [
        {"position": 0.0, "length": 8.0, "muted": False, "loop": True, "offset": 0.0, "name": clip,
         "notes": notes, "source_ticks": 3840, "ppq": 960}]}


def project(*tracks):  # 4 bars of 4/4 at 120
    return {"tempo": 120.0, "time_signature": [4, 4], "state": {}, "tempo_map": [],
            "markers": [{"name": "Hook", "time": 0.0}, {"name": "End", "time": 8.0}], "tracks": list(tracks)}


DRUMS = track("Drums", [[0, 36, 60, 110], [960, 38, 60, 110], [1920, 36, 60, 110]], "Superior Drummer Kit")
WAR = track("War Drums", [[0, 37, 60, 100], [480, 41, 60, 100], [1440, 41, 60, 100]])
PAD = track("Pad", [[0, 50, 3840, 70]])
KEYS = track("Orchestra", [[0, 52, 3840, 70]])
BASS = track("Bass", [[0, 37, 900, 100]])

r = u.check(project(DRUMS, WAR, BASS))
check("oblivion's war drums lead", r["primary"], "War Drums")
r = u.check(project(DRUMS, WAR, BASS), "Drums")
check("drums give way", [s["change"] for s in r["suggestions"]],
      [{"op": "yield", "section": "Hook", "part": "War Drums", "to": "Drums"}])
check("bass on the kick is noted, not changed", any("Bass starts on a kick 4 times" in n for n in r["notes"]), True)
check("another primary", u.check(project(DRUMS, WAR), "Drums")["primary"], "Drums")

r = u.check(project(PAD, KEYS))
check("two parts in one octave", {s["change"]["op"] for s in r["suggestions"]}, {"move"})
check("the move helps", u.crowding([[0, 64, 3840, 70]], [[0, 50, 3840, 70]]), 0.0)
check("apart is fine", u.check(project(PAD, track("Strings", [[0, 74, 3840, 70]])))["suggestions"], [])

guide = track("Arp", [[0, 45, 3840, 100]], clip="Hook Guitar A", muted=True)
r = u.check(project(guide, KEYS))
check("a muted guide still holds the guitar's place", r["suggestions"][0]["what"].startswith("Orchestra is within a fifth of Arp (guitar guide)"), True)

p = project(DRUMS, WAR, PAD, KEYS)
r = u.check(p)
with tempfile.TemporaryDirectory() as folder:
    with open(os.path.join(folder, "unmask.json"), "w") as f:
        json.dump(r, f)
    with open(u.pick(folder, [s["id"] for s in r["suggestions"]])) as f:
        changes = json.load(f)
check("picks are changes apply_changes takes", changes["schema"], "empire.changes/v1")
check("and makes", len(ac.make_plan(p, {"loop_bars": 1, "clips": []}, changes["changes"])) > 0, True)

if failed:
    print("\n".join(failed))
    sys.exit(1)
print("ok")
