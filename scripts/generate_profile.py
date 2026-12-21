#!/usr/bin/env python3
"""Generates assets/profile.svg (animated, full-page profile card) from LIVE GitHub data.
Runs daily in GitHub Actions. Standard library only.
Usage:  python scripts/generate_profile.py            (needs GH_TOKEN / GITHUB_TOKEN)
        python scripts/generate_profile.py --sample   (offline preview with fake data)"""
import os, sys, json, math, random, re, datetime as dt, urllib.request
from html import escape as esc

USER = os.environ.get("PROFILE_USER") or (os.environ.get("GITHUB_REPOSITORY", "Shoubhik95/x").split("/")[0])
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "profile.svg")
README = os.path.join(ROOT, "README.md")
LANG_COLORS = {"C#": "#a855f7", "C++": "#3b82f6", "Python": "#facc15", "HLSL": "#8b5cf6", "ShaderLab": "#6d28d9",
               "GLSL": "#4ade80", "JavaScript": "#fde047", "HTML": "#f97316", "CSS": "#38bdf8", "C": "#94a3b8",
               "TypeScript": "#60a5fa", "Java": "#fb923c", "Shell": "#86efac"}

# ---------------------------------------------------------------- data
QUERY = """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
 followers{totalCount}
 repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){totalCount
  nodes{stargazerCount languages(first:6,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
 contributionsCollection(from:$from,to:$to){totalCommitContributions
  contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}"""

