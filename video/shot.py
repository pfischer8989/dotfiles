#!/usr/bin/env python3
"""Makes the shots for a music video, one shot per call, in a video folder.

    shot.py keyframe --dir V --shot 3 --prompt "..." [--seed 7] [--aspect 16:9]
                     [--engine flux3|mflux] [--heartbeat ...] [--max-wait 540]
    shot.py clip     --dir V --shot 3 --prompt "..." [--image V/keyframes/shot-03.png]
                     [--seconds 5] [--quality standard] [--seed 7] [--redo]
                     [--heartbeat RUN_DIR/heartbeat.log] [--max-wait 540]
    shot.py cloud    --dir V --shot 3 --prompt "..." --cap 5 [--image ...] [--seconds 5]
                     [--provider xai|openrouter] [--model ...] [--resolution 720p]
                     [--heartbeat ...] [--max-wait 540]
    shot.py status   --dir V

V is the run's video folder (~/.empire/video/<topic>). Keyframes go to V/keyframes/,
clips to V/clips/shot-NN.mp4 (cloud: shot-NN-cloud.mp4); each shot's record (engine,
prompt, seed, job, render seconds, cost) is V/clips/shot-NN.json, and every cloud call
is in V/cloud-ledger.json, which is checked against --cap before any call.

keyframe: FLUX 3 Klein (distilled, 8-bit) in Phosphene, which must be open; commercial
use is allowed under the FLUX Kommunity licence while revenue is under USD 5M. About
1-2 minutes, resumable like a clip. --engine mflux uses FLUX.2 klein 4B (Apache-2.0)
with mflux instead, without Phosphene. Never the FLUX.2 9B (non-commercial).
clip: Phosphene (LTX-2.5), which must be open on this Mac. The prompt gets "no music,
no speech" at the end. A call waits at most --max-wait seconds, writing a heartbeat line
every 30 s; if the clip isn't done by then it exits 75 and the render keeps going in
Phosphene: run the same command again to keep waiting (it won't queue a second render).
cloud: Grok Imagine through the xAI API (key in ~/.empire/xai.env as XAI_API_KEY=...).
It refuses if the run's cloud total plus this clip's price would pass --cap.
cloud --provider openrouter: any video model on OpenRouter (key in ~/.empire/openrouter.env
as OPENROUTER_API_KEY=...), alibaba/wan-3.0 by default. It reads the model's durations,
resolutions and prices from OpenRouter first, sends the shortest duration at least as long
as the shot, an explicit resolution (720p or lower) and aspect ratio, and no generated
audio; prices the clip from the model's SKUs and refuses past --cap (the same ledger as
Grok Imagine); then replaces the estimate with the job's actual usage.cost. Resumable
like a clip (exit 75). Never a Hailuo model.
"""

import argparse
import base64
import datetime as dt
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

STILL_RUNNING = 75
SUFFIX = "no music, no speech"
MFLUX = os.path.expanduser("~/.local/bin/mflux-generate-flux2")
FLUX3 = "flux3_distilled_q8"  # FLUX 3 Klein, distilled, 8-bit (FLUX Kommunity licence)
GROK_PRICE = {"grok-imagine-video-1.5": 0.080, "grok-imagine-video-1.5-lite": 0.020, "grok-imagine-video": 0.050}
XAI = "https://api.x.ai/v1"


def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, doc):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1)
    os.replace(tmp, path)


def beat(args, text):
    line = f"{now()}  shot {args.shot:02d}  {text}"
    print(line, flush=True)
    if args.heartbeat:
        with open(os.path.expanduser(args.heartbeat), "a") as f:
            f.write(line + "\n")


def with_suffix(prompt):
    return prompt if SUFFIX in prompt.lower() else prompt.rstrip(" .") + ". " + SUFFIX


def record_path(args):
    return os.path.join(args.dir, "clips", f"shot-{args.shot:02d}.json")


# ---------- Phosphene ----------

