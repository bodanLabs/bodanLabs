"""Keeps the profile fresh: redraws the contribution graph and lists new YouTube videos.

Runs daily in GitHub Actions. If a source is down, the last good version stays in place.
"""
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

from graph import graph

USER = "bodanLabs"
CHANNEL = "UCETN5lVpgfWmq9oFhbfiGLg"
VIDEO_MAX_AGE_DAYS = 120  # older videos stay hidden, so the profile never looks abandoned
VIDEO_COUNT = 3
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "scripts/data/contributions.json"


def fetch(url, data=None, headers=None):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": USER, **(headers or {})})
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))


class Calendar(HTMLParser):
    """Reads the public contribution calendar: one cell per day, and a tooltip with its count."""

    def __init__(self):
        super().__init__()
        self.cells, self.tips, self.tip = {}, {}, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and a.get("data-date"):
            self.cells[a["id"]] = (a["data-date"], int(a["data-level"]))
        elif tag == "tool-tip":
            self.tip = a.get("for")

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tip = None

    def handle_data(self, text):
        if self.tip and text.strip():
            self.tips[self.tip] = text.strip()


def pull_contributions():
    # The public page, not the API: the workflow's token misses some of the contributions people see on the profile
    page = Calendar()
    page.feed(fetch(f"https://github.com/users/{USER}/contributions").decode())
    days = []
    for key, (day, level) in page.cells.items():
        count = re.match(r"(No|[\d,]+) contribution", page.tips[key])[1]
        days.append([day, 0 if count == "No" else int(count.replace(",", "")), level])
    days.sort()
    if len(days) < 360 or any((n == 0) != (lv == 0) for _, n, lv in days):
        raise ValueError(f"unexpected calendar with {len(days)} days")
    DATA.write_text(json.dumps({"total": sum(n for _, n, _ in days), "days": days}))


def pull_videos():
    feed = ET.fromstring(fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}"))
    ns = {"a": "http://www.w3.org/2005/Atom", "y": "http://www.youtube.com/xml/schemas/2015"}
    limit = datetime.now(timezone.utc) - timedelta(days=VIDEO_MAX_AGE_DAYS)
    out = []
    for e in feed.findall("a:entry", ns):
        when = datetime.fromisoformat(e.findtext("a:published", namespaces=ns))
        if when >= limit:
            title = re.sub(r"([\[\]|<>*_`\\])", r"\\\1", " ".join(e.findtext("a:title", namespaces=ns).split()))
            out.append(f'- [{title}](https://www.youtube.com/watch?v={e.findtext("y:videoId", namespaces=ns)}) '
                       f'({when:%d %b %Y})')
    return out[:VIDEO_COUNT]


def write_videos(videos):
    readme = ROOT / "README.md"
    body = "\n" + ("**New on Bodan Labs**\n\n" + "\n".join(videos) + "\n" if videos else "")
    new = re.sub(r"(<!-- videos:start -->).*?(<!-- videos:end -->)", lambda m: m[1] + body + m[2],
                 readme.read_text(encoding="utf-8"), flags=re.S)
    readme.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    try:
        pull_contributions()
    except Exception as err:
        print("contributions kept as they were:", err)
    data = json.loads(DATA.read_text())
    for theme in ("light", "dark"):
        (ROOT / "assets" / f"graph-{theme}.svg").write_text(graph(theme, data), encoding="utf-8")
    try:
        write_videos(pull_videos())
    except Exception as err:
        print("videos kept as they were:", err)
