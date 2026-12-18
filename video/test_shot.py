"""Tests for shot.py's OpenRouter route, with OpenRouter faked. Run: python3 test_shot.py"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shot  # noqa: E402

WAN = {"id": "alibaba/wan-3.0", "supported_durations": list(range(2, 31)), "supported_resolutions": ["480p", "720p", "1080p"],
       "supported_aspect_ratios": ["16:9", "9:16"], "supported_frame_images": ["first_frame", "last_frame"],
       "generate_audio": True, "seed": True, "pricing_skus": {"duration_seconds_720p": "0.1"}}
VEO = {"id": "google/veo-3.1-lite", "supported_durations": [8, 4, 6], "supported_resolutions": ["720p", "1080p"],
       "supported_aspect_ratios": ["16:9", "9:16"],
       "supported_frame_images": ["first_frame"], "generate_audio": True,
       "pricing_skus": {"duration_seconds_with_audio_720p": "0.05", "duration_seconds_without_audio_720p": "0.03"}}
SEEDANCE = {"id": "bytedance/seedance-2.5", "supported_durations": [-1] + list(range(4, 31)),
            "supported_resolutions": ["480p", "720p"], "generate_audio": True,
            "pricing_skus": {"video_tokens_without_audio": "0.0000107"}}
RUNWAY = {"id": "runway/gen-4.5", "supported_durations": [5], "supported_resolutions": ["720p"], "pricing_skus": {}}
MODELS = {"data": [WAN, VEO, SEEDANCE, RUNWAY]}


class FakeOpenRouter:
    def __init__(self, polls=("in_progress", "completed"), cost=0.42):
        self.calls, self.polls, self.cost = [], list(polls), cost

    def __call__(self, method, url, key=None, body=None, raw=False):
        self.calls.append((method, url, key, body))
        if url.endswith("/videos/models"):
            assert key is None, "the model list needs no key"
            return MODELS
        if method == "POST":
            return {"id": "job1", "polling_url": "https://openrouter.ai/api/v1/videos/job1", "status": "pending"}
        if raw:
            return b"MP4DATA"
        st = self.polls.pop(0) if self.polls else "completed"
        doc = {"id": "job1", "status": st}
        if st == "completed":
            doc.update(unsigned_urls=["https://openrouter.ai/api/v1/videos/job1/content?index=0"],
                       usage={"cost": self.cost})
        return doc


class Args:
    def __init__(self, d, **kw):
        self.dir, self.shot, self.prompt, self.seed, self.redo = d, 3, "A dark tower in fog.", None, False
        self.heartbeat, self.max_wait, self.image, self.seconds = None, 540, None, 5
        self.cap, self.provider, self.model, self.aspect, self.resolution = 5.0, "openrouter", None, "16:9", "720p"
        self.__dict__.update(kw)


class OpenRouterTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.environ["OPENROUTER_API_KEY"] = "sk-test"
        self.home = os.environ.get("HOME")
        os.environ["HOME"] = self.d  # so no real ~/.empire/openrouter.env is read
        shot.time.sleep = lambda s: None

    def tearDown(self):
        os.environ["HOME"] = self.home

    def run_cloud(self, fake, **kw):
        shot.or_request = fake
        return shot.cmd_cloud(Args(self.d, **kw))

    def ledger(self):
        return shot.load(os.path.join(self.d, "cloud-ledger.json"), None)

    def test_prices_match_the_workflow_menu(self):
        self.assertEqual(shot.or_price(WAN, 5, "720p", "16:9", audio=False), 0.5)
        self.assertEqual(shot.or_price(VEO, 6, "720p", "16:9", audio=False), 0.18)  # the silent SKU
        self.assertEqual(shot.or_price(SEEDANCE, 5, "720p", "16:9", audio=False), 1.156)  # 1280x720x24x5/1024 tokens
        self.assertIsNone(shot.or_price(RUNWAY, 5, "720p", "16:9", audio=False))

    def test_duration_is_the_shortest_supported_at_least_the_shot(self):
        self.assertEqual(shot.or_duration(VEO, 5), 6)
        self.assertEqual(shot.or_duration(WAN, 4.2), 5)
        self.assertEqual(shot.or_duration(SEEDANCE, 3), 4)  # -1 isn't a length
        with self.assertRaises(SystemExit):
            shot.or_duration(VEO, 9)

    def test_sends_explicit_settings_and_settles_the_actual_cost(self):
        fake = FakeOpenRouter()
        self.assertEqual(self.run_cloud(fake), 0)
        body = [c[3] for c in fake.calls if c[0] == "POST"][0]
        self.assertEqual((body["model"], body["duration"], body["resolution"], body["aspect_ratio"]),
                         ("alibaba/wan-3.0", 5, "720p", "16:9"))
        self.assertIs(body["generate_audio"], False)
        self.assertTrue(body["prompt"].endswith("no music, no speech"))
        led = self.ledger()
        self.assertEqual((led["total"], led["calls"][0]["estimate"], led["calls"][0]["actual"]), (0.42, 0.5, True))
        rec = shot.load(os.path.join(self.d, "clips", "shot-03-cloud.json"), None)
        self.assertEqual((rec["engine"], rec["status"], rec["cost"], rec["cost_is_estimate"]), ("openrouter", "done", 0.42, False))
        self.assertEqual(open(os.path.join(self.d, "clips", "shot-03-cloud.mp4"), "rb").read(), b"MP4DATA")

    def test_refuses_past_the_cap_counting_grok_calls(self):
        os.makedirs(self.d, exist_ok=True)
        shot.save(os.path.join(self.d, "cloud-ledger.json"),
                  {"calls": [{"shot": 1, "request_id": "x", "model": "grok-imagine-video-1.5-lite", "cost": 4.7}], "total": 4.7})
        fake = FakeOpenRouter()
        self.assertEqual(self.run_cloud(fake), 2)
        self.assertFalse([c for c in fake.calls if c[0] == "POST"])

    def test_a_long_render_exits_75_and_resumes_without_a_second_job(self):
        fake = FakeOpenRouter(polls=["in_progress"] * 1000)
        self.assertEqual(self.run_cloud(fake, max_wait=-1), shot.STILL_RUNNING)
        fake.polls = ["completed"]
        self.assertEqual(self.run_cloud(fake), 0)
        self.assertEqual(len([c for c in fake.calls if c[0] == "POST"]), 1)
        self.assertEqual(len(self.ledger()["calls"]), 1)

    def test_refusals(self):
        for kw, why in [({"model": "minimax/hailuo-3"}, "Hailuo"), ({"resolution": "1080p"}, "720p or lower"),
                        ({"model": "runway/gen-4.5"}, "can't price"), ({"model": "google/veo-3.1-lite", "aspect": "1:1"}, "1:1"),
                        ({"model": "nope/model"}, "no video model")]:
            with self.assertRaises(SystemExit) as e:
                self.run_cloud(FakeOpenRouter(), **kw)
            self.assertIn(why, str(e.exception))

    def test_a_failed_job_keeps_its_estimate_and_says_so(self):
        fake = FakeOpenRouter(polls=["failed"])
        self.assertEqual(self.run_cloud(fake), 1)
        self.assertEqual(self.ledger()["total"], 0.5)

    def test_the_key_only_goes_to_openrouter_video_urls(self):
        for url in ("https://example.com/api/v1/videos/job1", "https://openrouter.ai.evil.com/api/v1/videos/x"):
            with self.assertRaises(SystemExit) as e:
                REAL_OR_REQUEST("GET", url, "sk-test")
            self.assertIn("refusing", str(e.exception))


REAL_OR_REQUEST = shot.or_request

if __name__ == "__main__":
    unittest.main(verbosity=1)