def phosphene():
    """The Phosphene client from the running app's own agents folder."""
    sys.dont_write_bytecode = True  # never write into the app's verified code folder
    roots = sorted(glob.glob(os.path.expanduser("~/Library/Application Support/Phosphene/app/*/agents")),
                   key=os.path.getmtime, reverse=True)
    roots += glob.glob(os.path.expanduser("~/pinokio/api/phosphene*/app/agents"))
    for root in roots:
        if os.path.exists(os.path.join(root, "phosphene_client.py")):
            sys.path.insert(0, root)
            import phosphene_client  # noqa: E402
            try:
                return phosphene_client.Phosphene(), phosphene_client
            except phosphene_client.NotRunning as e:
                raise SystemExit(f"Phosphene isn't running: open the Phosphene app on Romulus. ({e})")
    raise SystemExit("Phosphene isn't installed on this Mac (no agents folder under "
                     "~/Library/Application Support/Phosphene/app/).")


def live_job(ph, rec, redo):
    """The record's Phosphene job if it is still queued or running (so a rerun waits on it)."""
    job = rec.get("job") if rec.get("status") in ("queued", "running") and not redo else None
    return job if job and ph.job(job) is not None else None


def wait_job(ph, job, args, rec, rec_path):
    """Wait on a Phosphene job with heartbeat lines. Returns (exit code or None when done, row)."""
    deadline = time.time() + args.max_wait
    last = 0.0
    while True:
        row = ph.job(job) or {}
        st = row.get("status")
        if st in ("done", "failed", "error", "cancelled", "stopped"):
            break
        if time.time() - last >= 30:
            prog = row.get("progress") or {}
            beat(args, f"{st or 'waiting'} {prog.get('pct', '')}% {prog.get('phase_label', '')}".rstrip())
            last = time.time()
            rec["status"] = st or rec["status"]
            save(rec_path, rec)
        if time.time() > deadline:
            beat(args, "still rendering; run the same command again to keep waiting")
            return STILL_RUNNING, row
        time.sleep(5)
    if st != "done":
        rec.update(status="failed", error=row.get("error"))
        save(rec_path, rec)
        beat(args, f"failed: {row.get('error')}")
        return 1, row
    return None, row


def fetch_one(ph, job, args, final, exts):
    tmp = os.path.join(os.path.dirname(final), f".fetch-{args.shot:02d}")
    files = [f for f in ph.fetch(job, tmp) if f.lower().endswith(exts)]
    if not files:
        raise SystemExit(f"job {job} finished without a {'/'.join(exts)} file")
    shutil.move(sorted(files)[0], final)
    shutil.rmtree(tmp, ignore_errors=True)


# ---------- keyframes (FLUX 3 Klein in Phosphene; FLUX.2 klein 4B with mflux) ----------

def cmd_keyframe(args):
    out_dir = os.path.join(args.dir, "keyframes")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"shot-{args.shot:02d}.png")
    rec_path = os.path.join(out_dir, f"shot-{args.shot:02d}.json")
    rec = load(rec_path, {})
    if os.path.exists(path) and not args.redo:
        print(f"exists: {path} (--redo to make it again)")
        return 0
    if args.engine == "mflux":
        return keyframe_mflux(args, path, rec_path)
    ph, _ = phosphene()
    job = live_job(ph, rec, args.redo)
    if not job:
        if os.path.exists(path):
            os.replace(path, path.replace(".png", f"-{int(time.time())}.png"))
        seed = args.seed if args.seed is not None else int.from_bytes(os.urandom(3), "big")
        doc = ph.image(args.prompt, n=1, aspect=args.aspect, engine=FLUX3, seed=seed,
                       label=f"keyframe {args.shot:02d}")
        job = doc["id"]
        rec = {"shot": args.shot, "file": path, "model": "FLUX 3 Klein (Phosphene, " + FLUX3 + ")",
               "job": job, "prompt": args.prompt, "seed": seed, "aspect": args.aspect,
               "queued_at": now(), "status": "queued"}
        save(rec_path, rec)
        beat(args, f"keyframe queued {job}")
    code, row = wait_job(ph, job, args, rec, rec_path)
    if code is not None:
        return code
    fetch_one(ph, job, args, path, (".png", ".jpg", ".jpeg", ".webp"))
    rec.update(status="done", seconds=row.get("elapsed_sec"), finished_at=now())
    save(rec_path, rec)
    beat(args, f"keyframe {path}  seed {rec['seed']}  {row.get('elapsed_sec')} s")
    return 0


