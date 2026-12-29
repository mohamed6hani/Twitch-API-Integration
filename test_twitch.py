"""Run with: python -m unittest. Uses a stand-in for Twitch, so no keys or internet are needed."""
import threading
import unittest
from unittest import mock

from flask import Flask, jsonify, request
from werkzeug.serving import make_server

from app import create
from twitch import api
from twitch.api import Demo, Problem, Twitch, channel_name

STREAM = {"user_name": "Sara", "user_login": "sara", "title": "Hello <b>all</b>", "game_name": "Chess", "viewer_count": 1234,
          "started_at": "2026-12-29T18:00:00Z", "language": "en", "thumbnail_url": "https://example.com/sara-{width}x{height}.jpg"}
CLIP = {"title": "Wow", "url": "https://clips.twitch.tv/Wow", "view_count": 9, "duration": 12.6, "thumbnail_url": "https://example.com/c.jpg"}


class StandIn:
    """Answers like the Twitch API does in its documentation."""

    def __init__(self):
        self.tokens = 0
        self.good = None
        self.asked = []
        self.fail = None
        web = Flask("stand-in")

        @web.post("/token")
        def token():
            if dict(request.form) != {"client_id": "id", "client_secret": "secret", "grant_type": "client_credentials"}:
                return jsonify(status=403, message="invalid client secret"), 403
            self.tokens += 1
            self.good = f"token{self.tokens}"
            return jsonify(access_token=self.good, expires_in=5000000, token_type="bearer")

        @web.get("/helix/<what>")
        def helix(what):
            self.asked.append(what)
            if self.fail:
                return jsonify(message="no"), self.fail
            if request.headers.get("Authorization") != f"Bearer {self.good}" or request.headers.get("Client-Id") != "id":
                return jsonify(status=401, message="The access token is not valid."), 401
            q = request.args
            if what == "users":
                known = {"sara": "Sara", "omar": "Omar"}
                return jsonify(data=[{"id": "7", "login": q["login"], "display_name": known[q["login"]], "description": "Hi",
                                      "profile_image_url": "https://example.com/f.png"}] if q["login"] in known else [])
            if what == "streams":
                return jsonify(data=[STREAM] if q.get("user_login") in (None, "sara") else [])
            return jsonify(data=[CLIP] if q["broadcaster_id"] == "7" and q["first"] == "6" else [])

        self.server = make_server("127.0.0.1", 0, web, threaded=True)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.address = f"http://127.0.0.1:{self.server.server_port}"

    def client(self, secret="secret"):
        return Twitch("id", secret, f"{self.address}/helix", f"{self.address}/token")


class Asking(unittest.TestCase):
    def setUp(self):
        self.twitch = StandIn()
        self.addCleanup(self.twitch.server.server_close)
        self.addCleanup(self.twitch.server.shutdown)
        self.client = self.twitch.client()

    def test_live_channel(self):
        got = self.client.channel("https://www.twitch.tv/Sara?ref=x")
        self.assertEqual((got["name"], got["stream"]["viewers"], got["stream"]["picture"]), ("Sara", 1234, "https://example.com/sara-440x248.jpg"))
        self.assertEqual(got["clips"], [{"title": "Wow", "link": "https://clips.twitch.tv/Wow", "views": 9, "seconds": 13, "picture": "https://example.com/c.jpg"}])

    def test_offline_and_unknown_channels(self):
        self.assertIsNone(self.client.channel("omar")["stream"])
        with self.assertRaisesRegex(Problem, "no channel called nobody"):
            self.client.channel("nobody")

    def test_one_token_for_many_questions(self):
        self.client.live()
        self.client.channel("sara")
        self.assertEqual(self.twitch.tokens, 1)

    def test_a_refused_token_is_replaced_once(self):
        self.client.live()
        self.twitch.good = "something else"
        self.client.channel("sara")
        self.assertEqual(self.twitch.tokens, 2)
        self.twitch.fail = 401
        with self.assertRaisesRegex(Problem, "error 401"):
            self.client.channel("omar")
        self.assertEqual(self.twitch.tokens, 3)

    def test_an_old_token_is_replaced_before_use(self):
        self.client.live()
        with mock.patch.object(api.time, "monotonic", return_value=api.time.monotonic() + 6_000_000):
            self.client.live()
        self.assertEqual(self.twitch.tokens, 2)

    def test_answers_are_kept_for_a_moment(self):
        self.client.live()
        self.client.live()
        self.assertEqual(self.twitch.asked, ["streams"])
        with mock.patch.object(api.time, "monotonic", return_value=api.time.monotonic() + 31):
            self.client.live()
        self.assertEqual(self.twitch.asked, ["streams", "streams"])

    def test_problems_are_explained(self):
        for status, words in ((429, "short break"), (503, "problem right now"), (400, "error 400")):
            self.twitch.fail = status
            with self.assertRaisesRegex(Problem, words):
                self.client.live()
        with self.assertRaisesRegex(Problem, "refused the app's keys") as raised:
            self.twitch.client("wrong-secret").live()
        self.assertNotIn("wrong-secret", str(raised.exception))
        with self.assertRaisesRegex(Problem, "can't be reached"):
            Twitch("id", "secret", login="http://127.0.0.1:9/").live()


class Names(unittest.TestCase):
    def test_names_and_links(self):
        for text in ("Sara_1", " sara_1 ", "@sara_1", "twitch.tv/sara_1", "https://m.twitch.tv/Sara_1/", "https://www.twitch.tv/sara_1?a=b"):
            self.assertEqual(channel_name(text), "sara_1")
        for text in ("", "two words", "a" * 26, "sara&first=100", "https://example.com/sara", "https://twitch.tv.example.com/sara", "سارة"):
            with self.assertRaises(Problem, msg=text):
                channel_name(text)


class Page(unittest.TestCase):
    def setUp(self):
        self.web = create(Demo()).test_client()

    def test_page_says_it_is_a_demo(self):
        self.assertIn(b"invented channels", self.web.get("/").data)
        self.assertNotIn(b"invented channels", create(Twitch("id", "secret")).test_client().get("/").data)

    def test_demo_has_the_same_fields_as_the_real_thing(self):
        real = StandIn()
        self.addCleanup(real.server.server_close)
        self.addCleanup(real.server.shutdown)
        true, demo = real.client().channel("sara"), self.web.get("/api/channel?name=SampleChess").json
        self.assertEqual((set(true), set(true["stream"]), set(true["clips"][0])), (set(demo), set(demo["stream"]), set(demo["clips"][0])))
        self.assertEqual(set(self.web.get("/api/live").json[0]), set(true["stream"]))

    def test_problems_reach_the_page(self):
        got = self.web.get("/api/channel?name=two words")
        self.assertEqual(got.status_code, 400)
        self.assertIn("Type a channel name", got.json["error"])
        self.assertIsNone(self.web.get("/api/channel?name=samplesleeper").json["stream"])


if __name__ == "__main__":
    unittest.main()
