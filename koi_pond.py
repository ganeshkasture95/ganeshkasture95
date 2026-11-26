"""Generate an animated koi-pond SVG from a GitHub user's contributions.

Each koi is one day in the past year on which you pushed commits.
The more you committed that day, the bigger the fish. The most recent days
swim fastest, and the pond's caption shows your totals.

Usage:
    python koi_pond.py <github-username> [output.svg]

With GITHUB_TOKEN set (as in GitHub Actions) it uses the GraphQL API;
without it, it reads the public contributions calendar.
"""

import json
import math
import os
import random
import re
import sys
import urllib.request
from datetime import date, timedelta

WIDTH, HEIGHT = 880, 300
WINDOW_DAYS = 365
MAX_FISH = 40

KOI_PATTERNS = [
    # (base, patch, patch2) — kohaku, sanke, ogon, showa, chagoi, tancho
    ("#fbfaf6", "#e8492f", "#e8492f"),
    ("#fbfaf6", "#f25c2a", "#1d1d1f"),
    ("#f7b733", "#ffd36e", "#f7b733"),
    ("#1d1d1f", "#f25c2a", "#fbfaf6"),
    ("#e88a3a", "#c96a20", "#f2a65a"),
    ("#fbfaf6", "#fbfaf6", "#e8492f"),
]


# ---------------------------------------------------------------- data