def keyframe_mflux(args, path, rec_path):
    if os.path.exists(path):
        os.replace(path, path.replace(".png", f"-{int(time.time())}.png"))
    w, h = (int(v) for v in args.size.split("x"))
    seed = args.seed if args.seed is not None else int.from_bytes(os.urandom(3), "big")
    t0 = time.time()
    run = subprocess.run([MFLUX, "--model", "flux2-klein-4b", "--prompt", args.prompt, "--steps", "4",
                          "--seed", str(seed), "--width", str(w), "--height", str(h), "--output", path],
                         capture_output=True, text=True)
    if run.returncode != 0 or not os.path.exists(path):
        raise SystemExit(f"keyframe failed: {(run.stderr or run.stdout).strip()[-500:]}")
    save(rec_path, {"shot": args.shot, "file": path, "model": "FLUX.2 klein 4B (mflux)", "prompt": args.prompt,
                    "seed": seed, "size": args.size, "status": "done", "seconds": round(time.time() - t0, 1)})
    print(f"keyframe {path}  seed {seed}  {time.time() - t0:.0f} s")
    return 0


# ---------- clips (Phosphene, LTX-2.5) ----------

def cmd_clip(args):
    rec_path = record_path(args)
    os.makedirs(os.path.dirname(rec_path), exist_ok=True)
    rec = load(rec_path, {})
    final = os.path.join(args.dir, "clips", f"shot-{args.shot:02d}.mp4")
    prompt = with_suffix(args.prompt)
    if rec.get("status") == "done" and os.path.exists(final) and not args.redo:
        print(f"done already: {final} (--redo to render it again)")
        return 0
    ph, _ = phosphene()
    job = live_job(ph, rec, args.redo)
    if not job:
        if os.path.exists(final):
            os.replace(final, final.replace(".mp4", f"-{int(time.time())}.mp4"))
        seed = args.seed if args.seed is not None else int.from_bytes(os.urandom(3), "big")
        doc = ph.video(prompt, image=os.path.abspath(args.image) if args.image else None,
                       quality=args.quality, seconds=args.seconds, seed=seed, label=f"shot {args.shot:02d}")
        job = doc["id"]
        rec = {"shot": args.shot, "engine": "local", "model": "LTX-2.5 (Phosphene)", "job": job, "prompt": prompt,
               "image": args.image, "seconds": args.seconds, "quality": args.quality, "seed": seed,
               "queued_at": now(), "status": "queued", "cost": 0}
        save(rec_path, rec)
        beat(args, f"queued {job}")
    code, row = wait_job(ph, job, args, rec, rec_path)
    if code is not None:
        return code
    fetch_one(ph, job, args, final, (".mp4", ".mov"))
    params = row.get("params") or {}
    rec.update(status="done", file=final, render_seconds=row.get("elapsed_sec"),
               seed=params.get("seed", rec.get("seed")), finished_at=now())
    save(rec_path, rec)
    beat(args, f"done {final} in {row.get('elapsed_sec')} s")
    return 0


# ---------- cloud (Grok Imagine), capped ----------

def xai_key():
    path = os.path.expanduser("~/.empire/xai.env")
    for line in open(path) if os.path.exists(path) else []:
        if line.strip().startswith("XAI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"\'')
    if os.environ.get("XAI_API_KEY"):
        return os.environ["XAI_API_KEY"]
    raise SystemExit("no xAI key: put XAI_API_KEY=... in ~/.empire/xai.env (mode 600)")


