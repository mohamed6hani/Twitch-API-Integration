"""Live Twitch data on a web page: python app.py, then open http://127.0.0.1:5000 (add --demo to try it without keys)"""
import argparse
import os
import sys

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from twitch.api import Demo, Problem, Twitch


def create(twitch):
    app = Flask(__name__, template_folder="twitch/templates", static_folder="twitch/static")

    @app.get("/")
    def page():
        return render_template("index.html", demo=isinstance(twitch, Demo))

    @app.get("/api/live")
    def live():
        return jsonify(twitch.live())

    @app.get("/api/channel")
    def channel():
        return jsonify(twitch.channel(request.args.get("name", "")))

    @app.errorhandler(Problem)
    def tell(problem):
        return jsonify(error=str(problem)), 400

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="use invented channels instead of Twitch")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    load_dotenv()
    keys = [os.environ.get(name, "").strip() for name in ("TWITCH_CLIENT_ID", "TWITCH_CLIENT_SECRET")]
    if not args.demo and not all(keys):
        sys.exit("Put your Twitch keys in a file called .env (see .env.example), or start with --demo.")
    create(Demo() if args.demo else Twitch(*keys)).run(host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
