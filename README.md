# Twitch API Integration

A web page that shows live data from Twitch: the most watched streams right now, whether a channel is live, how many people are watching, and its most watched clips. It asks Twitch again every minute.

![The page in demo mode, showing a live channel and its clips](images/page.png)

*The picture shows the demo, with invented channels.*

## Run it

Tested with Python 3.10 on Windows.

```
pip install -r requirements.txt
python app.py --demo
```

Open http://127.0.0.1:5000 and type `SampleChess` or `SampleSleeper`.

**With real Twitch data:**

1. Register an app at https://dev.twitch.tv/console/apps to get a client ID and a client secret. Twitch asks for a redirect address, which this app does not use: `http://localhost` is fine.
2. Copy `.env.example` to `.env` and fill in the two values. `.env` is ignored by git. Never share the secret.
3. Start it with `python app.py` and type a channel name or paste its link.

## How it works

1. The app swaps its keys for an access token. No Twitch user has to log in. The token is used until it runs out, and replaced if Twitch refuses it.
2. It asks the Twitch API for [streams](https://dev.twitch.tv/docs/api/reference/streams), [users](https://dev.twitch.tv/docs/api/reference/users) and [clips](https://dev.twitch.tv/docs/api/reference/clips).
3. Answers are kept for 30 seconds, so many visits do not mean many questions to Twitch.
4. The keys stay on the server. The page in the browser never sees them.

| File | What it does |
|---|---|
| `twitch/api.py` | Talks to Twitch, and holds the demo's invented channels |
| `app.py` | The web server |
| `twitch/templates`, `twitch/static` | The page |
| `test_twitch.py` | The tests |

## Good to know

- **It has not been run against the real Twitch yet.** The tests use a stand-in that answers the way Twitch's documentation describes.
- The first drafts of this project downloaded clips by guessing the address of the video file. That is left out here. Twitch has an [official way](https://dev.twitch.tv/docs/api/reference/clips) to download clips, which needs permission from the channel, so this app links to the clips instead.
- It runs on your own computer only.

## Tests

```
python -m unittest
```

They need no keys and no internet.