def xai(method, path, key, body=None):
    req = urllib.request.Request(XAI + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def cmd_cloud(args):
    if args.provider == "openrouter":
        args.model = args.model or "alibaba/wan-3.0"
        return cmd_openrouter(args)
    args.model = args.model or "grok-imagine-video-1.5-lite"
    if args.model not in GROK_PRICE:
        raise SystemExit(f"unknown model {args.model}; one of {', '.join(GROK_PRICE)}")
    ledger_path = os.path.join(args.dir, "cloud-ledger.json")
    ledger = load(ledger_path, {"calls": [], "total": 0.0})
    rec_path = os.path.join(args.dir, "clips", f"shot-{args.shot:02d}-cloud.json")
    os.makedirs(os.path.dirname(rec_path), exist_ok=True)
    rec = load(rec_path, {})
    rid = rec.get("request_id") if rec.get("status") == "pending" else None
    if not rid:
        cost = round(GROK_PRICE[args.model] * args.seconds, 3)
        total = round(sum(c["cost"] for c in ledger["calls"]), 3)
        if total + cost > args.cap + 1e-9:
            print(f"REFUSED: this clip costs ${cost:.2f}; the run has spent ${total:.2f} of its ${args.cap:.2f} cap")
            return 2
        key = xai_key()
        body = {"model": args.model, "prompt": with_suffix(args.prompt), "duration": int(args.seconds),
                "aspect_ratio": args.aspect, "resolution": args.resolution, "generate_audio": False}
        if args.image:
            with open(args.image, "rb") as f:
                kind = "png" if args.image.lower().endswith(".png") else "jpeg"
                body["image"] = {"url": f"data:image/{kind};base64," + base64.b64encode(f.read()).decode()}
        rid = xai("POST", "/videos/generations", key, body)["request_id"]
        # Billed once it's sent, so it goes in the ledger now, whatever happens next.
        ledger["calls"].append({"shot": args.shot, "request_id": rid, "model": args.model,
                                "seconds": args.seconds, "cost": cost, "at": now()})
        ledger["total"] = round(total + cost, 3)
        save(ledger_path, ledger)
        rec = {"shot": args.shot, "engine": "cloud", "model": args.model, "request_id": rid,
               "prompt": body["prompt"], "image": args.image, "seconds": args.seconds, "cost": cost,
               "status": "pending", "queued_at": now()}
        save(rec_path, rec)
        beat(args, f"sent to {args.model}: ${cost:.2f}, run total ${ledger['total']:.2f} of ${args.cap:.2f}")
    else:
        key = xai_key()
    deadline, last = time.time() + args.max_wait, 0.0
    while True:
        doc = xai("GET", f"/videos/{rid}", key)
        st = doc.get("status")
        if st in ("done", "failed"):
            break
        if time.time() - last >= 30:
            beat(args, f"cloud {st}")
            last = time.time()
        if time.time() > deadline:
            beat(args, "still rendering; run the same command again to keep waiting")
            return STILL_RUNNING
        time.sleep(5)
    if st != "done":
        rec.update(status="failed", error=doc.get("error"))
        save(rec_path, rec)
        beat(args, f"cloud failed: {doc.get('error')}")
        return 1
    final = os.path.join(args.dir, "clips", f"shot-{args.shot:02d}-cloud.mp4")
    if os.path.exists(final):
        os.replace(final, final.replace(".mp4", f"-{int(time.time())}.mp4"))
    urllib.request.urlretrieve(doc["video"]["url"], final)
    rec.update(status="done", file=final, finished_at=now())
    save(rec_path, rec)
    beat(args, f"done {final}")
    return 0


# ---------- cloud (OpenRouter), capped ----------

OPENROUTER = "https://openrouter.ai/api/v1"
OR_JOB_URL = re.compile(r"^https://((eu|us)\.)?openrouter\.ai/api/v1/videos/")
OR_MAX_RES = ("360p", "480p", "720p")  # the workflow's rule: 720p or lower, never a pricier default
OR_BANNED = ("minimax/hailuo",)  # Hailuo's licence bars showing its output in the US, UK, EU and Korea
OR_FPS = 24  # token-priced models (Seedance) bill width x height x fps x seconds / 1024 tokens


def openrouter_key():
    path = os.path.expanduser("~/.empire/openrouter.env")
    for line in open(path) if os.path.exists(path) else []:
        if line.strip().startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"\'')
    if os.environ.get("OPENROUTER_API_KEY"):
        return os.environ["OPENROUTER_API_KEY"]
    raise SystemExit("no OpenRouter key: put OPENROUTER_API_KEY=... in ~/.empire/openrouter.env (mode 600)")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None  # a redirect would carry the key to another host; the docs say none is expected


def or_request(method, url, key=None, body=None, raw=False):
    """One OpenRouter call; the key only ever goes to an OpenRouter video URL."""
    if key and not (url == OPENROUTER + "/videos" or OR_JOB_URL.match(url)):
        raise SystemExit(f"refusing to send the OpenRouter key to {url}")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(url, method=method, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=120) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"OpenRouter {method} {url.split('?')[0]}: HTTP {e.code} {e.read()[:500].decode(errors='replace')}")
    return data if raw else json.loads(data)


