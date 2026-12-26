"""Render public GitHub activity as a self-contained animated SVG."""
import json
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


def fetch(url):
    request = Request(url, headers={"User-Agent": "imkhari-profile"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode()


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.counts = {}
        self.tooltip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.days[attrs["data-date"]] = (attrs["id"], int(attrs["data-level"]))
        if tag == "tool-tip":
            self.tooltip = attrs.get("for")

    def handle_data(self, data):
        match = re.match(r"(No|[\d,]+) contributions? on ", data.strip())
        if self.tooltip and match:
            value = match.group(1)
            self.counts[self.tooltip] = 0 if value == "No" else int(value.replace(",", ""))

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tooltip = None


calendar = Calendar()
calendar.feed(fetch("https://github.com/users/imkhari/contributions"))
dates = sorted(calendar.days)
if len(dates) < 365:
    raise ValueError("Incomplete contribution calendar")
counts = [calendar.counts[calendar.days[day][0]] for day in dates]
languages = Counter()
page = 1
while True:
    repos = json.loads(fetch(f"https://api.github.com/users/imkhari/repos?per_page=100&page={page}"))
    languages.update(repo["language"] for repo in repos if not repo["fork"] and repo["language"])
    if len(repos) < 100:
        break
    page += 1

palette = ["#282e50", "#504980", "#7963be", "#ad8bfd", "#7ddcfa"]
svg = ['''<svg xmlns:xlink="http://www.w3.org/1999/xlink" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 252" width="1000" height="252">
<title>GitHub contributions and primary languages of public repositories</title>
<style>text{font-family:Consolas,monospace} @media(prefers-reduced-motion:reduce){.snake{display:none}}</style>
<rect width="1000" height="252" rx="16" fill="#14172f"/>''']
svg.append(f'<text x="25" y="37" font-size="21" fill="#c0caf5">{sum(counts):,} contributions · {sum(n > 0 for n in counts)} active days</text>')
svg.append(f'<text x="975" y="37" text-anchor="end" font-size="17" fill="#a9b1d6">{dates[0]} — {dates[-1]}</text>')
columns = (len(dates) + 6) // 7
step = 950 / columns
points = []
for column in range(columns):
    rows = range(7) if column % 2 == 0 else reversed(range(7))
    for row in rows:
        index = column * 7 + row
        if index >= len(dates):
            continue
        x = round(25 + column * step)
        y = 59 + row * 18
        color = palette[calendar.days[dates[index]][1]]
        svg.append(f'<rect x="{x}" y="{y}" width="14" height="14" rx="3" fill="{color}"/>')
        points.append(f"{x + 7},{y + 7}")
path = "M" + " L".join(points)
svg.append(f'<path id="route" fill="none" d="{path}"/>')
for i in range(7, -1, -1):
    color = "#f4f6ff" if i == 0 else "#73daca"
    svg.append(f'''<rect class="snake" x="-7" y="-7" width="14" height="14" rx="4" fill="{color}" opacity="{1 - i * .11:.2f}">
<animateMotion begin="-{1 - i * .1:.1f}s" dur="{len(points) / 10}s" repeatCount="indefinite"><mpath xlink:href="#route"/></animateMotion></rect>''')
summary = "   ·   ".join(f"{name} {n}" for name, n in languages.most_common(3))
svg.append(f'<text x="25" y="222" font-size="18" fill="#73daca">Top languages by repo</text><text x="975" y="222" text-anchor="end" font-size="18" fill="#c0caf5">{summary}</text></svg>')
Path("assets/activity.svg").write_text("\n".join(svg) + "\n")