def fetch_graphql(user, token):
    query = """query($login:String!){user(login:$login){contributionsCollection{
      contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "koi-pond"},
    )
    cal = json.load(urllib.request.urlopen(req))["data"]["user"][
        "contributionsCollection"]["contributionCalendar"]
    days = {d["date"]: d["contributionCount"]
            for w in cal["weeks"] for d in w["contributionDays"]}
    return days, cal["totalContributions"]


def fetch_public(user):
    req = urllib.request.Request(
        f"https://github.com/users/{user}/contributions",
        headers={"User-Agent": "koi-pond"})
    html = urllib.request.urlopen(req).read().decode("utf-8")
    ids = dict(re.findall(r'data-date="([\d-]+)"[^>]*?id="([^"]+)"', html))
    ids = {v: k for k, v in ids.items()} if ids else {}
    if not ids:
        ids = {i: d for i, d in re.findall(r'id="([^"]+)"[^>]*?data-date="([\d-]+)"', html)}
    days = {}
    for cid, text in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        if cid in ids:
            m = re.match(r"\s*([\d,]+) contribution", text)
            days[ids[cid]] = int(m.group(1).replace(",", "")) if m else 0
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    total = int(total.group(1).replace(",", "")) if total else sum(days.values())
    return days, total


# ---------------------------------------------------------------- drawing

def smooth_loop(points):
    """Closed Catmull-Rom spline through points, as an SVG cubic path."""
    n = len(points)
    d = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    for i in range(n):
        p0, p1, p2, p3 = (points[(i - 1) % n], points[i],
                          points[(i + 1) % n], points[(i + 2) % n])
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += (f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f}"
              f" {p2[0]:.1f},{p2[1]:.1f}")
    return d + "Z"


def loop_length(points):
    return sum(math.dist(points[i], points[(i + 1) % len(points)])
               for i in range(len(points)))


def swim_path(rng):
    cx, cy = rng.uniform(140, WIDTH - 140), rng.uniform(80, HEIGHT - 90)
    rx, ry = rng.uniform(90, 320), rng.uniform(40, 95)
    n = rng.randint(5, 7)
    start = rng.uniform(0, math.tau)
    direction = rng.choice((1, -1))
    pts = []
    for k in range(n):
        a = start + direction * k * math.tau / n
        r = rng.uniform(0.7, 1.15)
        x = min(max(cx + math.cos(a) * rx * r, 30), WIDTH - 30)
        y = min(max(cy + math.sin(a) * ry * r, 30), HEIGHT - 60)
        pts.append((x, y))
    return pts


def koi(idx, pattern, scale, path, dur, begin):
    base, p1, p2 = pattern
    tail_speed = 0.5 + 0.4 * (1 - min(scale, 1.6) / 1.6)
    return f"""
  <g>
    <g transform="scale({scale:.2f})">
      <g class="shadow" transform="translate(3,5)" opacity=".22">
        <path d="M20,0 C14,-7 -4,-8 -14,-3 C-18,-1 -18,1 -14,3 C-4,8 14,7 20,0Z" fill="#02131f"/>
      </g>
      <g>
        <animateTransform attributeName="transform" type="rotate" values="-6;6;-6" dur="{tail_speed*2:.2f}s" repeatCount="indefinite"/>
        <path d="M-6,-5 C-9,-11 -13,-12 -11,-6Z M-6,5 C-9,11 -13,12 -11,6Z" fill="{base}" opacity=".85"/>
        <path d="M8,-5 C6,-12 0,-14 1,-6Z M8,5 C6,12 0,14 1,6Z" fill="{base}" opacity=".9"/>
        <g transform="translate(-14,0)">
          <path d="M0,0 C-5,-6 -12,-9 -15,-8 C-11,-3 -11,3 -15,8 C-12,9 -5,6 0,0Z" fill="{p1}" opacity=".9">
            <animateTransform attributeName="transform" type="rotate" values="-22;22;-22" dur="{tail_speed:.2f}s" repeatCount="indefinite"/>
          </path>
        </g>
        <path d="M20,0 C14,-7 -4,-8 -14,-3 C-18,-1 -18,1 -14,3 C-4,8 14,7 20,0Z" fill="{base}"/>
        <clipPath id="b{idx}"><path d="M20,0 C14,-7 -4,-8 -14,-3 C-18,-1 -18,1 -14,3 C-4,8 14,7 20,0Z"/></clipPath>
        <g clip-path="url(#b{idx})">
          <ellipse cx="11" cy="-1" rx="6" ry="4" fill="{p2}"/>
          <ellipse cx="0" cy="2" rx="7" ry="5" fill="{p1}"/>
          <ellipse cx="-9" cy="-2" rx="5" ry="3.5" fill="{p2}" opacity=".9"/>
          <path d="M18,0 C10,-2 -8,-2 -16,0" stroke="#fff" stroke-opacity=".35" stroke-width="1.2" fill="none"/>
        </g>
        <circle cx="16" cy="-2.6" r="1" fill="#111"/>
        <circle cx="16" cy="2.6" r="1" fill="#111"/>
      </g>
    </g>
    <animateMotion dur="{dur:.1f}s" begin="{begin:.1f}s" repeatCount="indefinite" rotate="auto" path="{path}"/>
  </g>"""


def lily_pad(x, y, r, rot, flower):
    pad = (f'<g transform="translate({x},{y}) rotate({rot})">'
           f'<path d="M0,0 L{r*0.985:.1f},{-r*0.174:.1f} A{r},{r} 0 1 0 {r*0.985:.1f},{r*0.174:.1f}Z" '
           f'fill="#2f8f5b" stroke="#1f6b42" stroke-width="1.5"/>'
           + "".join(f'<path d="M0,0 L{r*0.85*math.cos(math.radians(a)):.1f},{r*0.85*math.sin(math.radians(a)):.1f}" '
                     f'stroke="#256f47" stroke-width="1"/>' for a in (60, 120, 180, 240, 300)))
    if flower:
        pad += (f'<g transform="translate({-r*0.35:.1f},{-r*0.2:.1f})">'
                + "".join(f'<ellipse rx="3.2" ry="7" fill="#f7c6d9" transform="rotate({a}) translate(0,-5)"/>'
                          for a in range(0, 360, 45))
                + '<circle r="3" fill="#ffd36e"/></g>')
    return pad + "</g>"


def build_svg(user, days, total):
    today = date.today()
    window = [(today - timedelta(days=i)).isoformat() for i in range(WINDOW_DAYS)]
    active = [(d, days.get(d, 0)) for d in window if days.get(d, 0) > 0]
    recent_total = sum(c for _, c in active)
    fish_days = sorted(active, key=lambda x: -x[1])[:MAX_FISH]
    max_c = max([c for _, c in fish_days] or [1])

    rng = random.Random(user + today.isoformat())
    fish = []
    for i, (d, c) in enumerate(fish_days):
        age = window.index(d)
        scale = 0.7 + 0.9 * math.sqrt(c / max_c)
        pts = swim_path(rng)
        speed = 26 + 30 * (1 - age / WINDOW_DAYS)   # px/s, recent days swim faster
        dur = loop_length(pts) / speed
        fish.append(koi(i, KOI_PATTERNS[rng.randrange(len(KOI_PATTERNS))], scale,
                        smooth_loop(pts), dur, -rng.uniform(0, dur)))

    ripples = "".join(
        f'<circle cx="{rng.uniform(60, WIDTH-60):.0f}" cy="{rng.uniform(40, HEIGHT-70):.0f}" r="2" '
        f'fill="none" stroke="#bff3ff" stroke-width="1.2">'
        f'<animate attributeName="r" values="2;26" dur="5s" begin="{k*1.7:.1f}s" repeatCount="indefinite"/>'
        f'<animate attributeName="stroke-opacity" values=".6;0" dur="5s" begin="{k*1.7:.1f}s" repeatCount="indefinite"/></circle>'
        for k in range(5))
    pads = "".join(lily_pad(*p) for p in [
        (70, 52, 26, 20, True), (112, 92, 16, 130, False), (WIDTH - 90, 70, 30, 200, True),
        (WIDTH - 150, 40, 15, 300, False), (WIDTH - 60, 200, 20, 80, False)])
    pebbles = "".join(
        f'<ellipse cx="{rng.uniform(0, WIDTH):.0f}" cy="{rng.uniform(0, HEIGHT-50):.0f}" '
        f'rx="{rng.uniform(4, 11):.1f}" ry="{rng.uniform(3, 7):.1f}" fill="#0d3b52" opacity="{rng.uniform(.25, .55):.2f}"/>'
        for _ in range(45))
    weeds = "".join(
        f'<path d="M{x},{HEIGHT-50} q{rng.uniform(-14,14):.0f},-30 0,-{h:.0f}" stroke="#1d6b56" stroke-width="3" '
        f'fill="none" stroke-linecap="round" opacity=".7"><animateTransform attributeName="transform" type="rotate" '
        f'values="-4 {x} {HEIGHT-50};4 {x} {HEIGHT-50};-4 {x} {HEIGHT-50}" dur="{rng.uniform(3,6):.1f}s" repeatCount="indefinite"/></path>'
        for x, h in [(rng.uniform(20, WIDTH - 20), rng.uniform(25, 60)) for _ in range(14)])

    empty = ""
    if not fish:
        empty = (f'<text x="{WIDTH/2}" y="{HEIGHT/2-20}" text-anchor="middle" class="t" '
                 f'font-size="15" fill="#bff3ff" opacity=".8">The pond is quiet. Push a commit to add a koi 🐟</text>')

    caption = f"{len(fish_days)} koi · {total} contributions in the past year"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{user}'s koi pond: {caption}">
  <title>{user}'s koi pond</title>
  <style>.t{{font-family:'JetBrains Mono','Segoe UI',monospace}}</style>
  <defs>
    <radialGradient id="water" cx="50%" cy="40%" r="75%">
      <stop offset="0" stop-color="#1b6f8f"/><stop offset=".6" stop-color="#0f4c69"/><stop offset="1" stop-color="#082a3d"/>
    </radialGradient>
    <linearGradient id="shine" x1="0" x2="1">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#bff3ff" stop-opacity=".10"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="pond"><rect width="{WIDTH}" height="{HEIGHT}" rx="18"/></clipPath>
  </defs>
  <g clip-path="url(#pond)">
    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#water)"/>
    {pebbles}
    {weeds}
    {''.join(fish)}
    <rect x="-{WIDTH}" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#shine)">
      <animate attributeName="x" values="-{WIDTH};{WIDTH}" dur="9s" repeatCount="indefinite"/>
    </rect>
    {ripples}
    {pads}
    {empty}
    <rect y="{HEIGHT-44}" width="{WIDTH}" height="44" fill="#041a26" opacity=".72"/>
    <text x="20" y="{HEIGHT-17}" class="t" font-size="14" fill="#e2f6ff">🎏 {caption}</text>
    <text x="{WIDTH-20}" y="{HEIGHT-17}" class="t" font-size="12" fill="#7fb8cc" text-anchor="end">1 koi = 1 day you pushed · bigger = more commits</text>
  </g>
</svg>"""


def main():
    user = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "koi-pond.svg"
    token = os.environ.get("GITHUB_TOKEN")
    days, total = fetch_graphql(user, token) if token else fetch_public(user)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(build_svg(user, days, total))
    print(f"wrote {out}: {sum(1 for v in days.values() if v)} active days, {total} total")


if __name__ == "__main__":
    main()
