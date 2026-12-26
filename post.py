"""Violet's Daily Pawsitivity: scheduled Discord webhook posts."""
import argparse
import datetime as dt
import json
import mimetypes
import os
import re
import sys
import urllib.request
import urllib.error
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parent
NAME = "Violet's Daily Pawsitivity"
TITLES = ["🐾 Daily Pawsitivity", "🌸 A gentle reminder", "💜 A little violet sunshine",
          "🦋 Magical little moments", "✨ Today's affirmation", "🌙 Cozy thoughts"]
EPOCH = dt.date(2026, 1, 1)

def central_date():
    try:
        return dt.datetime.now(ZoneInfo("America/Chicago")).date()
    except ZoneInfoNotFoundError:
        # Windows can lack the IANA tz database. Require the local clock to be Central.
        if sys.platform == "win32":
            return dt.date.today()
        raise

def daily_post(day):
    phrases = json.loads((ROOT / "affirmations.json").read_text(encoding="utf-8"))
    pictures = sorted(p for p in (ROOT / "art").iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"})
    if not phrases or not pictures:
        raise ValueError("The affirmation list and art folder must not be empty.")
    offset = (day - EPOCH).days
    pic = pictures[offset % len(pictures)]
    message = {"username": NAME,
               "allowed_mentions": {"parse": []},
               "embeds": [{"title": TITLES[offset % len(TITLES)],
                           "description": f"**{phrases[offset % len(phrases)]}**\n\nTake what you need from today’s reminder. 💜",
                           "color": 0x9B72CF,
                           "image": {"url": f"attachment://{pic.name}"},
                           "footer": {"text": "Phantonviolet22 • Daily Pawsitivity"}}],
               "attachments": [{"id": 0, "filename": pic.name, "description": "Cute violet-themed daily artwork"}]}
    return message, pic

def webhook_url():
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        file = ROOT / ".webhook_url"
        if file.is_file():
            url = file.read_text(encoding="utf-8-sig").strip()
    if not re.fullmatch(r"https://(?:discord\.com|discordapp\.com)/api/webhooks/[0-9]+/[A-Za-z0-9._-]+", url):
        raise ValueError("Set DISCORD_WEBHOOK_URL to your Discord channel's copied webhook URL.")
    return url + "?wait=true"

def multipart(payload, file):
    boundary = "Pawsitivity" + uuid.uuid4().hex
    start = f"--{boundary}\r\n".encode()
    data = start + b'Content-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n'
    data += json.dumps(payload, ensure_ascii=False).encode("utf-8") + b"\r\n"
    mime = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    data += start + f'Content-Disposition: form-data; name="files[0]"; filename="{file.name}"\r\nContent-Type: {mime}\r\n\r\n'.encode()
    data += file.read_bytes() + b"\r\n"
    data += f"--{boundary}--\r\n".encode()
    return data, f"multipart/form-data; boundary={boundary}"

def send(message, picture):
    url = webhook_url()
    body, content_type = multipart(message, picture)
    req = urllib.request.Request(url, data=body, headers={"Content-Type": content_type,
                                  "User-Agent": "VioletsDailyPawsitivity/1.0"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            if response.status not in (200, 204):
                raise RuntimeError(f"Unexpected Discord status {response.status}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Discord returned HTTP {e.code}. Check the webhook and its channel; no automatic retry was sent.") from None
    except (urllib.error.URLError, TimeoutError):
        raise RuntimeError("Could not confirm delivery. Check Discord before retrying to avoid a duplicate.") from None

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Print the message and image filename without contacting Discord.")
    parser.add_argument("--date", type=dt.date.fromisoformat, help="Preview a specific date (only with --dry-run).")
    args = parser.parse_args()
    if args.date and not args.dry_run:
        parser.error("--date is only for previews")
    try:
        msg, picture = daily_post(args.date or central_date())
        if args.dry_run:
            print(json.dumps(msg, ensure_ascii=False, indent=2))
            print(f"Image: {picture.name} ({picture.stat().st_size} bytes)")
        else:
            send(msg, picture)
            print("Daily affirmation posted.")
    except (ValueError, RuntimeError, OSError) as exc:
        # Never print a webhook URL; file/socket errors may contain sensitive details.
        print(str(exc) if isinstance(exc, (ValueError, RuntimeError)) else "Unable to read local files or connect.", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
