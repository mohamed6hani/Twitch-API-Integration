"""Asks the Twitch API about channels, live streams and clips."""
import re
import threading
import time

import requests

NAME = re.compile(r"[A-Za-z0-9_]{1,25}")
LINK = re.compile(r"(?:https?://)?(?:www\.|m\.)?twitch\.tv/([A-Za-z0-9_]{1,25})/?(?:\?.*)?", re.I)


class Problem(Exception):
    """Something to tell the person using the app."""


def channel_name(text):
    """The channel in "somebody" or "https://www.twitch.tv/somebody"."""
    text = text.strip().lstrip("@")
    found = LINK.fullmatch(text)
    name = found.group(1) if found else text
    if not NAME.fullmatch(name):
        raise Problem("Type a channel name, such as twitch, or paste its link.")
    return name.lower()


class Twitch:
    KEEP = 30  # seconds an answer is used again, to go easy on Twitch

    def __init__(self, client_id, client_secret, api="https://api.twitch.tv/helix", login="https://id.twitch.tv/oauth2/token"):
        self.keys = {"client_id": client_id, "client_secret": client_secret}
        self.api, self.login = api, login
        self.token, self.ends = None, 0.0
        self.lock = threading.Lock()
        self.kept = {}

    def _send(self, method, url, **details):
        try:
            answer = requests.request(method, url, timeout=10, **details)
        except requests.RequestException:
            raise Problem("Twitch can't be reached. Check the internet connection.") from None
        if answer.status_code == 429:
            raise Problem("Twitch asks for a short break. Try again in a minute.")
        if answer.status_code >= 500:
            raise Problem("Twitch has a problem right now. Try again later.")
        return answer

    def _token(self, refused=None):
        """The app's access token. A new one is asked for when it has run out or Twitch has refused it."""
        with self.lock:
            if self.token is None or self.token == refused or time.monotonic() > self.ends:
                answer = self._send("POST", self.login, data={**self.keys, "grant_type": "client_credentials"})
                if not answer.ok:
                    raise Problem("Twitch refused the app's keys. Check TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET.")
                got = answer.json()
                self.token, self.ends = got["access_token"], time.monotonic() + got.get("expires_in", 3600) - 60
            return self.token

    def _get(self, path, **question):
        key = (path, *sorted(question.items()))
        with self.lock:
            when, data = self.kept.get(key, (0, None))
        if data is not None and time.monotonic() - when < self.KEEP:
            return data
        refused = None
        for _ in range(2):  # a second try, with a new token, if Twitch no longer accepts this one
            token = self._token(refused)
            answer = self._send("GET", f"{self.api}/{path}", params=question,
                                headers={"Authorization": f"Bearer {token}", "Client-Id": self.keys["client_id"]})
            if answer.status_code != 401:
                break
            refused = token
        if not answer.ok:
            raise Problem(f"Twitch did not accept the question (error {answer.status_code}).")
        data = answer.json().get("data", [])
        with self.lock:
            now = time.monotonic()
            self.kept = {k: v for k, v in self.kept.items() if now - v[0] < self.KEEP}
            self.kept[key] = (now, data)
        return data

    @staticmethod
    def _stream(s):
        return {"name": s["user_name"], "login": s["user_login"], "title": s["title"], "game": s["game_name"], "viewers": s["viewer_count"],
                "started": s["started_at"], "language": s["language"],
                "picture": s["thumbnail_url"].replace("{width}", "440").replace("{height}", "248")}

    def live(self, first=12):
        """The streams with the most viewers right now."""
        return [self._stream(s) for s in self._get("streams", first=first)]

    def channel(self, text):
        """A channel, its stream if it is live, and its most watched clips."""
        name = channel_name(text)
        users = self._get("users", login=name)
        if not users:
            raise Problem(f"There is no channel called {name}.")
        user = users[0]
        streams = self._get("streams", user_login=name)
        clips = self._get("clips", broadcaster_id=user["id"], first=6)
        return {"name": user["display_name"], "login": user["login"], "about": user["description"], "picture": user["profile_image_url"],
                "stream": self._stream(streams[0]) if streams else None,
                "clips": [{"title": c["title"], "link": c["url"], "views": c["view_count"], "seconds": round(c["duration"]),
                           "picture": c["thumbnail_url"]} for c in clips]}


class Demo:
    """Invented channels, for trying the page without keys."""

    STREAMS = [("SampleChess", "Slow chess and tea", "Chess", 8421, 95), ("DemoBuilder", "Building a castle, day 12", "Minecraft", 5310, 240),
               ("ExampleRacer", "Rainy track practice", "Racing", 2204, 35), ("TestKitchen", "Bread from scratch", "Food & Drink", 918, 62)]

    def live(self, first=12):
        return [{"name": n, "login": n.lower(), "title": t, "game": g, "viewers": v, "language": "en", "picture": "",
                 "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - minutes * 60))} for n, t, g, v, minutes in self.STREAMS]

    def channel(self, text):
        name = channel_name(text)
        stream = next((s for s in self.live() if s["login"] == name), None)
        if not stream and name != "samplesleeper":
            raise Problem("The demo only knows " + ", ".join(s[0] for s in self.STREAMS) + " and SampleSleeper.")
        return {"name": stream["name"] if stream else "SampleSleeper", "login": name, "about": "An invented channel for the demo.", "picture": "",
                "stream": stream, "clips": [{"title": t, "link": "https://www.twitch.tv/", "views": v, "seconds": s, "picture": ""}
                                            for t, v, s in (("The best moment", 15200, 28), ("What just happened?", 9800, 41), ("Perfect timing", 4100, 15))]}
