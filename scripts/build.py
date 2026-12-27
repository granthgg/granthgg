"""Draws every image on the profile from live GitHub data. Standard library only.

    GITHUB_TOKEN=... python3 scripts/build.py

Each image is written to assets/ in a dark and a light version. The snake comes from Platane/snk,
which the workflow runs first; it leaves build/snake-{dark,light}.svg for this script to frame.
"""
import collections
import datetime as dt
import json
import os
import pathlib
import re
import urllib.request
from html import escape

LOGIN = os.environ.get("PROFILE_LOGIN", "granthgg")
ROOT = pathlib.Path(__file__).resolve().parent.parent
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'DejaVu Sans Mono',monospace"
DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

# sprite, repository, name, description (one string per line, 29 characters at most)
PROJECTS = [
    ("ghost", "sshhh-lanchat", "sshhh-lanchat",
     ["Encrypted terminal chat for", "your Wi-Fi. One key swaps it", "for a fake build."]),
    ("sleepy", "Distracted-Drowsy-Driver-Detection", "Drowsy driver detection",
     ["Spots tired drivers, missing", "seatbelts and phone use in", "real time."]),
    ("hand", "ISL-Sign-Language-to-Speech-Translation-CNN", "Sign language to speech",
     ["Turns Indian Sign Language", "into speech in real time."]),
    ("cart", "Personalised-E-Commerce-Product-Recommendation", "E-commerce recommender",
     ["Suggests what to buy next.", "Flipkart GRiD 5.0 semi-final."]),
]

# sprite, label
BUTTONS = [("portfolio", "Portfolio"), ("linkedin", "LinkedIn"), ("x", "Twitter"), ("email", "Email"), ("lanchat", "lanchat"), ("paper", "IEEE paper")]

# White, greys and black only.
THEMES = {
    "dark": dict(bg="#0a0a0a", bar="#151515", line="#2e2e2e", panel="#1b1b1b", ink="#f5f5f5", mute="#9a9a9a", accent="#f5f5f5",
                 rest="#4d4d4d", paper="#e8e8e8", pixel="#0a0a0a", tile="#1f1f1f", on_tile="#f5f5f5", key="#f0f0f0", on_key="#0a0a0a",
                 ledge="#8c8c8c", ramp=["#1c1c1c", "#3d3d3d", "#636363", "#8f8f8f", "#bdbdbd"]),
    "light": dict(bg="#fafafa", bar="#ececec", line="#d4d4d4", panel="#efefef", ink="#0a0a0a", mute="#666666", accent="#0a0a0a",
                  rest="#bdbdbd", paper="#ededed", pixel="#0a0a0a", tile="#141414", on_tile="#fafafa", key="#141414", on_key="#fafafa",
                  ledge="#8c8c8c", ramp=["#e6e6e6", "#c4c4c4", "#9a9a9a", "#6b6b6b", "#3d3d3d"]),
}
INDIA = dt.timezone(dt.timedelta(hours=5, minutes=30))


def streaks(by_date, today):
    """Current and longest run of days with a contribution, each as (days, first, last).

    A quiet today does not end the current run yet.
    """
    best, start, day = (0, None, None), None, min(by_date)
    while day <= today:
        if by_date.get(day):
            start = start or day
            best = max(best, ((day - start).days + 1, start, day), key=lambda run: run[0])
        else:
            start = None
        day += dt.timedelta(days=1)
    last = today if by_date.get(today) else today - dt.timedelta(days=1)
    first = last
    while by_date.get(first):
        first -= dt.timedelta(days=1)
    length = (last - first).days
    return (length, first + dt.timedelta(days=1), last) if length else (0, None, None), best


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
        streak=streaks(by_date, dt.datetime.now(INDIA).date()),
        active=[day for day in sorted(by_date) if by_date[day]],
        latest=max(others, key=lambda r: r["pushedAt"]),
        by_name={r["name"]: r for r in repos},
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
{dots}{text(w / 2, 23, title, t["mute"], 13, anchor="middle", cls="wide")}{text(w / 2, 27, title, t["mute"], 26, anchor="middle", cls="narrow")}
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
        line(text(x, y, k, t["mute"]) + text(right, y, v, t["ink"], anchor="end")
             + f'<path d="M{a:.0f} {y - 4}H{b:.0f}" stroke="{t["mute"]}" opacity=".5" stroke-width="1.5" stroke-linecap="round" stroke-dasharray="0 7"/>')
        y += 26.5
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
    return frame(t, w, h, "habits", label, f'<g class="wide">{wide}</g><g class="narrow">{narrow}</g>', css)


