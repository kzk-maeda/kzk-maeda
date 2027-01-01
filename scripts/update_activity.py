"""Render the last twelve months of public RSS activity for the profile."""

from collections import Counter
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")
OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "activity"
FEEDS = {
    "note": ("https://note.com/kzk_maeda/rss", "note", "post", "#65e1c5"),
    "zenn": ("https://zenn.dev/kzk_maeda/feed", "Zenn", "article", "#72bdff"),
    "speaker-deck": ("https://speakerdeck.com/kzkmaeda.rss", "Speaker Deck", "deck", "#ffb371"),
}


def publication_dates(feed, now):
    """Only publication dates are used. Feed HTML never enters the SVG."""
    root = ET.fromstring(feed)
    entries = {}
    for item in root.findall("./channel/item"):
        key = item.findtext("guid") or item.findtext("link")
        published = parsedate_to_datetime(item.findtext("pubDate"))
        if not key or published.tzinfo is None:
            raise ValueError("Missing entry ID or time zone")
        if published <= now:
            entries[key] = published.astimezone(JST).date()
    if not entries:
        raise ValueError("No published entries")
    return list(entries.values())


def render(name, kind, accent, dates, today):
    months = [today.replace(day=1)]
    for _ in range(11):
        months.insert(0, (months[0] - timedelta(days=1)).replace(day=1))
    counts = Counter(day.replace(day=1) for day in dates)
    latest = max(dates).strftime("%d %b %Y").lstrip("0")
    scale = 28 / max(4, max(counts[m] for m in months))
    bars = []
    for i, month in enumerate(months):
        count = counts[month]
        x = 18 + 19 * i
        height = max(6, round(count * scale)) if count else 3
        color = accent if count else "#35506c"
        bars.append(
            f'    <rect x="{x}" y="{104 - height}" width="15" height="{height}" '
            f'rx="2" fill="{color}"><title>{month:%b %Y} · {count}</title></rect>'
        )
        if count:
            bars.append(
                f'    <text x="{x + 7.5}" y="{100 - height}" fill="{accent}" '
                f'font-size="12" text-anchor="middle">{count}</text>'
            )
    chart = "\n".join(bars)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="268" height="146" viewBox="-4 -3 268 146" role="img" aria-labelledby="title">
  <title id="title">{name} · Latest {kind} {latest} · Monthly activity from {months[0]:%b %Y} to {months[-1]:%b %Y}</title>
  <rect width="260" height="140" rx="11" fill="#102640"/>
  <g font-family="Helvetica Neue, Arial, sans-serif">
    <text x="18" y="32" font-size="20" font-weight="700" fill="{accent}">{name}</text>
    <path d="M229 30l11-11m-11 0h11v11" stroke="{accent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
    <text x="18" y="54" font-size="14" fill="#f1f6ff">Latest {kind} · {latest}</text>
{chart}
    <g font-size="12" fill="#b5c9dc">
      <text x="18" y="125">{months[0]:%b %Y}</text>
      <text x="242" y="125" text-anchor="end">{months[-1]:%b %Y}</text>
    </g>
  </g>
</svg>
"""


def main():
    now = datetime.now(JST)
    updated = 0
    for slug, (url, name, kind, accent) in FEEDS.items():
        request = Request(url, headers={
            "User-Agent": "kzk-maeda-profile/1.0 (+https://github.com/kzk-maeda/kzk-maeda)",
            "Accept": "application/rss+xml, application/xml, text/xml",
        })
        try:
            with urlopen(request, timeout=15) as response:
                dates = publication_dates(response.read(2_000_000), now)
        except (OSError, ValueError, ET.ParseError) as exc:
            print(f"::warning::Keeping previous {name} card ({type(exc).__name__})")
            continue
        svg = render(name, kind, accent, dates, now.date())
        (OUTPUT / f"{slug}.svg").write_text(svg, encoding="utf-8")
        updated += 1
        print(name, max(dates))
    if not updated:
        raise SystemExit("Could not refresh any activity cards")


if __name__ == "__main__":
    main()
