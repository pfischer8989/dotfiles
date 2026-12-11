#!/usr/bin/env python3
"""Where the parts of a master crowd each other, read from its notes: no bounce, and
REAPER can be shut. It can't hear a patch, so it finds what the writing causes.

    unmask_check.py <master.RPP> <out folder> [--primary <drum track>]
        (the primary kit is Oblivion Drums, a track named War Drums or Oblivion..., when
        there is one, else the track named Drums)
    unmask_check.py pick <out folder> 1,3,4      writes unmask.changes.json with those

Writes unmask.md and unmask.json: numbered suggestions, worst first, and what to leave
alone. A picked suggestion becomes a change that apply_changes.py can make, as a new
master. Run it on the newest saved master.
"""

import json
import os
import sys

import apply_changes as ac
import read_master as rm

SLOT = 120  # a thirty-second
LOW = 52  # under E3, about 165 Hz: where the bass and kick live
BUSY_PARTS = 5
MIN_SHARE = 0.25
GUITAR_RANGE = (37, 76)
MOST = 8


def is_drums(track):
    name = track["name"].lower()
    return bool(track.get("kit")) or "drum" in name or "perc" in name


def is_bass(track):
    return "bass" in track["name"].lower()


def is_guide(track):
    """A MIDI guitar guide, by its name or its clips'."""
    names = [i["name"].lower() for i in track["items"] if not i["muted"] and i["notes"]]
    return "guitar" in track["name"].lower() or (bool(names) and all("guitar" in n for n in names))


def played(track, tmap, section):
    end = section["start"] + section["bars"] * section["bar_ticks"]
    out = []
    for item in track["items"]:
        if not item["muted"] and item["notes"]:
            out += [n for n in rm.expand(item, tmap) if section["start"] <= n[0] < end]
    return sorted(out)


