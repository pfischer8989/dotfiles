#!/usr/bin/env python3
"""python3 empire_sketch/test_promo_clips.py"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import promo_clips as pc

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


# A 120 s song, quiet except two loud stretches: 30-45 s (louder) and 80-95 s.
curve = [(i / 10, -10.0 if 30 <= i / 10 < 45 else -12.0 if 80 <= i / 10 < 95 else -30.0) for i in range(1200)]
check("loudest first stretch", [round(s) for s, _ in pc.best_windows(curve, 15, 1, 120)], [30])
check("two stretches, in song order", [round(s) for s, _ in pc.best_windows(curve, 15, 2, 120)], [30, 80])
check("windows never overlap", all(abs(a - b) >= 15 for (a, _), (b, _) in
                                   zip(pc.best_windows(curve, 15, 3, 120), pc.best_windows(curve, 15, 3, 120)[1:])),
      True)
check("song shorter than a clip starts at 0", [s for s, _ in pc.best_windows(curve[:100], 30, 2, 10)], [0.0])
check("slug", pc.slug("Just For Fun!"), "just-for-fun")
graph = pc.filter_graph((1080, 1920), 15)
check("graph crops to the size", "crop=1080:1920" in graph, True)
check("graph fades out at the end", "afade=t=out:st=14.0" in graph, True)

if failed:
    print("\n".join("FAIL " + f for f in failed))
    sys.exit(1)
print("ok")