def or_model(model_id):
    if model_id.startswith(OR_BANNED):
        raise SystemExit(f"{model_id}: Hailuo is never used (its licence bars showing its output)")
    models = or_request("GET", OPENROUTER + "/videos/models")
    models = models.get("data", models) if isinstance(models, dict) else models
    for m in models:
        if m.get("id") == model_id:
            return m
    near = [m["id"] for m in models if model_id.split("/")[-1].split("-")[0] in m.get("id", "")]
    raise SystemExit(f"OpenRouter has no video model {model_id}" + (f"; did you mean {', '.join(near)}?" if near else ""))


def or_size(resolution, aspect):
    short = int(resolution.rstrip("p"))
    w, h = (int(x) for x in aspect.split(":"))
    long = round(short * max(w, h) / min(w, h))
    return (long, short) if w >= h else (short, long)


def or_price(model, seconds, resolution, aspect, audio):
    """Dollars for one clip from the model's pricing_skus, or None if no SKU fits."""
    skus = {k: float(v) for k, v in (model.get("pricing_skus") or {}).items() if v not in (None, "")}
    sound = ["with_audio"] if audio else ["without_audio", "with_audio"]

    def first(names):
        for n in names:
            if n in skus:
                return skus[n]
        return None

    per_s = first([f"duration_seconds_{s}_{resolution}" for s in sound] + [f"duration_seconds_{s}" for s in sound]
                  + [f"duration_seconds_{resolution}", "duration_seconds",
                     f"video_output_seconds_{resolution}", "video_output_seconds"])
    if per_s is None:
        cents = first([f"cents_per_video_output_second_{resolution}", f"cents_per_second_output_high_{resolution}",
                       f"cents_per_second_output_{resolution}", f"cents_per_second_output_low_{resolution}"])
        per_s = cents / 100 if cents is not None else None
    if per_s is not None:
        return round(per_s * seconds, 3)
    per_token = first([f"video_tokens_{s}" for s in sound])
    if per_token is not None:
        w, h = or_size(resolution, aspect)
        return round(per_token * w * h * OR_FPS * seconds / 1024, 3)
    return None


def or_duration(model, seconds):
    allowed = sorted(d for d in (model.get("supported_durations") or []) if d > 0)
    if not allowed:
        return int(math.ceil(seconds))
    for d in allowed:
        if d >= seconds - 1e-9:
            return d
    raise SystemExit(f"{model['id']} makes at most {allowed[-1]} s; this shot needs {seconds:g} s")


def or_settle(ledger, job_id, cost):
    for c in ledger["calls"]:
        if c.get("job_id") == job_id:
            c.update(cost=round(cost, 4), actual=True)
    ledger["total"] = round(sum(c["cost"] for c in ledger["calls"]), 4)