def streak(t, d, today):
    w, h, (now, best), active = 880, 258, d["streak"], d["active"]
    full = lambda day: f"{day.day} {day:%b %Y}"
    brief = lambda day: f"{day.day} {day:%b}"
    span = lambda run, f: f(run[1]) if run[0] == 1 else f"{f(run[1])} \u2013 {f(run[2])}"
    idle = active[-1]
    columns = [
        ("Total contributions", f'{sum(d["week"]):,}', "", f"Since {full(active[0])}", "Total", f"since {active[0].year}"),
        ("Current streak", now[0], "day" if now[0] == 1 else "days",
         span(now, full) if now[0] else f"Last active {full(idle)}", "Current streak", span(now, brief) if now[0] else f"last {brief(idle)}"),
        ("Longest streak", best[0], "day" if best[0] == 1 else "days", span(best, full), "Longest streak", f"{best[1]:%b %Y}"),
    ]
    wide = f'<rect x="306" y="54" width="268" height="148" rx="8" fill="{t["panel"]}"/>'
    narrow = f'<rect x="300" y="50" width="280" height="194" rx="8" fill="{t["panel"]}"/>'
    for i, (label, number, unit, when, short, short_when) in enumerate(columns):
        cx = 163 + i * 277
        value = lambda size, small: (f'<text x="{{x}}" y="{{y}}" text-anchor="middle" font-weight="700" fill="{t["ink"]}" font-size="{size}">{number}'
                                     + (f'<tspan font-size="{small}" dx="{small // 3}">{unit}</tspan>' if unit else "") + "</text>")
        wide += (f'<g class="pop" style="animation-delay:{i * .12:.2f}s">' + text(cx, 88, label, t["mute"], 15, anchor="middle")
                 + value(46, 18).format(x=cx, y=142) + text(cx, 176, when, t["mute"], 13 if len(when) < 20 else 12, anchor="middle") + "</g>")
        cx = 152 + i * 288
        narrow += (text(cx, 92, short, t["mute"], 28, anchor="middle") + value(72, 30).format(x=cx, y=170)
                   + text(cx, 220, short_when, t["mute"], 25, anchor="middle"))
    wide += text(w / 2, 232, f"Updated {full(today)} \u00b7 GitHub contribution calendar", t["mute"], 12, anchor="middle")
    label = "; ".join(f"{c[0]}: {c[1]} {c[2]} ({c[3]})" for c in columns) + f". Updated {full(today)}."
    return frame(t, w, h, "streak", label, f'<g class="wide">{wide}</g><g class="narrow">{narrow}</g>',
                 ".pop{animation:pop .5s both}@keyframes pop{from{opacity:0;transform:translateY(6px)}}")


def nest(path, x, y, w, h):
    """Another SVG file, placed inside a card."""
    svg = path.read_text().strip()
    head = svg[:svg.index(">") + 1]
    box = re.search(r'viewBox="([^"]+)"', head)[1]
    return (f'<svg xmlns:xlink="http://www.w3.org/1999/xlink" x="{x}" y="{y}" width="{w}" height="{h}" viewBox="{box}" fill="none">'
            + svg[len(head):])


def sprites():
    """scripts/sprites.txt as {name: [path, path]}."""
    out = collections.defaultdict(list)
    for block in (ROOT / "scripts" / "sprites.txt").read_text().split("\n\n")[1:]:
        title, *lines = block.strip().split("\n")
        out[title.split()[0]].append("".join(
            f"M{m.start()} {y}.5h{len(m[0])}" for y, line in enumerate(lines) for m in re.finditer("#+", line)))
    return out


