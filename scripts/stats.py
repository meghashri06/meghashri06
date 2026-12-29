"""Draws stats.svg from live GitHub data. Run every 30 minutes by .github/workflows/stats.yml."""
import datetime as dt, html, json, math, os, sys, urllib.request

USER = "meghashri06"
INK, DEEP, ROSE, PEACH, TXT, MUT = "#0a1030", "#1a1048", "#ff8fc7", "#ffd1a8", "#f7f3ff", "#aab0dd"
PALETTE = [ROSE, PEACH, "#7b6cf6", "#5eead4", "#f7d354", MUT]
S, M = "Georgia,'Times New Roman',serif", "ui-monospace,Consolas,Menlo,monospace"

QUERY = """query($login:String!){user(login:$login){
 followers{totalCount}
 contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
 repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC){totalCount nodes{
  name isFork stargazerCount forkCount
  languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": USER})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        sys.exit(str(out["errors"]))
    return out["data"]["user"]


def t(x, y, s, size, fill=TXT, font=S, extra=""):
    return f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" fill="{fill}" {extra}>{html.escape(str(s))}</text>'


def panel(x, y, w, h):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="#fff" fill-opacity=".05" stroke="{ROSE}" stroke-opacity=".35"/>'


def head(x, y, small, big):
    return t(x + 24, y + 34, small, 13, MUT, M, 'letter-spacing="3"') + t(x + 24, y + 68, big, 27, TXT, S, 'font-style="italic"')


def render(u):
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    repos = u["repositories"]["nodes"]
    own = [r for r in repos if not r["isFork"] and r["name"].lower() != USER]
    out = [f'<rect width="1200" height="800" rx="22" fill="url(#bg)"/>']

    tiles = [("CONTRIBUTIONS", cal["totalContributions"], "last 12 months"),
             ("PUBLIC REPOS", u["repositories"]["totalCount"], "on GitHub"),
             ("ACTIVE DAYS", sum(d["contributionCount"] > 0 for d in days), "last 12 months")]
    # Stars and followers appear once there is something to show.
    for label, value, note in [("STARS", sum(r["stargazerCount"] for r in repos), "across my repos"),
                               ("FOLLOWERS", u["followers"]["totalCount"], "on GitHub")]:
        if value:
            tiles.append((label, value, note))
    w = (1152 - 16 * (len(tiles) - 1)) / len(tiles)
    for i, (label, value, note) in enumerate(tiles):
        x = 24 + i * (w + 16)
        out.append(panel(x, 24, w, 130) + t(x + 22, 58, label, 13, MUT, M, 'letter-spacing="3"')
                   + t(x + 20, 112, value, 48, PEACH, S, 'font-style="italic"') + t(x + 22, 138, note, 14, MUT))

    # contributions per day, last 30 days
    last = days[-30:]
    top = max(1, max(d["contributionCount"] for d in last))
    pts = [(70 + i * 490 / max(1, len(last) - 1), 430 - d["contributionCount"] / top * 160) for i, d in enumerate(last)]
    line = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    out.append(panel(24, 172, 568, 300) + head(24, 172, "ACTIVITY · LAST 30 DAYS", "Contributions per day"))
    out.append(t(52, 275, top, 13, MUT, M) + t(52, 435, 0, 13, MUT, M))
    out.append(f'<path d="{line}L560 430L70 430Z" fill="{ROSE}" fill-opacity=".18"/>'
               f'<path d="{line}" fill="none" stroke="{ROSE}" stroke-width="3" pathLength="100" stroke-dasharray="100">'
               f'<animate attributeName="stroke-dashoffset" from="100" to="0" dur="3s" fill="freeze"/></path>')
    for i in (0, len(last) // 2, len(last) - 1):
        day = dt.date.fromisoformat(last[i]["date"])
        out.append(t(pts[i][0], 456, f"{day:%b} {day.day}", 13, MUT, M, 'text-anchor="middle"'))

    # contributions per month
    months = {}
    for d in days:
        months[d["date"][:7]] = months.get(d["date"][:7], 0) + d["contributionCount"]
    items = list(months.items())[-12:]
    peak = max(1, max(v for _, v in items))
    out.append(panel(608, 172, 568, 300) + head(608, 172, "CONSISTENCY · BY MONTH", "My year so far"))
    for i, (key, v) in enumerate(items):
        x, h = 640 + i * 43, v / peak * 140
        out.append(f'<rect x="{x}" y="{430 - h:.1f}" width="26" height="{max(h, 2):.1f}" rx="4" fill="{PEACH}"/>')
        out.append(t(x + 13, 456, dt.date.fromisoformat(key + "-01").strftime("%b"), 12, MUT, M, 'text-anchor="middle"'))
        if v:
            out.append(t(x + 13, 422 - h, v, 12, TXT, M, 'text-anchor="middle"'))

    # languages by bytes, own repositories only
    size = {}
    for r in own:
        for e in r["languages"]["edges"]:
            size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    ranked = sorted(size.items(), key=lambda kv: -kv[1])
    if len(ranked) > 6:
        ranked = ranked[:5] + [("Other", sum(v for _, v in ranked[5:]))]
    total = sum(v for _, v in ranked)
    out.append(panel(24, 490, 1152, 286) + head(24, 490, "CODE · BY BYTES", "Languages I build in"))
    offset = 0
    for i, (name, v) in enumerate(ranked):
        share = v / total * 100
        out.append(f'<circle cx="220" cy="668" r="72" fill="none" stroke="{PALETTE[i]}" stroke-width="28" pathLength="100" '
                   f'stroke-dasharray="{share:.2f} {100 - share:.2f}" stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 220 668)"/>')
        offset += share
        x, y = 420 + 360 * (i // 3), 620 + 46 * (i % 3)
        out.append(f'<rect x="{x}" y="{y - 14}" width="16" height="16" rx="4" fill="{PALETTE[i]}"/>')
        out.append(t(x + 28, y, name, 21) + t(x + 270, y, f"{share:.0f}%", 17, MUT, M, 'text-anchor="end"'))
    out.append(t(220, 678, len(size), 34, TXT, S, 'text-anchor="middle" font-style="italic"'))

    label = f"GitHub statistics: {cal['totalContributions']} contributions in the last 12 months"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 800" width="1200" height="800" role="img" aria-label="{label}">'
            f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{DEEP}"/>'
            f'<stop offset=".55" stop-color="{INK}"/><stop offset="1" stop-color="#2b1248"/></linearGradient></defs>'
            + "".join(out) + "</svg>")


if __name__ == "__main__":
    svg = render(fetch())
    with open("stats.svg", "w", encoding="utf-8") as f:
        f.write(svg)
