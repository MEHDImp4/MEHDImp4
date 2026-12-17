"""Generate theme-aware GitHub profile graphics from visible GitHub data."""
import datetime as dt
import json
import os
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

LOGIN = os.environ.get("PROFILE_LOGIN", "MEHDImp4")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = Path("assets/activity")
OUT.mkdir(parents=True, exist_ok=True)
NOW = dt.datetime.now(dt.timezone.utc)
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "profile-activity"}
if TOKEN:
    HEADERS["Authorization"] = "Bearer " + TOKEN

def api(path, payload=None):
    req = Request("https://api.github.com" + path,
                  data=json.dumps(payload).encode() if payload is not None else None,
                  headers={**HEADERS, "Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        return json.load(response)

def public_repos():
    result = []
    page = 1
    while True:
        batch = api(f"/users/{LOGIN}/repos?type=owner&per_page=100&page={page}")
        result.extend(r for r in batch if not r.get("private", True))
        if len(batch) < 100:
            return result
        page += 1

def calendar():
    query = """query($login:String!) {
      user(login:$login) { contributionsCollection {
        contributionCalendar { totalContributions weeks {
          contributionDays { date contributionCount weekday }
        } }
      } }
    }"""
    r = api("/graphql", {"query": query, "variables": {"login": LOGIN}})
    if r.get("errors"):
        raise RuntimeError("Contribution query unavailable")
    return r["data"]["user"]["contributionsCollection"]["contributionCalendar"]

def palette(dark):
    return ("#111113", "#f4f4f5", "#a1a1aa", "#3f3f46",
            ["#27272a", "#52525b", "#71717a", "#a1a1aa", "#e4e4e7"]) if dark else (
            "#fafafa", "#18181b", "#52525b", "#d4d4d8",
            ["#e4e4e7", "#c4c4ca", "#a1a1aa", "#71717a", "#3f3f46"])

def txt(x, y, value, size, color, bold=False):
    return f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{size}" fill="{color}" font-weight="{700 if bold else 400}">{escape(str(value))}</text>'

def box(x, y, w, h, color, rx=4):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{color}"/>'

def svg(title, h, bg, border, content):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="850" height="{h}" viewBox="0 0 850 {h}" role="img">'
            f'<title>{escape(title)}</title><rect x="1" y="1" width="848" height="{h-2}" rx="14" fill="{bg}" stroke="{border}"/>'
            + "".join(content) + "</svg>")

def stats(repos, languages, dark):
    bg, fg, muted, border, shades = palette(dark)
    items = [txt(24, 34, "Public repository statistics", 19, fg, True),
             txt(24, 57, "GitHub API · " + NOW.strftime("%Y-%m-%d") + " UTC", 12, muted)]
    metrics = [("Repositories", len(repos)), ("Stars", sum(r.get("stargazers_count", 0) for r in repos)),
               ("Forks", sum(r.get("forks_count", 0) for r in repos))]
    for i, (label, n) in enumerate(metrics):
        x = 24 + i * 140
        items += [txt(x, 104, n, 28, fg, True), txt(x, 126, label, 13, muted)]
    items.append(txt(455, 34, "Source language distribution", 16, fg, True))
    top = languages.most_common(4)
    total = sum(languages.values())
    if total:
        remainder = total - sum(n for _, n in top)
        if remainder:
            top.append(("Other", remainder))
        offset = 455
        for i, (name, count) in enumerate(top):
            w = 365 * count / total
            items.append(box(round(offset, 2), 49, round(w, 2), 10, shades[4 - i], 0))
            offset += w
            y = 84 + i * 22
            items += [box(455, y - 10, 10, 10, shades[4 - i], 2),
                      txt(474, y, name, 13, fg), txt(750, y, f"{100*count/total:.1f}%", 13, muted)]
    else:
        items.append(txt(455, 82, "No language data available.", 13, muted))
    items.append(txt(24, 186, "Language shares: bytes in public, non-fork, non-archived repositories; not skill levels.", 11, muted))
    return svg("Public GitHub repository statistics", 205, bg, border, items)

def contributions(data, dark):
    bg, fg, muted, border, shades = palette(dark)
    items = [txt(24, 35, "Contribution activity", 19, fg, True)]
    if data is None:
        items.append(txt(24, 66, "Contribution API unavailable; see the native GitHub profile.", 14, muted))
        return svg("Contribution data unavailable", 90, bg, border, items)
    items.append(txt(24, 58, f'{data["totalContributions"]} visible contributions in the returned calendar', 12, muted))
    weeks = data["weeks"][-54:]
    cell = 13
    origin_x, origin_y = 24, 78
    maximum = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0)
    for x, week in enumerate(weeks):
        for day in week["contributionDays"]:
            n = day["contributionCount"]
            y = day["weekday"]
            level = min(4, max(1, (n * 4 + maximum - 1)//max(1, maximum))) if n else 0
            xx, yy = origin_x + x*cell, origin_y + y*cell
            items.append(f'<rect x="{xx}" y="{yy}" width="10" height="10" rx="2" fill="{shades[level]}"><title>{escape(day["date"])}: {n}</title></rect>')
    # A decorative animated snake follows the grid; it does not alter the recorded counts.
    if weeks:
        right = origin_x + (len(weeks)-1)*cell+5
        left = origin_x+5
        path = f"M {left} {origin_y+5}"
        for row in range(7):
            end = right if row % 2 == 0 else left
            path += f" H {end}"
            if row < 6:
                path += f" V {origin_y+(row+1)*cell+5}"
        snake = f'<g><animateMotion dur="30s" repeatCount="indefinite" path="{path}"/><circle r="3.5" fill="{fg}" stroke="{bg}" stroke-width="1"/><circle cx="-5" r="2.5" fill="{muted}"/><circle cx="-9" r="1.8" fill="{muted}"/></g>'
        items.append(snake)
    items.append(txt(24, 194, "Less", 11, muted))
    for i, color in enumerate(shades):
        items.append(box(57+i*15, 183, 11, 11, color, 2))
    items.append(txt(135, 194, "More · relative to this calendar", 11, muted))
    return svg("Visible GitHub contributions", 212, bg, border, items)

def main():
    repos = public_repos()
    languages = Counter()
    for repo in repos:
        if repo.get("fork") or repo.get("archived") or repo["name"].lower() == LOGIN.lower():
            continue
        languages.update(api(f'/repos/{LOGIN}/{repo["name"]}/languages'))
    try:
        data = calendar()
    except Exception as exc:
        print("Contribution data unavailable:", type(exc).__name__)
        data = None
    for theme in ("dark", "light"):
        dark = theme == "dark"
        (OUT / f"stats-{theme}.svg").write_text(stats(repos, languages, dark), encoding="utf-8")
        destination = OUT / f"contributions-{theme}.svg"
        if data is not None or not destination.exists() or "Awaiting first" in destination.read_text(encoding="utf-8"):
            destination.write_text(contributions(data, dark), encoding="utf-8")

if __name__ == "__main__":
    main()