def fetch():
    token = os.environ.get("GH_PAT") or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("No GH_TOKEN / GITHUB_TOKEN set")
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).replace(microsecond=0)
    body = json.dumps({"query": QUERY, "variables": {"login": USER, "from": (now - dt.timedelta(days=364)).isoformat() + "Z", "to": now.isoformat() + "Z"}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body, {"Authorization": "bearer " + token, "Content-Type": "application/json", "User-Agent": "profile-generator"})
    with urllib.request.urlopen(req, timeout=60) as r:
        j = json.load(r)
    if "errors" in j or not j.get("data", {}).get("user"):
        sys.exit("GraphQL error: " + json.dumps(j)[:500])
    u = j["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    langs = {}
    stars = 0
    for n in u["repositories"]["nodes"]:
        stars += n["stargazerCount"]
        for e in n["languages"]["edges"]:
            c = langs.setdefault(e["node"]["name"], [0, e["node"]["color"] or LANG_COLORS.get(e["node"]["name"], "#8b5cf6")])
            c[0] += e["size"]
    return dict(days=days, weeks=cal["weeks"], total=cal["totalContributions"], commits=u["contributionsCollection"]["totalCommitContributions"],
                repos=u["repositories"]["totalCount"], stars=stars, followers=u["followers"]["totalCount"], langs=langs)

def sample():
    random.seed(3)
    start = dt.date.today() - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    weeks, days = [], []
    d = start
    while d <= dt.date.today():
        wk = []
        for i in range(7):
            c = 0 if d > dt.date.today() else (random.choice([0, 0, 0, 1, 2, 3, 5, 8]) if random.random() < 0.5 else 0)
            x = dict(date=d.isoformat(), contributionCount=c, weekday=i)
            wk.append(x); days.append(x); d += dt.timedelta(days=1)
        weeks.append(dict(contributionDays=wk))
    return dict(days=days, weeks=weeks, total=sum(x["contributionCount"] for x in days), commits=107, repos=15, stars=3, followers=5,
                langs={"C#": [450, "#a855f7"], "C++": [260, "#3b82f6"], "HLSL": [120, "#8b5cf6"], "ShaderLab": [80, "#6d28d9"], "Python": [60, "#facc15"]})

def streaks(days):
    counts = [d["contributionCount"] for d in days if d["date"] <= dt.date.today().isoformat()]
    longest = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    cur, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0: i -= 1
    while i >= 0 and counts[i] > 0:
        cur += 1; i -= 1
    return cur, longest

# ---------------------------------------------------------------- drawing
o = []
a = o.append
W, H = 1000, 1980

def card(x, y, w, h, r=18, fill="url(#card)"):
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="url(#edge)" stroke-width="1.2"/>')

def title(x, y, t, sub=None):
    a(f'<rect x="{x}" y="{y-14}" width="4" height="18" rx="2" fill="url(#acc)"/><text x="{x+14}" y="{y}" font-size="15" font-weight="700" fill="#fff" letter-spacing="1.2">{esc(t)}</text>')
    if sub: a(f'<text x="{x+14}" y="{y+17}" font-size="11" fill="#8f89b8">{esc(sub)}</text>')

def pill(x, y, w, t, fs=11, col="#d8ccff", dot=None):
    a(f'<rect x="{x}" y="{y}" width="{w}" height="24" rx="12" fill="#8b5cf6" fill-opacity="0.14" stroke="#a78bfa" stroke-opacity="0.45"/>')
    if dot: a(f'<circle cx="{x+13}" cy="{y+12}" r="3.5" fill="{dot}"><animate attributeName="opacity" values="1;0.25;1" dur="1.8s" repeatCount="indefinite"/></circle>')
    a(f'<text x="{x+(24 if dot else w/2)}" y="{y+16}" font-size="{fs}" fill="{col}" {"" if dot else "text-anchor=\"middle\""}>{esc(t)}</text>')

def build(d):
    today = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime("%d %b %Y")
    cur, longest = streaks(d["days"])
    a(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="'Segoe UI','Inter',Arial,Helvetica,sans-serif">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0.5" y2="1"><stop offset="0" stop-color="#080818"/><stop offset="0.45" stop-color="#100b2e"/><stop offset="1" stop-color="#090717"/></linearGradient>
<radialGradient id="orb" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#7c3aed" stop-opacity="0.38"/><stop offset="1" stop-color="#7c3aed" stop-opacity="0"/></radialGradient>
<radialGradient id="orb2" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#22d3ee" stop-opacity="0.16"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0"/></radialGradient>
<linearGradient id="card" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#17133f" stop-opacity="0.92"/><stop offset="1" stop-color="#0d0b28" stop-opacity="0.95"/></linearGradient>
<linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8b5cf6" stop-opacity="0.65"/><stop offset="0.5" stop-color="#8b5cf6" stop-opacity="0.18"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0.45"/></linearGradient>
<linearGradient id="acc" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#22d3ee"/></linearGradient>
<linearGradient id="btn" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7c3aed"/><stop offset="1" stop-color="#6366f1"/></linearGradient>
<linearGradient id="bar" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7c3aed"/><stop offset="1" stop-color="#22d3ee"/></linearGradient>
<linearGradient id="name" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff"/><stop offset="0.5" stop-color="#c4b5fd"/><stop offset="1" stop-color="#67e8f9"/>
 <animateTransform attributeName="gradientTransform" type="translate" values="-0.5 0;0.5 0;-0.5 0" dur="7s" repeatCount="indefinite"/></linearGradient>
<linearGradient id="fadeL" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#080818" stop-opacity="0.96"/><stop offset="0.55" stop-color="#080818" stop-opacity="0.55"/><stop offset="1" stop-color="#080818" stop-opacity="0"/></linearGradient>
<linearGradient id="m1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#32447f"/><stop offset="1" stop-color="#111a3d"/></linearGradient>
<linearGradient id="m2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f6a68"/><stop offset="1" stop-color="#0a2a2e"/></linearGradient>
<linearGradient id="jung" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#34887a"/><stop offset="1" stop-color="#0b2a22"/></linearGradient>
<linearGradient id="camp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f0a35c"/><stop offset="1" stop-color="#3a2a22"/></linearGradient>
<linearGradient id="hor" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6a1020"/><stop offset="1" stop-color="#0d0508"/></linearGradient>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b1450"/><stop offset="0.7" stop-color="#6b2d5c"/><stop offset="1" stop-color="#e0773a"/></linearGradient>
<clipPath id="heroclip"><rect x="24" y="64" width="952" height="316" rx="22"/></clipPath>
<clipPath id="curclip"><rect x="506" y="1218" width="470" height="236" rx="18"/></clipPath>
<clipPath id="cardclip0"><rect x="48" y="756" width="290" height="230" rx="14"/></clipPath>
<clipPath id="cardclip1"><rect x="355" y="756" width="290" height="230" rx="14"/></clipPath>
<clipPath id="cardclip2"><rect x="662" y="756" width="290" height="230" rx="14"/></clipPath>
</defs>
<rect width="{W}" height="{H}" fill="url(#bg)"/>
<circle cx="150" cy="520" r="300" fill="url(#orb)"><animate attributeName="cx" values="150;230;150" dur="16s" repeatCount="indefinite"/></circle>
<circle cx="880" cy="1180" r="320" fill="url(#orb)"><animate attributeName="cy" values="1180;1090;1180" dur="18s" repeatCount="indefinite"/></circle>
<circle cx="820" cy="260" r="260" fill="url(#orb2)"/><circle cx="160" cy="1700" r="260" fill="url(#orb2)"/>''')
    rnd = random.Random(11)
    for _ in range(55):
        a(f'<circle cx="{rnd.randint(8,992)}" cy="{rnd.randint(8,H-8)}" r="{rnd.choice([0.7,1,1.3])}" fill="#fff"><animate attributeName="opacity" values="0.05;0.75;0.05" dur="{rnd.uniform(2.5,6.5):.1f}s" begin="{rnd.uniform(0,5):.1f}s" repeatCount="indefinite"/></circle>')

    # ---- top bar
    a('<rect x="36" y="16" width="34" height="26" rx="9" fill="none" stroke="url(#acc)" stroke-width="2"/><circle cx="47" cy="29" r="2.4" fill="#a78bfa"/><circle cx="59" cy="29" r="2.4" fill="#67e8f9"/>')
    a('<text x="82" y="27" font-size="15" font-weight="700" fill="#fff" letter-spacing="0.6">SHOUBHIK BHATTACHARYA</text><text x="82" y="42" font-size="8.5" fill="#8f89b8" letter-spacing="1.2">INDIE GAME DEVELOPER · TECHNICAL ARTIST</text>')
    pill(760, 17, 216, "Open to internships", 12, "#d8ffe8", "#22c55e")

    # ---- hero
    card(24, 64, 952, 316, 22, "#0a0a22")
    a('<g clip-path="url(#heroclip)"><rect x="24" y="64" width="952" height="316" fill="#0a0a22"/>')
    a('<circle cx="720" cy="170" r="210" fill="url(#orb)"><animate attributeName="opacity" values="0.55;1;0.55" dur="6s" repeatCount="indefinite"/></circle>')
    a('<circle cx="842" cy="118" r="30" fill="#ece8ff" opacity="0.92"><animate attributeName="r" values="30;32;30" dur="6s" repeatCount="indefinite"/></circle>')
    a('<polygon points="380,380 500,214 590,290 700,150 800,270 880,196 976,300 976,380" fill="url(#m1)"/>')
    a('<polygon points="430,380 570,276 660,330 760,236 860,324 976,260 976,380" fill="url(#m2)"/>')
    a('<path d="M650 346 L650 268 Q705 196 760 268 L760 346 Z" fill="#07102a" stroke="#5eead4" stroke-opacity="0.55"/>')
    a('<ellipse cx="705" cy="298" rx="36" ry="44" fill="#5eead4" opacity="0.5"><animate attributeName="opacity" values="0.2;0.85;0.2" dur="3s" repeatCount="indefinite"/><animate attributeName="ry" values="40;49;40" dur="3s" repeatCount="indefinite"/></ellipse>')
    a('<g><ellipse cx="582" cy="344" rx="17" ry="4" fill="#000" opacity="0.45"/><rect x="573" y="302" width="18" height="34" rx="6" fill="#d97757"/><circle cx="582" cy="290" r="9" fill="#e8c7a1"/><rect x="576" y="334" width="5" height="12" fill="#1f2a44"/><rect x="584" y="334" width="5" height="12" fill="#1f2a44"/><animateTransform attributeName="transform" type="translate" values="0 0;0 -5;0 0" dur="2.6s" repeatCount="indefinite"/></g>')
    for i in range(14):
        a(f'<circle cx="{480+rnd.randint(0,480)}" cy="{210+rnd.randint(0,150)}" r="1.8" fill="#fde68a"><animate attributeName="cy" values="{300+i*3};{240+i*3};{300+i*3}" dur="{rnd.uniform(4,8):.1f}s" begin="{rnd.uniform(0,3):.1f}s" repeatCount="indefinite"/><animate attributeName="opacity" values="0;1;0" dur="{rnd.uniform(3,5):.1f}s" begin="{rnd.uniform(0,3):.1f}s" repeatCount="indefinite"/></circle>')
    a('<ellipse cx="660" cy="372" rx="280" ry="22" fill="#a78bfa" opacity="0.13"><animate attributeName="cx" values="600;740;600" dur="10s" repeatCount="indefinite"/></ellipse>')
    a('<rect x="24" y="64" width="700" height="316" fill="url(#fadeL)"/></g>')
    pill(56, 90, 196, "Indie Game Developer", 12, "#d8ccff", "#a78bfa")
    a('<text x="56" y="168" font-size="46" font-weight="800" font-style="italic" fill="url(#name)">SHOUBHIK</text><text x="56" y="218" font-size="46" font-weight="800" font-style="italic" fill="url(#name)">BHATTACHARYA</text>')
    a('<clipPath id="tw"><rect x="56" y="232" width="470" height="28"><animate attributeName="width" values="0;470;470" keyTimes="0;0.35;1" dur="7s" repeatCount="indefinite"/></rect></clipPath>')
    a('<text x="56" y="252" font-size="17" fill="#fff" clip-path="url(#tw)">Crafting Immersive Worlds &amp; Interactive Experiences</text>')
    for i, t in enumerate(["Indie game dev in Unity &amp; Unreal Engine: shaders, environments,", "cinematics and gameplay systems, built from the ground up."]):
        a(f'<text x="56" y="{284+i*19}" font-size="13.4" fill="#b9b4d6">{t}</text>')
    a('<rect x="56" y="330" width="156" height="36" rx="10" fill="url(#btn)"/><rect x="56" y="330" width="156" height="36" rx="10" fill="#fff" opacity="0"><animate attributeName="opacity" values="0;0.2;0" dur="3s" repeatCount="indefinite"/></rect><text x="134" y="353" font-size="14" font-weight="600" fill="#fff" text-anchor="middle">▶  View Projects</text>')
    a('<rect x="226" y="330" width="116" height="36" rx="10" fill="none" stroke="#a78bfa" stroke-opacity="0.7"/><text x="284" y="353" font-size="14" fill="#e5deff" text-anchor="middle">Resume</text>')
    a('<rect x="880" y="82" width="80" height="282" rx="16" fill="#080818" fill-opacity="0.72" stroke="#8b5cf6" stroke-opacity="0.45"/>')
    for i, (t, k) in enumerate([("Unreal", "u"), ("Unity", "y"), ("Blender", "b"), ("Design", "g")]):
        cx, cy = 920, 114 + i * 66
        g = {"u": f'<circle cx="{cx}" cy="{cy}" r="15" fill="none" stroke="#fff" stroke-width="2"/><text x="{cx}" y="{cy+6}" font-size="16" font-weight="800" fill="#fff" text-anchor="middle">U</text>',
             "y": f'<polygon points="{cx},{cy-16} {cx+14},{cy-8} {cx+14},{cy+8} {cx},{cy+16} {cx-14},{cy+8} {cx-14},{cy-8}" fill="none" stroke="#fff" stroke-width="2"/>',
             "b": f'<circle cx="{cx}" cy="{cy}" r="13" fill="none" stroke="#f5792a" stroke-width="3"/><circle cx="{cx}" cy="{cy}" r="5" fill="#f5792a"/>',
             "g": f'<rect x="{cx-17}" y="{cy-10}" width="34" height="20" rx="8" fill="none" stroke="#fff" stroke-width="2"/>'}[k]
        a(f'<g>{g}<text x="{cx}" y="{cy+32}" font-size="10" fill="#d8d2f5" text-anchor="middle">{t}</text><animateTransform attributeName="transform" type="translate" values="0 0;0 -3;0 0" dur="3s" begin="{i*0.5}s" repeatCount="indefinite"/></g>')

    # ---- stats strip (last one is LIVE)
    card(24, 396, 952, 66, 16)
    stats = [("10+", "Projects Built"), ("15K+", "Lines of Code"), ("2+ Years", "Indie Game Dev"), ("2 Engines", "Unity · Unreal"), (f'{d["total"]:,}', "Contributions · live")]
    for i, (n, l) in enumerate(stats):
        cx = 24 + 952 / 5 * (i + 0.5)
        a(f'<g text-anchor="middle"><text x="{cx:.0f}" y="425" font-size="21" font-weight="800" fill="{"#67e8f9" if i==4 else "#fff"}">{n}</text><text x="{cx:.0f}" y="446" font-size="11" fill="#9a94c4">{l}</text><animate attributeName="opacity" values="0;1" dur="0.7s" begin="{i*0.2}s" fill="freeze"/></g>')
        if i: a(f'<line x1="{24+952/5*i:.0f}" y1="412" x2="{24+952/5*i:.0f}" y2="446" stroke="#8b5cf6" stroke-opacity="0.3"/>')

    # ---- about
    card(24, 484, 470, 200)
    a('<rect x="44" y="504" width="130" height="160" rx="14" fill="#1c1450"/><circle cx="109" cy="570" r="34" fill="#2a1f66"/><path d="M56 664 Q109 590 162 664Z" fill="#2a1f66"/><circle cx="109" cy="560" r="23" fill="#e8c7a1" opacity="0.92"/><path d="M84 553 Q94 526 122 530 Q142 538 136 560 Q124 544 94 555Z" fill="#150f3a"/><path d="M78 560 Q72 534 96 520" stroke="#67e8f9" stroke-width="3" fill="none"><animate attributeName="opacity" values="0.3;1;0.3" dur="3s" repeatCount="indefinite"/></path>')
    title(194, 520, "ABOUT ME")
    for i, t in enumerate(["I'm Shoubhik, an indie game developer", "and technical artist working in Unity and", "Unreal Engine. I focus on environments,", "lighting, shaders and gameplay systems."]):
        a(f'<text x="194" y="{548+i*19}" font-size="13" fill="#e5e1fa">{t}</text>')
    pill(194, 634, 92, "VIT Bhopal", 11.5); pill(294, 634, 186, "B.Tech CSE (Gaming Tech)", 11.5)

    # ---- skills
    card(514, 484, 462, 200)
    title(536, 520, "SKILLS & TOOLS")
    sk = [("Unreal 5", "#fff", "U"), ("Unity", "#fff", "◇"), ("Blender", "#f5792a", "●"), ("C++", "#3b82f6", "C+"), ("C#", "#a855f7", "C#"), ("Python", "#facc15", "Py"),
          ("Niagara", "#22d3ee", "N"), ("OpenGL", "#93c5fd", "GL"), ("HLSL", "#8b5cf6", "HL"), ("GLSL", "#4ade80", "GL"), ("Git", "#f97316", "◆"), ("SQL", "#60a5fa", "DB")]
    for i, (t, c, g) in enumerate(sk):
        x, y = 536 + (i % 6) * 70, 540 + (i // 6) * 66
        a(f'<g><rect x="{x}" y="{y}" width="62" height="58" rx="11" fill="#fff" fill-opacity="0.045" stroke="#8b5cf6" stroke-opacity="0.35"/><text x="{x+31}" y="{y+30}" font-size="17" font-weight="800" fill="{c}" text-anchor="middle">{g}</text><text x="{x+31}" y="{y+49}" font-size="10" fill="#d8d2f5" text-anchor="middle">{t}</text><animate attributeName="opacity" values="0;1" dur="0.6s" begin="{i*0.07}s" fill="freeze"/></g>')

    # ---- featured projects
    card(24, 708, 952, 292)
    title(48, 738, "FEATURED PROJECTS")
    a('<text x="952" y="738" font-size="12.5" fill="#a78bfa" text-anchor="end">View all on portfolio →</text>')
    projs = [("The Ancient Explorer", "Cinematic environment & narrative prototype", "with PCG, lighting and Sequencer.", "Unreal 5.7", "PCG", "jung"),
             ("VIT Bhopal: Campus VR Tour", "Immersive virtual campus tour with", "interactive navigation and cinematic flow.", "Unreal 5.7", "VR", "camp"),
             ("Alexia (Prototype)", "Psychological horror prototype focused", "on atmosphere and storytelling.", "Unreal 5.6", "Horror", "hor")]
    for i, (t, d1, d2, t1, t2, gr) in enumerate(projs):
        x, y = 48 + i * 307, 756
        a(f'<g clip-path="url(#cardclip{i})"><rect x="{x}" y="{y}" width="290" height="230" fill="url(#{gr})"/>')
        if gr == "jung": a(f'<path d="M{x+82} {y+150} L{x+82} {y+84} Q{x+145} {y+22} {x+208} {y+84} L{x+208} {y+150}Z" fill="#06120f" stroke="#5eead4" stroke-opacity="0.55"/><ellipse cx="{x+145}" cy="{y+108}" rx="28" ry="34" fill="#5eead4" opacity="0.5"><animate attributeName="opacity" values="0.2;0.85;0.2" dur="3s" repeatCount="indefinite"/></ellipse>')
        elif gr == "camp": a(f'<rect x="{x+66}" y="{y+78}" width="158" height="72" fill="#2b2118"/><rect x="{x+126}" y="{y+52}" width="38" height="98" fill="#3a2c20"/><text x="{x+145}" y="{y+72}" font-size="10" font-weight="700" fill="#fff" text-anchor="middle">VIT BHOPAL</text><circle cx="{x+246}" cy="{y+40}" r="15" fill="#ffe3b0" opacity="0.9"/>')
        else: a(f'<ellipse cx="{x+190}" cy="{y+88}" rx="44" ry="58" fill="#1a0509"/><circle cx="{x+178}" cy="{y+80}" r="4" fill="#ff3b4e"><animate attributeName="opacity" values="1;0.15;1" dur="2.2s" repeatCount="indefinite"/></circle><circle cx="{x+202}" cy="{y+80}" r="4" fill="#ff3b4e"><animate attributeName="opacity" values="1;0.15;1" dur="2.2s" repeatCount="indefinite"/></circle>')
        a(f'<rect x="{x}" y="{y+112}" width="290" height="118" fill="#05050f" fill-opacity="0.62"/>')
        a(f'<text x="{x+16}" y="{y+22}" font-size="10.5" fill="#fff" opacity="0.92">● {t1}  ·  {t2}</text>')
        a(f'<text x="{x+16}" y="{y+146}" font-size="17.5" font-weight="700" fill="#fff">{esc(t)}</text><text x="{x+16}" y="{y+168}" font-size="11.2" fill="#d0cbe9">{esc(d1)}</text><text x="{x+16}" y="{y+183}" font-size="11.2" fill="#d0cbe9">{esc(d2)}</text>')
        a(f'<rect x="{x+16}" y="{y+194}" width="112" height="26" rx="8" fill="#fff" fill-opacity="0.08" stroke="#c4b5fd" stroke-opacity="0.5"/><text x="{x+72}" y="{y+211}" font-size="11" fill="#fff" text-anchor="middle">▶  Watch Trailer</text></g>')

    # ---- indie experience
    for x, ttl, sub, items, col in [
        (24, "UNITY · INDIE", "C# · Shaders · Materials · Animation", ["The Endless Survivor: gameplay prototype", "2.5D projects & gameplay systems", "Custom shaders, materials & animation work"], "#a78bfa"),
        (506, "UNREAL ENGINE · INDIE", "Niagara · MetaHuman · Sequencer · PCG", ["Environment design, lighting & cinematics", "Ancient Explorer, Campus VR, Alexia prototype", "MetaHuman animation rig & Niagara VFX"], "#67e8f9")]:
        card(x, 1018, 470, 180)
        title(x + 24, 1052, ttl, sub)
        for i, it in enumerate(items):
            a(f'<g><circle cx="{x+30}" cy="{1106+i*28}" r="4" fill="{col}"/><text x="{x+46}" y="{1110+i*28}" font-size="13" fill="#e5e1fa">{esc(it)}</text><animate attributeName="opacity" values="0;1" dur="0.7s" begin="{0.3+i*0.3}s" fill="freeze"/></g>')

    # ---- journey
    card(24, 1218, 470, 236)
    title(48, 1252, "DEVELOPMENT JOURNEY")
    a('<line x1="62" y1="1286" x2="62" y2="1420" stroke="#8b5cf6" stroke-width="2" stroke-dasharray="140" stroke-dashoffset="140"><animate attributeName="stroke-dashoffset" values="140;0" dur="2s" fill="freeze"/></line>')
    for i, (yr, t, dsc) in enumerate([("2026", "Advanced Game Projects", "Horror (Alexia), Campus VR, Rendering & Shaders"), ("2025", "Environment & Technical Art", "PCG, Lighting, Materials, Cinematic Work"),
                                        ("2024", "Gameplay & Prototyping", "The Endless Survivor (Unity), 2.5D Projects"), ("2023", "Foundation", "C++, Game Design, Unity, Blender")]):
        y = 1292 + i * 42
        rr = '<animate attributeName="r" values="6;10;6" dur="2s" repeatCount="indefinite"/>' if i == 0 else ""
        a(f'<g><circle cx="62" cy="{y}" r="{6 if i==0 else 5}" fill="#a78bfa">{rr}</circle><text x="84" y="{y+4}" font-size="12.5" font-weight="700" fill="#67e8f9">{yr}</text><text x="130" y="{y-2}" font-size="13.5" font-weight="700" fill="#fff">{esc(t)}</text><text x="130" y="{y+14}" font-size="10.8" fill="#a9a4c9">{esc(dsc)}</text><animate attributeName="opacity" values="0;1" dur="0.7s" begin="{0.4+i*0.45}s" fill="freeze"/></g>')

    # ---- currently
    a('<g clip-path="url(#curclip)"><rect x="506" y="1218" width="470" height="236" fill="url(#sky)"/><circle cx="905" cy="1262" r="22" fill="#ffd9a8" opacity="0.85"><animate attributeName="opacity" values="0.7;1;0.7" dur="5s" repeatCount="indefinite"/></circle>')
    a('<path d="M770 1454 L770 1366 L782 1366 L782 1346 L794 1346 L794 1366 L822 1366 L822 1330 L834 1308 L846 1330 L846 1378 L872 1378 L872 1350 L884 1332 L896 1350 L896 1388 L960 1388 L960 1454Z" fill="#150d2e"/><rect x="829" y="1344" width="5" height="9" fill="#ffd27a"><animate attributeName="opacity" values="1;0.2;1" dur="3s" repeatCount="indefinite"/></rect><rect x="506" y="1218" width="470" height="236" fill="#080818" opacity="0.42"/></g>')
    a('<rect x="506" y="1218" width="470" height="236" rx="18" fill="none" stroke="url(#edge)" stroke-width="1.2"/>')
    title(530, 1252, "CURRENTLY WORKING ON")
    a('<text x="530" y="1316" font-size="24" font-weight="700" fill="#fff">New Game (Unannounced)</text><text x="530" y="1340" font-size="12" fill="#e0d9ff">A narrative-driven game with rich environments</text><text x="530" y="1356" font-size="12" fill="#e0d9ff">and gameplay systems.</text>')
    a('<text x="530" y="1404" font-size="12" fill="#fff">Development Progress</text><text x="800" y="1404" font-size="12" fill="#fff" text-anchor="end">72%</text><rect x="530" y="1414" width="270" height="9" rx="4.5" fill="#fff" fill-opacity="0.16"/><rect x="530" y="1414" width="0" height="9" rx="4.5" fill="url(#bar)"><animate attributeName="width" values="0;194" dur="2.2s" fill="freeze"/></rect>')

    # ---- GitHub analytics (LIVE)
    card(24, 1478, 952, 348)
    title(48, 1512, "GITHUB ANALYTICS", f"Live from github.com/{USER} · updated {today}")
    pill(864, 1494, 88, "LIVE", 11, "#d8ffe8", "#22c55e")
    # heatmap
    a('<rect x="48" y="1536" width="470" height="176" rx="14" fill="#fff" fill-opacity="0.03" stroke="#8b5cf6" stroke-opacity="0.3"/>')
    a('<text x="64" y="1558" font-size="11.5" fill="#d8d2f5">Contributions · last 6 months</text>')
    weeks = d["weeks"][-26:]
    mx = max([x["contributionCount"] for w in weeks for x in w["contributionDays"]] + [1])
    cols = ["#1e1a4a", "#3d2d94", "#5b3fd0", "#7c55f2", "#b79cff"]
    last_m = None
    for ci, w in enumerate(weeks):
        x = 64 + ci * 16.6
        m = dt.date.fromisoformat(w["contributionDays"][0]["date"]).strftime("%b")
        if m != last_m:
            if ci >= 2 or last_m is None and ci == 0 and False: a(f'<text x="{x:.1f}" y="1578" font-size="9" fill="#8f89b8">{m}</text>')
            last_m = m
        for x_ in w["contributionDays"]:
            if x_["date"] > dt.date.today().isoformat(): continue
            c = x_["contributionCount"]
            lv = 0 if c == 0 else min(4, max(1, math.ceil(c / mx * 4)))
            y = 1586 + x_["weekday"] * 15
            an = f'<animate attributeName="opacity" values="0;1" dur="0.4s" begin="{ci*0.045:.2f}s" fill="freeze"/>'
            if lv == 4: an += f'<animate attributeName="fill-opacity" values="1;0.55;1" dur="3s" begin="{2+(ci%7)*0.4:.1f}s" repeatCount="indefinite"/>'
            a(f'<rect x="{x:.1f}" y="{y}" width="12.6" height="12.6" rx="3" fill="{cols[lv]}" opacity="0">{an}</rect>')
    a('<text x="64" y="1702" font-size="9.5" fill="#8f89b8">Less</text>')
    for i, c in enumerate(cols): a(f'<rect x="{90+i*15}" y="1693" width="11" height="11" rx="3" fill="{c}"/>')
    a('<text x="170" y="1702" font-size="9.5" fill="#8f89b8">More</text>')
    # ring
    active = sum(1 for x in d["days"] if x["contributionCount"] > 0)
    frac = active / max(1, len(d["days"]))
    circ = 2 * math.pi * 52
    a('<rect x="534" y="1536" width="196" height="176" rx="14" fill="#fff" fill-opacity="0.03" stroke="#8b5cf6" stroke-opacity="0.3"/>')
    a(f'<circle cx="632" cy="1612" r="52" fill="none" stroke="#8b5cf6" stroke-opacity="0.2" stroke-width="8"/><circle cx="632" cy="1612" r="52" fill="none" stroke="url(#bar)" stroke-width="8" stroke-linecap="round" stroke-dasharray="{circ:.1f}" stroke-dashoffset="{circ:.1f}" transform="rotate(-90 632 1612)"><animate attributeName="stroke-dashoffset" values="{circ:.1f};{circ*(1-frac):.1f}" dur="2.4s" fill="freeze"/></circle>')
    a(f'<text x="632" y="1620" font-size="26" font-weight="800" fill="#fff" text-anchor="middle">{d["total"]:,}</text><text x="632" y="1636" font-size="10" fill="#c4b5fd" text-anchor="middle">contributions</text><text x="632" y="1700" font-size="10" fill="#8f89b8" text-anchor="middle">{active} active days this year</text>')
    # languages
    a('<rect x="746" y="1536" width="206" height="176" rx="14" fill="#fff" fill-opacity="0.03" stroke="#8b5cf6" stroke-opacity="0.3"/><text x="762" y="1558" font-size="11.5" fill="#d8d2f5">Top languages</text>')
    tot = sum(v[0] for v in d["langs"].values()) or 1
    top = sorted(d["langs"].items(), key=lambda kv: -kv[1][0])[:5]
    for i, (n, (sz, col)) in enumerate(top):
        y = 1580 + i * 25; pc = sz / tot * 100
        a(f'<text x="762" y="{y+9}" font-size="10.5" fill="#e5e1fa">{esc(n)}</text><text x="936" y="{y+9}" font-size="10.5" fill="#a9a4c9" text-anchor="end">{pc:.0f}%</text><rect x="762" y="{y+14}" width="174" height="4" rx="2" fill="#fff" fill-opacity="0.1"/><rect x="762" y="{y+14}" width="0" height="4" rx="2" fill="{col}"><animate attributeName="width" values="0;{174*pc/100:.0f}" dur="1.6s" begin="{i*0.2}s" fill="freeze"/></rect>')
    # stat boxes
    for i, (n, l, c) in enumerate([(cur, "Current Streak (days)", "#67e8f9"), (longest, "Longest Streak (days)", "#fff"), (d["repos"], "Public Repositories", "#fff"), (d["commits"], "Commits · last year", "#a78bfa")]):
        x = 48 + i * 229.5
        a(f'<rect x="{x}" y="1728" width="215.5" height="80" rx="14" fill="#fff" fill-opacity="0.04" stroke="#8b5cf6" stroke-opacity="0.35"/><text x="{x+107.75}" y="1768" font-size="28" font-weight="800" fill="{c}" text-anchor="middle">{n}</text><text x="{x+107.75}" y="1791" font-size="11.5" fill="#d8d2f5" text-anchor="middle">{l}</text>')

    # ---- footer CTA
    card(24, 1846, 952, 104, 20)
    a('<text x="500" y="1890" font-size="22" font-weight="800" fill="url(#name)" text-anchor="middle" letter-spacing="1">LET\'S BUILD SOMETHING LEGENDARY</text>')
    a(f'<text x="500" y="1916" font-size="12" fill="#a9a4c9" text-anchor="middle">Open to game dev &amp; technical art internships · collabs · game jams</text><text x="500" y="1936" font-size="10" fill="#6f6a96" text-anchor="middle">auto-updated daily from GitHub · {today}</text>')
    a('</svg>')
    return "\n".join(o)

def bump_readme():
    if not os.path.exists(README): return
    s = open(README, encoding="utf-8").read()
    v = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).strftime("%Y%m%d%H")
    s2 = re.sub(r"(assets/profile\.svg)(\?v=\d+)?", r"\1?v=" + v, s)
    if s2 != s: open(README, "w", encoding="utf-8").write(s2)

if __name__ == "__main__":
    data = sample() if "--sample" in sys.argv else fetch()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(build(data))
    bump_readme()
    print("wrote", OUT, "| total", data["total"], "| repos", data["repos"])
