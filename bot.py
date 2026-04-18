import argparse
import json
import os
import random
import sys
import tempfile
from pathlib import Path

import requests
import tweepy
from dotenv import load_dotenv

from caption import fallback_caption, generate_caption

ROOT = Path(__file__).parent
PICTURES_FILE = ROOT / "pictures.json"
POSTED_FILE = ROOT / "posted.json"


def load_pictures() -> list[dict]:
    return json.loads(PICTURES_FILE.read_text())


def load_posted() -> set[str]:
    if POSTED_FILE.exists():
        return set(json.loads(POSTED_FILE.read_text()))
    return set()


def save_posted(posted: set[str]) -> None:
    POSTED_FILE.write_text(json.dumps(sorted(posted), indent=2))


def pick_picture(pictures: list[dict], posted: set[str]) -> dict:
    unseen = [p for p in pictures if p["id"] not in posted]
    pool = unseen or pictures
    return random.choice(pool)


def download_image(url: str) -> str:
    r = requests.get(url, timeout=30, headers={"User-Agent": "law-pictures-bot/1.0"})
    r.raise_for_status()
    suffix = Path(url).suffix or ".jpg"
    fd, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(r.content)
    return path


def post_to_twitter(caption: str, image_path: str) -> str:
    auth = tweepy.OAuth1UserHandler(
        os.environ["TWITTER_API_KEY"],
        os.environ["TWITTER_API_SECRET"],
        os.environ["TWITTER_ACCESS_TOKEN"],
        os.environ["TWITTER_ACCESS_SECRET"],
    )
    api_v1 = tweepy.API(auth)
    media = api_v1.media_upload(filename=image_path)

    client = tweepy.Client(
        consumer_key=os.environ["TWITTER_API_KEY"],
        consumer_secret=os.environ["TWITTER_API_SECRET"],
        access_token=os.environ["TWITTER_ACCESS_TOKEN"],
        access_token_secret=os.environ["TWITTER_ACCESS_SECRET"],
    )
    tweet = client.create_tweet(text=caption, media_ids=[media.media_id])
    return tweet.data["id"]


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Post a law-history picture to Twitter.")
    parser.add_argument("--dry-run", action="store_true", help="Print the tweet instead of posting.")
    parser.add_argument("--id", help="Force a specific picture id.")
    args = parser.parse_args()

    pictures = load_pictures()
    posted = load_posted()

    if args.id:
        picture = next((p for p in pictures if p["id"] == args.id), None)
        if picture is None:
            print(f"No picture with id {args.id!r}", file=sys.stderr)
            return 1
    else:
        picture = pick_picture(pictures, posted)

    try:
        caption = generate_caption(picture)
    except Exception as e:
        print(f"LLM caption failed ({e}); using fallback.", file=sys.stderr)
        caption = fallback_caption(picture)

    if len(caption) > 280:
        caption = caption[:277].rstrip() + "..."

    if args.dry_run:
        print(f"[{picture['id']}] {picture['image_url']}")
        print(caption)
        return 0

    image_path = download_image(picture["image_url"])
    try:
        tweet_id = post_to_twitter(caption, image_path)
    finally:
        try:
            os.remove(image_path)
        except OSError:
            pass

    posted.add(picture["id"])
    save_posted(posted)
    print(f"Posted tweet {tweet_id} for {picture['id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