def project(t, frames, repo, name, lines, right_side):
    """Half-width card. Two sit side by side on a computer; on a phone each fills the row."""
    w, h, tile = 415, 152, 152
    art = "".join(f'<path class="f{i}" d="{d}"/>' for i, d in enumerate(frames))
    star = "M0-6.5 1.9-2.1 6.6-1.7 3 1.4 4.1 6 0 3.5-4.1 6-3 1.4-6.6-1.7-1.9-2.1z"
    x, language = tile + 18, (repo["primaryLanguage"] or {}).get("name", "").replace("Jupyter Notebook", "Jupyter")
    body = (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{t["bg"]}" stroke="{t["line"]}"/>'
            f'<path d="M{tile} 1V{h - 1}H10.5a9.5 9.5 0 0 1-9.5-9.5V10.5A9.5 9.5 0 0 1 10.5 1z" fill="{t["tile"]}"/>'
            f'<g transform="translate(20 20) scale(7)" stroke="{t["on_tile"]}" stroke-width="1.02" shape-rendering="crispEdges">{art}</g>'
            + text(x, 35, name, t["ink"], 16, 700)
            + "".join(text(x, 60 + i * 19, line, t["mute"], 13) for i, line in enumerate(lines))
            + f'<circle cx="{x + 5}" cy="{h - 22.5}" r="5" fill="{t["accent"]}"/>' + text(x + 17, h - 18, language, t["ink"], 13)
            + f'<path transform="translate({w - 46} {h - 23})" d="{star}" fill="{t["accent"]}"/>' + text(w - 34, h - 18, repo["stargazerCount"], t["ink"], 13))
    shift = "translateX(5px)" if right_side else "none"
    label = f'{name}: {" ".join(lines)} {language}, {repo["stargazerCount"]} stars.'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 160" width="420" height="160" role="img" aria-label="{escape(label)}" font-family="{MONO}">
<style>text{{white-space:pre}}.slot{{transform:{shift}}}@media(max-width:400px){{.slot{{transform:scale(1.012)}}}}.f0{{animation:a 1.8s steps(1) infinite}}.f1{{animation:b 1.8s steps(1) infinite;opacity:0}}@keyframes a{{50%{{opacity:0}}}}@keyframes b{{50%{{opacity:1}}}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<g class="slot">{body}</g>
</svg>
'''


def button(t, sprite, label, i):
    """An arcade-style key. The icons hop one after another."""
    w, h, size = 136, 46, 13
    x = (w - (24 + 9 + len(label) * 7.8)) / 2
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(label)}" font-family="{MONO}">
<style>.hop{{animation:hop 5s {i * .14:.2f}s infinite}}@keyframes hop{{0%,6%,100%{{transform:none}}3%{{transform:translateY(-5px)}}}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect y="5" width="{w}" height="{h - 5}" rx="8" fill="{t["ledge"]}"/><rect width="{w}" height="{h - 5}" rx="8" fill="{t["key"]}"/>
<g class="hop"><path transform="translate({x:.1f} 8.5) scale(2)" d="{sprites()[sprite][0]}" stroke="{t["on_key"]}" stroke-width="1.02" shape-rendering="crispEdges"/></g>
{text(f"{x + 33:.1f}", 25, label, t["on_key"], size, 700)}
</svg>
'''


if __name__ == "__main__":
    data, now = fetch(), dt.datetime.now(INDIA).date()
    for name, theme in THEMES.items():
        (ROOT / "assets" / f"terminal-{name}.svg").write_text(terminal(theme, data, now))
        (ROOT / "assets" / f"habits-{name}.svg").write_text(habits(theme, data))
        (ROOT / "assets" / f"streak-{name}.svg").write_text(streak(theme, data, now))
        (ROOT / "assets" / f"stack-{name}.svg").write_text(frame(
            theme, 880, 142, "stack", "Python, PyTorch, TensorFlow, OpenCV, scikit-learn, FastAPI, Flask, PostgreSQL, Docker, Azure, AWS, Go, Flutter and Git",
            nest(ROOT / "scripts" / f"icons-{name}.svg", 28, 64, 824, 50.8)))
        snake = ROOT / "build" / f"snake-{name}.svg"
        if snake.exists():
            (ROOT / "assets" / f"snake-{name}.svg").write_text(frame(
                theme, 880, 224, "snake", "A snake eating the squares of the GitHub contribution graph", nest(snake, 22, 34, 836, 182.4)))
        for i, (sprite, label) in enumerate(BUTTONS):
            (ROOT / "assets" / f"button-{sprite}-{name}.svg").write_text(button(theme, sprite, label, i))
        for i, (sprite, repo, title, lines) in enumerate(PROJECTS):
            (ROOT / "assets" / f"project-{i + 1}-{name}.svg").write_text(
                project(theme, sprites()[sprite], data["by_name"][repo], title, lines, i % 2 == 1))
    print({k: str(v) for k, v in data.items() if k not in ("by_name", "active")})