def slots(notes):
    out = {}
    for start, pitch, length, _ in notes:
        for s in range(start // SLOT, (start + max(length, 1) - 1) // SLOT + 1):
            out.setdefault(s, set()).add(pitch)
    return out


def crowding(a, b):
    """The share of the time the sparser part sounds that the other is within a fifth of it."""
    sa, sb = slots(a), slots(b)
    if not sa or not sb:
        return 0.0
    close = sum(1 for s in sa.keys() & sb.keys() if any(abs(x - y) <= 7 for x in sa[s] for y in sb[s]))
    return close / min(len(sa), len(sb))


def label(track):
    return track["name"] + (" (guitar guide)" if is_guide(track) and "guitar" not in track["name"].lower() else "")


def span(notes):
    pitches = sorted(n[1] for n in notes)
    return pitches[len(pitches) // 20], pitches[-1 - len(pitches) // 20]


def best_move(notes, others, floor, role_low):
    """The octave shift that crowds the other parts least: (semitones, share), or None."""
    low, high = span(notes)
    now = max(crowding(notes, o) for o in others)
    best = None
    for shift in (12, 24, -12):
        if low + shift < floor or high + shift > 96 or (shift < 0 and role_low):
            continue
        moved = [[n[0], n[1] + shift, n[2], n[3]] for n in notes]
        share = max(crowding(moved, o) for o in others)
        if share < now * 0.6 and (best is None or share < best[1]):
            best = (shift, share)
    return best


def primary_kit(tracks, wanted=None):
    drums = [t for t in tracks if is_drums(t)]
    if wanted:
        for t in drums:
            if t["name"] == wanted:
                return t
        raise SystemExit(f"no drum track called {wanted} (drums: {', '.join(t['name'] for t in drums) or 'none'})")
    # Oblivion Drums leads in CognitionHertz songs, as the part War Drums or by its own name
    oblivion = [t for t in drums if any(k in t["name"].lower() for k in ("oblivion", "war drum"))]
    return oblivion[0] if oblivion else max(drums, key=lambda t: ((t["name"] == "Drums") * 2 + bool(t.get("kit"))), default=None)


def check(project, primary_name=None):
    tmap = rm.time_map(project)
    sections = ac.song_sections(project, tmap)
    # a muted guide still says where the guitar is
    tracks = [t for t in project["tracks"] if (not t["muted"] or is_guide(t))
              and any(not i["muted"] and i["notes"] for i in t["items"])]
    primary = primary_kit(tracks, primary_name)
    recorded = [t["name"] for t in project["tracks"] if t.get("audio")]
    found, notes_on = [], []

    for section in sections:
        name = section["name"]
        heard = {t["name"]: played(t, tmap, section) for t in tracks}
        heard = {k: v for k, v in heard.items() if v}
        by_name = {t["name"]: t for t in tracks}
        pitched = [n for n in heard if not is_drums(by_name[n])]
        kinds = ac.drum_kinds([[s, p, 0, l, v] for s, p, l, v in heard.get(primary["name"], [])],
                              primary.get("kit", "")) if primary else []

        # one kit against the primary
        for n in heard:
            t = by_name[n]
            if not primary or not is_drums(t) or t is primary or not kinds:
                continue
            hits = [h for h in heard[n] if any(abs(at - h[0]) <= ac.SAME_HIT_TICKS for at, _ in kinds)]
            if hits and len(hits) / len(heard[n]) >= MIN_SHARE:
                accents = ac.flavour([[s, p, 0, l, v] for s, p, l, v in heard[n]], kinds)
                known = [h for h in hits if ac.kind_of(h[1], t.get("kit", ""), True)]
                found.append({"section": name, "score": 3 * len(hits) / section["bars"], "kind": "kits",
                              "what": f"{n}: {len(hits)} of its {len(heard[n])} hits land on a {primary['name']} kick or snare",
                              "try": f"{n} plays only its accents here, {len(accents)} of {len(heard[n])} hits, so "
                                     + f"{primary['name']} leads"
                              if accents is not None else f"{n} gives way to {primary['name']}: "
                                     + ("its own kicks and snares there go, " if known else "")
                                     + "those hits get quieter, and the ones in the gaps stay",
                              "change": {"op": "yield", "section": name, "part": n, "to": primary["name"]}})

        # bass against the primary kick
        kicks = [at for at, k in kinds if k == "kick"]
        for n in pitched:
            if is_bass(by_name[n]) and kicks:
                on = sum(1 for x in heard[n] if any(abs(x[0] - k) <= ac.SAME_HIT_TICKS for k in kicks))
                over = sum(1 for k in kicks if any(x[0] < k - ac.SAME_HIT_TICKS and k < x[0] + x[2] for x in heard[n]))
                notes_on.append(f"{name}: {n} starts on a kick {on} times and rings through {over} of {len(kicks)} kicks. "
                                "Locked kick and bass is the style, so leave the notes: Empire Unmask ducks the bass.")

        # everything else in somebody's octave; the bass, the guide and the lead stay put
        for n in pitched:
            t = by_name[n]
            if is_bass(t) or is_guide(t) or "lead" in n.lower() or "drone" in n.lower():
                continue
            crowd = {o: crowding(heard[n], heard[o]) for o in pitched if o != n}
            over = {o: c for o, c in crowd.items() if c >= MIN_SHARE}
            if not over:
                continue
            worst = max(over, key=over.get)
            move = best_move(heard[n], [heard[o] for o in crowd], LOW if is_bass(by_name[worst]) else 40, True)
            found.append({"section": name, "score": over[worst] * section["bars"] / 4, "kind": "range",
                          "what": f"{n} is within a fifth of {label(by_name[worst])} for {over[worst]:.0%} of the time they could share "
                                  + f"({rm.note_name(span(heard[n])[0])}-{rm.note_name(span(heard[n])[1])} against "
                                  + f"{rm.note_name(span(heard[worst])[0])}-{rm.note_name(span(heard[worst])[1])})",
                          "try": (f"move {n} {'up' if move[0] > 0 else 'down'} {abs(move[0]) // 12} octave"
                                  f"{'s' if abs(move[0]) > 12 else ''}: its worst clash drops to {move[1]:.0%}")
                          if move else "no octave fixes it: drop one of the two here, or leave it to EQ",
                          "change": {"op": "move", "section": name, "part": n, "semitones": move[0]} if move else None})

        if len(heard) >= BUSY_PARTS:
            low = [n for n in pitched if span(heard[n])[0] < LOW]
            mid = [n for n in pitched if not is_guide(by_name[n])
                   and sum(GUITAR_RANGE[0] <= x[1] <= GUITAR_RANGE[1] for x in heard[n]) / len(heard[n]) > 0.5]
            per_bar = sum(len(v) for v in heard.values()) / section["bars"]
            notes_on.append(f"{name}: {len(heard)} parts, {per_bar:.0f} notes a bar. In the low end: {', '.join(low) or 'none'}. "
                            f"In the guitar's range: {', '.join(mid) or 'none'}.")

    found.sort(key=lambda f: -f["score"])
    usable = [f for f in found if f["change"]][:MOST]
    for i, f in enumerate(usable, 1):
        f["id"] = i
    return {"schema": "empire.unmask/v1", "primary": primary["name"] if primary else None, "recorded": recorded,
            "suggestions": usable, "unsolved": [f for f in found if not f["change"]][:MOST], "notes": notes_on}


def to_markdown(result, source):
    out = [f"# Unmask check: {source}", "", "From the notes only: it hasn't heard the patches or the recordings.",
           f"Primary kit: {result['primary'] or 'none'}."]
    if result["recorded"]:
        out.append("Recorded, not read: " + ", ".join(dict.fromkeys(result["recorded"])) + ".")
    out += ["", "## Suggestions", ""]
    out += [f"{s['id']}. **{s['section']}**: {s['what']}. Try: {s['try']}." for s in result["suggestions"]] or ["None."]
    if result["unsolved"]:
        out += ["", "## Crowded, with no note change that helps", ""]
        out += [f"- **{s['section']}**: {s['what']}. {s['try'][0].upper() + s['try'][1:]}." for s in result["unsolved"]]
    out += ["", "## By section", ""] + [f"- {n}" for n in result["notes"]]
    return "\n".join(out) + "\n"


def pick(folder, ids):
    with open(os.path.join(folder, "unmask.json")) as f:
        by_id = {s["id"]: s for s in json.load(f)["suggestions"]}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise SystemExit(f"no suggestion {', '.join(map(str, missing))}")
    path = os.path.join(folder, "unmask.changes.json")
    # kits last: yield has to see the notes as the other changes leave them
    changes = sorted((by_id[i]["change"] for i in dict.fromkeys(ids)), key=lambda c: c["op"] == "yield")
    with open(path, "w") as f:
        json.dump({"schema": "empire.changes/v1", "changes": changes}, f, indent=1)
    return path


def main():
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "pick":
        print(pick(args[1], [int(x) for x in args[2].split(",")]))
        return
    if len(args) not in (2, 4) or (len(args) == 4 and args[2] != "--primary"):
        raise SystemExit(__doc__)
    result = check(rm.parse_project(args[0]), args[3] if len(args) == 4 else None)
    with open(os.path.join(args[1], "unmask.json"), "w") as f:
        json.dump(result, f, indent=1)
    text = to_markdown(result, os.path.basename(args[0]))
    with open(os.path.join(args[1], "unmask.md"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