def cmd_openrouter(args):
    if args.resolution not in OR_MAX_RES:
        raise SystemExit(f"resolution {args.resolution}: the workflow sends 720p or lower ({', '.join(OR_MAX_RES)})")
    ledger_path = os.path.join(args.dir, "cloud-ledger.json")
    ledger = load(ledger_path, {"calls": [], "total": 0.0})
    rec_path = os.path.join(args.dir, "clips", f"shot-{args.shot:02d}-cloud.json")
    os.makedirs(os.path.dirname(rec_path), exist_ok=True)
    rec = load(rec_path, {})
    pending = rec.get("engine") == "openrouter" and rec.get("status") == "pending" and not args.redo
    key = openrouter_key()
    if not pending:
        model = or_model(args.model)
        aspects = model.get("supported_aspect_ratios")
        if aspects and args.aspect not in aspects:
            raise SystemExit(f"{args.model} has no {args.aspect}; it offers {', '.join(aspects)}")
        if args.resolution not in (model.get("supported_resolutions") or [args.resolution]):
            raise SystemExit(f"{args.model} has no {args.resolution}; it offers {', '.join(model['supported_resolutions'])}")
        if args.image and "first_frame" not in (model.get("supported_frame_images") or []):
            raise SystemExit(f"{args.model} takes no first-frame image; drop --image or pick another model")
        duration = or_duration(model, args.seconds)
        audio = bool(model.get("generate_audio"))  # True means the request may set it, so we turn it off
        cost = or_price(model, duration, args.resolution, args.aspect, audio=False)
        if cost is None:
            raise SystemExit(f"can't price {args.model} from its pricing_skus "
                             f"({', '.join(model.get('pricing_skus') or {}) or 'none'}), so it isn't sent")
        total = round(sum(c["cost"] for c in ledger["calls"]), 4)
        if total + cost > args.cap + 1e-9:
            print(f"REFUSED: this clip costs about ${cost:.2f}; the run has spent ${total:.2f} of its ${args.cap:.2f} cap")
            return 2
        body = {"model": args.model, "prompt": with_suffix(args.prompt), "duration": duration,
                "resolution": args.resolution, "aspect_ratio": args.aspect}
        if audio:
            body["generate_audio"] = False
        if args.seed is not None and model.get("seed"):
            body["seed"] = args.seed
        if args.image:
            with open(args.image, "rb") as f:
                kind = "png" if args.image.lower().endswith(".png") else "jpeg"
                url = f"data:image/{kind};base64," + base64.b64encode(f.read()).decode()
            body["frame_images"] = [{"type": "image_url", "image_url": {"url": url}, "frame_type": "first_frame"}]
        doc = or_request("POST", OPENROUTER + "/videos", key, body)
        job, poll = doc["id"], doc["polling_url"]
        # Billed once it's accepted, so it goes in the ledger now at the estimate; the actual cost replaces it.
        ledger["calls"].append({"shot": args.shot, "provider": "openrouter", "job_id": job, "model": args.model,
                                "resolution": args.resolution, "seconds": duration, "estimate": cost,
                                "cost": cost, "actual": False, "at": now()})
        ledger["total"] = round(total + cost, 4)
        save(ledger_path, ledger)
        rec = {"shot": args.shot, "engine": "openrouter", "model": args.model, "job_id": job, "polling_url": poll,
               "prompt": body["prompt"], "image": args.image, "seconds": args.seconds, "duration_sent": duration,
               "resolution": args.resolution, "aspect_ratio": args.aspect, "seed": body.get("seed"),
               "estimate": cost, "cost": cost, "cost_is_estimate": True, "status": "pending", "queued_at": now()}
        save(rec_path, rec)
        beat(args, f"sent to {args.model} ({duration} s, {args.resolution}): about ${cost:.2f}, "
                   f"run total ${ledger['total']:.2f} of ${args.cap:.2f}")
    deadline, last = time.time() + args.max_wait, 0.0
    while True:
        doc = or_request("GET", rec["polling_url"], key)
        st = doc.get("status")
        if st in ("completed", "failed", "cancelled", "expired"):
            break
        if time.time() - last >= 30:
            beat(args, f"cloud {st}")
            last = time.time()
        if time.time() > deadline:
            beat(args, "still rendering; run the same command again to keep waiting")
            return STILL_RUNNING
        time.sleep(10)
    actual = (doc.get("usage") or {}).get("cost")
    if actual is not None:
        or_settle(ledger, rec["job_id"], float(actual))
        save(ledger_path, ledger)
        rec.update(cost=round(float(actual), 4), cost_is_estimate=False)
    if st != "completed":
        rec.update(status="failed", error=doc.get("error") or st)
        save(rec_path, rec)
        beat(args, f"cloud {st}: {doc.get('error')}")
        return 1
    final = os.path.join(args.dir, "clips", f"shot-{args.shot:02d}-cloud.mp4")
    data = or_request("GET", doc["unsigned_urls"][0], key, raw=True)
    if os.path.exists(final):
        os.replace(final, final.replace(".mp4", f"-{int(time.time())}.mp4"))
    with open(final + ".tmp", "wb") as f:
        f.write(data)
    os.replace(final + ".tmp", final)
    rec.update(status="done", file=final, finished_at=now())
    save(rec_path, rec)
    beat(args, f"done {final} (${rec['cost']:.2f}{', estimate' if rec['cost_is_estimate'] else ''}; "
               f"run total ${ledger['total']:.2f})")
    return 0


