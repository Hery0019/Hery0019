#!/usr/bin/env python3
"""Draws the two terminal cards of the profile README.

  assets/boot.svg      a boot log that types itself once, then leaves a blinking cursor
  assets/neofetch.svg  a neofetch screen filled with live GitHub numbers

Standard library only, so the workflow needs no `pip install`. GITHUB_TOKEN is optional
(60 unauthenticated API calls an hour is enough for one local run).

    python3 scripts/geek.py            # both cards
    python3 scripts/geek.py --offline  # neofetch with placeholder numbers, no network
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("GH_USER", "Hery0019")
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# iamhery.dev's palette (the one already used by logo.svg, orbit-squares.svg, waving-robot.svg)
BG = "#15110E"
BAR = "#1E1814"
LINE = "#574D45"
TEXT = "#F4EEE5"
MUTED = "#A89B8E"
ACCENT = "#E25A44"  # latérite
OK = "#7FB685"
WARN = "#E8B04B"
INFO = "#6FA8C9"

FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
FS = 14       # font size
CW = 8.4      # forced advance of one character (0.6 em), enforced with textLength
LH = 22       # line height
PAD = 24
TITLE_H = 34


# ---------------------------------------------------------------------------- helpers

def text(x: float, y: float, s: str, fill: str = TEXT, cls: str = "", style: str = "", weight: str = "") -> str:
    """One run of monospace text whose width is exactly len(s) * CW in every font."""
    if not s:
        return ""
    attrs = f'x="{x:.1f}" y="{y:.1f}" fill="{fill}" textLength="{len(s) * CW:.1f}" lengthAdjust="spacingAndGlyphs"'
    if cls:
        attrs += f' class="{cls}"'
    if style:
        attrs += f' style="{style}"'
    if weight:
        attrs += f' font-weight="{weight}"'
    return f'<text {attrs} xml:space="preserve">{escape(s)}</text>'


def runs(x: float, y: float, parts: list[tuple[str, str]], **kw) -> str:
    """Several coloured runs on one line, each placed on the character grid."""
    out, col = [], 0
    for s, fill in parts:
        out.append(text(x + col * CW, y, s, fill, **kw))
        col += len(s)
    return "".join(out)


def window(w: int, h: int, title: str, body: str, style: str = "") -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<style>
text {{ font-family: {FONT}; font-size: {FS}px; }}
{style}
</style>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="{BG}" stroke="{LINE}"/>
<path d="M0.5 {TITLE_H}V10.5a10 10 0 0 1 10-10h{w - 21}a10 10 0 0 1 10 10V{TITLE_H}z" fill="{BAR}"/>
<line x1="0.5" y1="{TITLE_H}" x2="{w - 0.5}" y2="{TITLE_H}" stroke="{LINE}"/>
<circle cx="20" cy="17" r="6" fill="{ACCENT}"/><circle cx="40" cy="17" r="6" fill="{WARN}"/><circle cx="60" cy="17" r="6" fill="{OK}"/>
<text x="{w / 2}" y="22" fill="{MUTED}" text-anchor="middle" font-size="12">{escape(title)}</text>
{body}
</svg>
'''


# ---------------------------------------------------------------------------- boot.svg

PROMPT = [("hery", ACCENT), ("@", MUTED), ("madagascar", TEXT), (":", MUTED), ("~", INFO), ("$ ", MUTED)]
PROMPT_LEN = sum(len(s) for s, _ in PROMPT)

# ("type", command)  -> prompt, then the command typed one character at a time
# ("log", parts)     -> a whole line printed at once, like a boot log
BOOT = [
    ("type", "ssh hery@madagascar"),
    ("log", [("Connected to madagascar (UTC+3). Loading the engineer...", MUTED)]),
    ("log", [("[  ", MUTED), ("OK", OK), ("  ] ", MUTED), ("Reached target ", TEXT), ("coffee.target", ACCENT)]),
    ("log", [("[  ", MUTED), ("OK", OK), ("  ] ", MUTED), ("Started ", TEXT), ("postgresql.service", ACCENT), (" - the data lives here", MUTED)]),
    ("log", [("[  ", MUTED), ("OK", OK), ("  ] ", MUTED), ("Started ", TEXT), ("spring-boot.service", ACCENT), (" - Java backend, port 8080", MUTED)]),
    ("log", [("[  ", MUTED), ("OK", OK), ("  ] ", MUTED), ("Mounted ", TEXT), ("/home/hery/projects", ACCENT)]),
    ("log", [("[  ", MUTED), ("OK", OK), ("  ] ", MUTED), ("Loaded module ", TEXT), ("prompt_engineering.ko", ACCENT)]),
    ("log", [("[ ", MUTED), ("WARN", WARN), (" ] ", MUTED), ("free_time not found, continuing anyway", TEXT)]),
    ("log", [("[  ", MUTED), ("OK", OK), ("  ] ", MUTED), ("Reached target ", TEXT), ("open-for-freelance.target", ACCENT)]),
    ("type", "./hire --now"),
]

TYPE_SPEED = 0.055  # seconds per typed character
LOG_GAP = 0.28      # seconds between two log lines
PAUSE = 0.6         # after a typed command


def boot_svg() -> str:
    w = 860
    h = TITLE_H + PAD + LH * len(BOOT) + PAD - 6
    x0 = PAD
    t = 0.5
    body, style = [], [
        "@keyframes on { to { opacity: 1; } }",
        "@keyframes blink { 50% { opacity: 0; } }",
        ".l { opacity: 0; }",
        ".cur { opacity: 0; }",
    ]
    for i, (kind, payload) in enumerate(BOOT):
        y = TITLE_H + PAD + 10 + i * LH
        if kind == "log":
            body.append(f'<g class="l" style="animation: on .01s {t:.2f}s forwards">{runs(x0, y, payload)}</g>')
            t += LOG_GAP
            continue

        cmd = payload
        n = len(cmd)
        last = i == len(BOOT) - 1
        cmd_x = x0 + PROMPT_LEN * CW
        start, dur = t + .25, n * TYPE_SPEED
        # the cursor rides on the left edge of a background-coloured block that slides right in
        # one-character steps, uncovering the command; it then blinks (last line) or goes away
        after = f"blink 1s step-end {start + dur:.2f}s infinite" if last else f"off .01s {start + dur + PAUSE * .8:.2f}s forwards"
        body.append(f'<g class="l" style="animation: on .01s {t:.2f}s forwards">{runs(x0, y, PROMPT)}{text(cmd_x, y, cmd)}'
                    f'<g style="animation: k{i} {dur:.2f}s steps({n}, end) {start:.2f}s forwards">'
                    f'<rect x="{cmd_x:.1f}" y="{y - 15}" width="{(n + 2) * CW:.1f}" height="{LH}" fill="{BG}"/>'
                    f'<rect class="cur" x="{cmd_x:.1f}" y="{y - 14}" width="{CW:.1f}" height="18" fill="{ACCENT}" '
                    f'style="animation: on .01s {t:.2f}s forwards, {after}"/>'
                    f'</g></g>')
        style.append(f"@keyframes k{i} {{ to {{ transform: translateX({n * CW:.1f}px); }} }}")
        t = start + dur + PAUSE

    style.append("@keyframes off { to { opacity: 0; } }")
    style.append("@media (prefers-reduced-motion: reduce) { * { animation: none !important; } .l { opacity: 1; } .cur { opacity: 1; } }")
    return window(w, h, "hery@madagascar: ~ (boot)", "\n".join(body), "\n".join(style))


# ---------------------------------------------------------------------------- neofetch.svg

def diamonds(half: int = 8, rings: tuple[tuple[int, str], ...] = ((0, "o"), (3, "i"), (6, "a"))):
    """Nested ASCII diamonds, the shape of the iamhery.dev mark. Returns (line, colour mask) rows."""
    width = 2 * half + 2
    rows = []
    for r in range(2 * half):
        line, mask = [" "] * width, [" "] * width
        top = r < half
        d = r if top else 2 * half - 1 - r  # distance from the tip
        for inset, tag in rings:
            k = d - inset
            if k < 0:
                continue
            left, right = half - k, half + 1 + k
            line[left], line[right] = ("/", "\\") if top else ("\\", "/")
            mask[left] = mask[right] = tag
        rows.append(("".join(line), "".join(mask)))
    return rows


MARK = diamonds()
MARK_COLORS = {"o": TEXT, "i": ACCENT, "a": WARN, " ": TEXT}


def api(path: str):
    req = urllib.request.Request(f"https://api.github.com{path}", headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-readme-neofetch",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_stats() -> dict:
    user = api(f"/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]
    langs: dict[str, int] = {}
    for r in own:
        if r["size"] == 0 or r["name"] == USER:
            continue
        for lang, size in api(f"/repos/{USER}/{r['name']}/languages").items():
            langs[lang] = langs.get(lang, 0) + size
    try:
        commits = api(f"/search/commits?q=author:{USER}&per_page=1")["total_count"]
    except Exception:  # search can rate-limit; the card still renders
        commits = None
    return {
        "created": dt.datetime.fromisoformat(user["created_at"].replace("Z", "+00:00")),
        "repos": user["public_repos"],
        "followers": user["followers"],
        "stars": sum(r["stargazers_count"] for r in own),
        "commits": commits,
        "langs": sorted(langs.items(), key=lambda kv: -kv[1]),
    }


def offline_stats() -> dict:
    return {"created": dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc), "repos": 0, "followers": 0,
            "stars": 0, "commits": None, "langs": [("Java", 3), ("TypeScript", 2), ("C++", 1)]}


def uptime(since: dt.datetime, now: dt.datetime) -> str:
    days = (now - since).days
    y, rest = divmod(days, 365)
    m, d = divmod(rest, 30)
    parts = [f"{y} year{'s' * (y != 1)}"] if y else []
    # no days on purpose: the card (and its bot commit) changes at most once a month for this line
    parts += [f"{m} month{'s' * (m != 1)}"] if m or not y else []
    return ", ".join(parts)


def bar(share: float, width: int = 14) -> str:
    full = round(share * width)
    return "█" * full + "░" * (width - full)


def neofetch_svg(s: dict) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    total = sum(v for _, v in s["langs"]) or 1
    top = s["langs"][:4]

    info: list[list[tuple[str, str]]] = [
        [("hery", ACCENT), ("@", MUTED), ("madagascar", ACCENT)],
        [("-" * 15, LINE)],
    ]

    def row(key: str, val: str, val_fill: str = TEXT):
        info.append([(f"{key}: ", ACCENT), (val, val_fill)])

    row("OS", "Madagascar (Indian Ocean) x86_64")
    row("Host", "Antananarivo · remote worldwide")
    row("Kernel", "software engineer · backend & databases")
    row("Uptime", uptime(s["created"], now) + " on GitHub")
    row("Packages", f"{s['repos']} (repos) · {s['stars']} (stars) · {s['followers']} (followers)")
    if s["commits"] is not None:
        row("Commits", f"{s['commits']:,} public".replace(",", " "))
    row("Shell", "java · spring boot · nest · php")
    row("DE", "react · next.js · typescript · tailwind")
    row("Database", "postgresql · mysql · oracle")
    row("Locale", "fr_MG.UTF-8 · en_US.UTF-8")
    row("Status", "open for freelance · replies < 24 h", OK)
    info.append([])
    for lang, v in top:
        share = v / total
        info.append([(f"{lang:<11}", MUTED), (bar(share), ACCENT), (f" {share * 100:4.1f}%", MUTED)])
    info.append([])
    palette = [BG, ACCENT, OK, WARN, INFO, "#B07AA1", "#7FC4C0", TEXT]

    w = 860
    rows = max(len(info) + 1, len(MARK))
    h = TITLE_H + PAD + LH + rows * LH + PAD
    x_mark, x_info = PAD + 4, PAD + 4 + (len(MARK[0][0]) + 4) * CW
    y0 = TITLE_H + PAD + 10

    body = [runs(PAD, y0, PROMPT + [("neofetch", TEXT)])]
    top_mark = y0 + LH * 2
    for j, (line, mask) in enumerate(MARK):
        parts, cur, buf = [], mask[0], ""
        for ch, m in zip(line, mask):
            if m != cur:
                parts.append((buf, MARK_COLORS[cur]))
                cur, buf = m, ""
            buf += ch
        parts.append((buf, MARK_COLORS[cur]))
        body.append(runs(x_mark, top_mark + j * LH, parts, weight="700"))
    for j, parts in enumerate(info):
        body.append(runs(x_info, y0 + LH * (j + 1), parts))
    sq_y = y0 + LH * len(info) - 14
    for k, c in enumerate(palette):
        body.append(f'<rect x="{x_info + k * 3 * CW:.1f}" y="{sq_y}" width="{3 * CW:.1f}" height="18" fill="{c}"'
                    f'{f" stroke={chr(34)}{LINE}{chr(34)}" if c == BG else ""}/>')
    y_last = y0 + LH * (len(info) + 1) + (rows - len(info) - 1) * LH
    body.append(runs(PAD, y_last, PROMPT))
    body.append(f'<rect class="cur" x="{PAD + PROMPT_LEN * CW:.1f}" y="{y_last - 14}" width="{CW:.1f}" height="18" fill="{ACCENT}"/>')

    style = ("@keyframes blink { 50% { opacity: 0; } } .cur { animation: blink 1s step-end infinite; }"
             " @media (prefers-reduced-motion: reduce) { .cur { animation: none; } }")
    return window(w, h, "hery@madagascar: ~ (neofetch)", "\n".join(body), style)


# ---------------------------------------------------------------------------- main

def main() -> int:
    offline = "--offline" in sys.argv
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "boot.svg").write_text(boot_svg(), encoding="utf-8")
    stats = offline_stats() if offline else fetch_stats()
    (ASSETS / "neofetch.svg").write_text(neofetch_svg(stats), encoding="utf-8")
    print(f"wrote assets/boot.svg and assets/neofetch.svg ({'offline' if offline else 'live'} stats)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
