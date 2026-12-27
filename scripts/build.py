"""Draws the profile cards from live GitHub data. Standard library only.

    GITHUB_TOKEN=... python3 scripts/build.py

Writes assets/terminal-{dark,light}.svg and assets/habits-{dark,light}.svg.
"""
import collections
import datetime as dt
import json
import os
import pathlib
import urllib.request
from html import escape

LOGIN = os.environ.get("PROFILE_LOGIN", "granthgg")
ROOT = pathlib.Path(__file__).resolve().parent.parent
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'DejaVu Sans Mono',monospace"
DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

THEMES = {
    "dark": dict(bg="#0b0d10", bar="#15191d", line="#2a3035", ink="#eef0ec", mute="#9aa39d", accent="#7c8dff",
                 rest="#3a4490", paper="#7c8dff", pixel="#0b0d10", ramp=["#1b2027", "#2b3372", "#4450b5", "#6272f0", "#a3afff"]),
    "light": dict(bg="#f7f8f5", bar="#e9ece6", line="#cfd5cd", ink="#0b0d10", mute="#5e6762", accent="#2440f5",
                  rest="#b4bffa", paper="#eef0ec", pixel="#1a2fc0", ramp=["#e2e5e0", "#c3ccfc", "#8c9bf9", "#5369f7", "#2440f5"]),
}


def streaks(by_date, today):
    """Current and longest run of days with a contribution. A quiet today does not end the current run yet."""
    longest = run = 0
    day = min(by_date)
    while day <= today:
        run = run + 1 if by_date.get(day) else 0
        longest = max(longest, run)
        day += dt.timedelta(days=1)
    day, current = today if by_date.get(today) else today - dt.timedelta(days=1), 0
    while by_date.get(day):
        current += 1
        day -= dt.timedelta(days=1)
    return current, longest


def fetch():
    this_year = dt.date.today().year
    years = " ".join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z")'
        "{contributionCalendar{weeks{contributionDays{date weekday contributionCount}}}}"
        for y in range(2020, this_year + 1))
    query = ('query($login:String!){user(login:$login){createdAt followers{totalCount} '
             "repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC)"
             "{totalCount nodes{name stargazerCount pushedAt primaryLanguage{name}}} " + years + "}}")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": {"login": LOGIN}}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    user = body["data"]["user"]

    per_day = collections.Counter()
    by_date = {}
    for y in range(2020, this_year + 1):
        for week in user[f"y{y}"]["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                per_day[day["weekday"]] += day["contributionCount"]
                by_date[dt.date.fromisoformat(day["date"])] = day["contributionCount"]
    repos = user["repositories"]["nodes"]
    others = [r for r in repos if r["name"] != LOGIN]
    return dict(
        created=dt.date.fromisoformat(user["createdAt"][:10]),
        followers=user["followers"]["totalCount"],
        repos=user["repositories"]["totalCount"],
        stars=sum(r["stargazerCount"] for r in repos),
        week=[per_day[i] for i in range(7)],
        streak=streaks(by_date, dt.datetime.now(dt.timezone.utc).date()),
        latest=max(others, key=lambda r: r["pushedAt"]),
        languages=collections.Counter(
            r["primaryLanguage"]["name"].replace("Jupyter Notebook", "Jupyter") for r in repos if r["primaryLanguage"]))


def age(start, today):
    years, months, days = today.year - start.year, today.month - start.month, today.day - start.day
    if days < 0:
        months -= 1
        days += max((today.replace(day=1) - dt.timedelta(days=1)).day, start.day)
    if months < 0:
        years, months = years - 1, months + 12
    return ", ".join(f"{n} {unit}{'' if n == 1 else 's'}" for n, unit in ((years, "year"), (months, "month"), (days, "day")) if n)


def text(x, y, s, fill, size=15, weight=400, anchor="start", cls=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}"{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{escape(str(s))}</text>')


def frame(t, w, h, title, label, body, css=""):
    dots = "".join(f'<circle cx="{22 + i * 18}" cy="18" r="5" fill="{t["mute"]}" opacity=".55"/>' for i in range(3))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(label)}" font-family="{MONO}">
