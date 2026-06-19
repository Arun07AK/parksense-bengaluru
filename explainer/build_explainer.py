"""
build_explainer.py — assembles the ParkSense interactive explainer HTML
from the workflow-authored content (_content.json) + hand-written live demos.

Run:  python3 build_explainer.py   ->  parksense_explainer.html
"""
import json, os, html as _h

HERE = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(HERE, "_content.json")))
stages = sorted(C["stages"], key=lambda s: s["stage"])

STAGE_COLORS = {1: "blue", 2: "teal", 3: "yellow", 4: "purple", 5: "green"}
# which demo (by id) is embedded inside which stage's "visual" phase
DEMO_FOR_STAGE = {1: "severity-weights", 2: "grid-dbscan", 3: "impact-calculator", 4: "risk-matrix"}

def phase(label, color, body):
    cls = {"red":1,"teal":2,"purple":3,"yellow":4}.get(color,2)
    return (f'<div class="phase phase-{cls}"><div class="phase-label">{label}</div>{body}</div>')

def recall(qid, q, a):
    return (f'<div class="try-it"><div class="try-it-header">&#129504; Active Recall</div>'
            f'<div class="try-it-problem">{q}</div>'
            f'<button class="reveal-btn" onclick="toggleAns(\'{qid}\',this)">Reveal answer</button>'
            f'<div class="ans" id="{qid}" style="display:none">{a}</div></div>')

def box(kind, body):
    return f'<div class="{kind}">{body}</div>'

# ---- build stage sections ----
sections = []
for s in stages:
    n = s["stage"]; col = STAGE_COLORS[n]
    demo_id = DEMO_FOR_STAGE.get(n)
    demo_mount = (f'<div class="demo-mount" id="demo-{demo_id}"></div>') if demo_id else ""
    body = []
    body.append(f'<p class="one-liner">{s["one_liner"]}</p>')
    body.append(phase("Phase 1 · The WHY (first principles)", "red", s["first_principle"]))
    body.append(phase("Phase 2 · Real-world + what it does", "teal", s["real_world"]))
    body.append(phase("Phase 3 · See it", "purple", s["visual"]))
    if demo_mount:
        body.append(f'<div class="demo-wrap"><div class="demo-tag">&#9654; Play with it</div>{demo_mount}</div>')
    body.append(phase("Phase 4 · The formal detail (defend the code)", "yellow", s["formal"]))
    body.append('<h3 class="mini">&#9878;&#65039; Defend it — what a judge will ask</h3>')
    body.append(box("defend", s["defend_it"]))
    body.append('<h3 class="mini">&#128161; Your upgrade ideas — where to take it further</h3>')
    body.append(box("upgrade", s["upgrade_ideas"]))
    body.append(recall(f"r{n}", s["recall_q"], s["recall_a"]))
    sections.append(
        f'<section class="stage" id="stage{n}">'
        f'<h2><span class="unit-tag tag-{col}">STAGE {n}</span>{_h.escape(s["title"]).split("—",1)[-1].strip() if "—" in s["title"] else s["title"]}'
        f'<label class="section-check"><input type="checkbox" data-key="stage{n}"></label></h2>'
        + "".join(body) + "</section>"
    )

NAV = "".join(f'<a href="#stage{s["stage"]}">S{s["stage"]}</a>' for s in stages)
TOC = "".join(
    f'<li><a href="#stage{s["stage"]}"><b>Stage {s["stage"]}</b> · {_h.escape(s["key"])}.py</a></li>'
    for s in stages)

# (HTML shell + CSS + demo JS are in the template file)
TEMPLATE = open(os.path.join(HERE, "_template.html")).read()
out = (TEMPLATE
       .replace("{{NAV}}", NAV)
       .replace("{{TOC}}", TOC)
       .replace("{{SECTIONS}}", "".join(sections)))
open(os.path.join(HERE, "parksense_explainer.html"), "w").write(out)
print("wrote parksense_explainer.html:", len(out), "chars")