# ---------- status ----------

def cmd_status(args):
    recs = sorted(glob.glob(os.path.join(args.dir, "clips", "shot-*.json")))
    ledger = load(os.path.join(args.dir, "cloud-ledger.json"), {"total": 0.0})
    print(f"{'shot':>4}  {'engine':10}  {'status':8}  {'secs':>5}  {'render':>7}  {'cost':>6}  file")
    for p in recs:
        r = load(p, {})
        print(f"{r.get('shot', 0):>4}  {r.get('engine', ''):10}  {r.get('status', ''):8}  {r.get('seconds') or '':>5}  "
              f"{r.get('render_seconds') or '':>7}  {r.get('cost', 0):>6.2f}  {os.path.basename(r.get('file') or '')}")
    print(f"cloud total for the run: ${ledger.get('total', 0):.2f}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("keyframe", "clip", "cloud", "status"):
        s = sub.add_parser(name)
        s.add_argument("--dir", required=True, help="the run's video folder, ~/.empire/video/<topic>")
        if name == "status":
            continue
        s.add_argument("--shot", type=int, required=True)
        s.add_argument("--prompt", required=True)
        s.add_argument("--seed", type=int)
        s.add_argument("--redo", action="store_true")
        s.add_argument("--heartbeat", help="a file in your run folder to append progress lines to")
        s.add_argument("--max-wait", type=float, default=540)
        if name == "keyframe":
            s.add_argument("--engine", choices=["flux3", "mflux"], default="flux3",
                           help="flux3: FLUX 3 Klein in Phosphene (default); mflux: FLUX.2 klein 4B")
            s.add_argument("--aspect", default="16:9", help="flux3 only")
            s.add_argument("--size", default="1280x720", help="mflux only")
        else:
            s.add_argument("--image")
            s.add_argument("--seconds", type=float, default=5)
        if name == "clip":
            s.add_argument("--quality", default="standard")
        if name == "cloud":
            s.add_argument("--cap", type=float, required=True, help="the run's cloud cap in dollars, from the note")
            s.add_argument("--provider", choices=["xai", "openrouter"], default="xai",
                           help="xai: Grok Imagine direct (default); openrouter: any OpenRouter video model")
            s.add_argument("--model", help="xai: grok-imagine-video-1.5-lite (default); "
                                           "openrouter: a model id, alibaba/wan-3.0 by default")
            s.add_argument("--aspect", default="16:9")
            s.add_argument("--resolution", default="720p")
    args = p.parse_args(argv)
    args.dir = os.path.abspath(os.path.expanduser(args.dir))
    return {"keyframe": cmd_keyframe, "clip": cmd_clip, "cloud": cmd_cloud, "status": cmd_status}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