<style>text{{white-space:pre}}.narrow{{display:none}}@media(max-width:560px){{.wide{{display:none}}.narrow{{display:inline}}}}{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{t["bg"]}" stroke="{t["line"]}"/>
<path d="M.5 36V10.5a10 10 0 0 1 10-10H{w - 10.5}a10 10 0 0 1 10 10V36z" fill="{t["bar"]}" stroke="{t["line"]}"/>
{dots}{text(w / 2, 23, title, t["mute"], 13, anchor="middle")}
{body}
</svg>
'''


def terminal(t, d, today):
    w, h, px, top = 880, 456, 3, 64
    portrait = (ROOT / "scripts" / "portrait.txt").read_text().strip()
    pic = (f'<g transform="translate(28 {top})"><rect width="{100 * px}" height="{120 * px}" fill="{t["paper"]}"/>'
           f'<path transform="scale({px})" d="{portrait}" stroke="{t["pixel"]}" stroke-width="1.04" shape-rendering="crispEdges"/>'
           # the picture loads from the top down, one block of rows at a time
           + "".join(f'<rect class="load" style="animation-delay:{i * .11:.2f}s" y="{i * 30}" width="{100 * px}" height="31" fill="{t["bg"]}" opacity="0"/>' for i in range(12))
           + "</g>")
    x, right = 364, w - 28
    contributions = sum(d["week"])
    rows = [
        ("Host", "Navikenz"),
        ("Role", "Software Engineer, Data & AI"),
        ("Uptime", age(d["created"], today)),
        ("Agents", "LangGraph, LangChain, MCP, RAG"),
        ("Models", "PyTorch, TensorFlow, YOLOv8"),
        ("Backend", "Python, FastAPI, PostgreSQL"),
        None,
        ("Repos", f'{d["repos"]} public'),
        ("Stars", d["stars"]),
        ("Contributions", f"{contributions:,}"),
        ("Streak", f'{d["streak"][0]} now, {d["streak"][1]} days best'),
        ("Busiest day", DAYS[max(range(7), key=lambda i: d["week"][i])]),
        ("Last push", d["latest"]["name"]),
    ]
    out, y, n = [], top + 14, 0

    def line(s):
        nonlocal n
        out.append(f'<g class="row" style="animation-delay:{.25 + n * .11:.2f}s">{s}</g>')
        n += 1

    line(text(x, y, "granth@github", t["accent"], 17, 700) + text(right, y, "~ $ neofetch", t["mute"], 13, anchor="end"))
    y += 12
    line(f'<path d="M{x} {y}H{right}" stroke="{t["line"]}"/>')
    y += 24
    for row in rows:
        if row is None:
            line(f'<path d="M{x} {y - 9}H{right}" stroke="{t["line"]}"/>')
            y += 16
            continue
        k, v = row
        a, b = x + len(k) * 9.1 + 10, right - len(str(v)) * 9.1 - 10
        line(text(x, y, k, t["accent"]) + text(right, y, v, t["ink"], anchor="end")
             + f'<path d="M{a:.0f} {y - 4}H{b:.0f}" stroke="{t["mute"]}" opacity=".5" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="0 7"/>')
        y += 24.5
    y = top + 120 * px
    line("".join(f'<rect x="{x + i * 30}" y="{y - 14}" width="30" height="14" fill="{c}"/>' for i, c in enumerate(t["ramp"] + [t["ink"]]))
         + f'<rect class="cursor" x="{right - 10}" y="{y - 16}" width="10" height="18" fill="{t["accent"]}"/>')

    # A phone shows this card about 350px wide, so it gets four large figures instead of the small rows.
    small = [text(x, top + 40, "granth@github", t["accent"], 40, 700)]
    for i, (v, k) in enumerate([(f"{contributions:,}", "contributions"), (d["stars"], "stars"), (d["repos"], "public repos")]):
        yy = top + 132 + i * 104
        small.append(text(x, yy, v, t["ink"], 60, 700) + text(x, yy + 34, k, t["mute"], 30))
    css = (".row{animation:in .3s both}@keyframes in{from{opacity:0}}"
           ".load{animation:load .01s both reverse}@keyframes load{from{opacity:0}to{opacity:1}}"
           ".cursor{animation:blink 1.1s steps(1) infinite}@keyframes blink{50%{opacity:0}}")
    label = f"Pixel portrait of Granth Gaurav. {contributions} contributions, {d['stars']} stars, {d['repos']} public repositories."
    return frame(t, w, h, "granth@github: ~", label, f'{pic}<g class="wide">{"".join(out)}</g><g class="narrow">{"".join(small)}</g>', css)


def habits(t, d):
    w, h = 880, 268
    week, peak = d["week"], max(d["week"]) or 1
    top_day = week.index(peak) if peak in week else 0

    def columns(x0, x1, size, short):
        base, room, step = 224, 224 - 116 - size * .5, (x1 - x0) / 7
        s = f'<path d="M{x0} {base + .5}H{x1}" stroke="{t["line"]}"/>'
        for i, v in enumerate(week):
            cx, bh = x0 + step * (i + .5), max(room * v / peak, 4 if v else 0)
            if bh:
                s += (f'<path class="grow" style="animation-delay:{i * .07:.2f}s;transform-origin:0 {base}px" fill="{t["accent"] if i == top_day else t["rest"]}" '
                      f'd="M{cx - 12:.1f} {base}v{-bh + 4:.1f}a4 4 0 0 1 4-4h16a4 4 0 0 1 4 4V{base}z"/>')
            if i == top_day:
                s += text(f"{cx:.1f}", f"{base - bh - 9:.1f}", v, t["ink"], size, 700, "middle")
            s += text(f"{cx:.1f}", base + size + 8, DAYS[i][:short], t["ink"] if i == top_day else t["mute"], size, anchor="middle")
        return s

    langs = d["languages"].most_common(6)
    most = langs[0][1] if langs else 1
    bars, bx, y = "", 640, 112
    for i, (name, count) in enumerate(langs):
        bw = max((w - 28 - 34 - bx) * count / most, 6)
        bars += (text(bx - 14, y + 11, name, t["ink"], 14, anchor="end")
                 + f'<path class="slide" style="animation-delay:{i * .07:.2f}s;transform-origin:{bx}px 0" fill="{t["accent"]}" d="M{bx} {y}h{bw - 4:.1f}a4 4 0 0 1 4 4v4a4 4 0 0 1-4 4H{bx}z"/>'
                 + text(f"{bx + bw + 9:.1f}", y + 11, count, t["mute"], 14))
        y += 23
    head = lambda x, s, sub: text(x, 68, s, t["ink"], 17, 700) + text(x, 90, sub, t["mute"], 13)
    wide = (head(28, f"{DAYS[top_day]} is for shipping", "Contributions by day of the week, since 2020") + columns(28, 470, 13, 3)
            + head(530, "What I reach for", "Public repos by main language") + bars)
    narrow = text(28, 82, f"{DAYS[top_day]} is for shipping", t["ink"], 34, 700) + columns(28, 852, 28, 3)
    css = (".grow{animation:grow .6s cubic-bezier(.2,.8,.2,1) both}@keyframes grow{from{transform:scaleY(0)}}"
           ".slide{animation:slide .6s cubic-bezier(.2,.8,.2,1) both}@keyframes slide{from{transform:scaleX(0)}}")
    label = ("Contributions by weekday: " + ", ".join(f"{DAYS[i]} {v}" for i, v in enumerate(week))
             + ". Public repositories by main language: " + ", ".join(f"{k} {v}" for k, v in langs) + ".")
    return frame(t, w, h, "git log --all | sort | uniq -c", label, f'<g class="wide">{wide}</g><g class="narrow">{narrow}</g>', css)


if __name__ == "__main__":
    data, now = fetch(), dt.datetime.now(dt.timezone.utc).date()
    for name, theme in THEMES.items():
        (ROOT / "assets" / f"terminal-{name}.svg").write_text(terminal(theme, data, now))
        (ROOT / "assets" / f"habits-{name}.svg").write_text(habits(theme, data))
    print({k: str(v) for k, v in data.items()})
