"""Stage D demo: one task through the EditAgentLite loop, as a self-contained HTML page.

    python3 scripts/make_demo.py [--task removal_0249_3]

Every value on the page is read from committed, frozen files:
  outputs/final_artifacts/calls.jsonl                 edits, Qwen check and compare decisions, timings
  outputs/final_artifacts/conditions_test_v2.csv      what each condition returned
  outputs/final_artifacts/final_ratings_consensus.csv human verdicts (majority of 3 blind raters)
  final/manifest.csv                                  instruction and source path

Images: if final_outputs.tgz has been extracted (outputs/final/<task>/...) and the source images were
downloaded (scripts/c1_preflight.py --download), the full-resolution files are used. Otherwise the page
falls back to the ~400 px panels in final/demo/panels/, cropped from the frozen case gallery by
scripts/make_report_figures.py (available for removal_0249_3 only).

Writes final/demo/demo.html (open it in any browser; arrow keys or the buttons step through it).
"""
import argparse
import base64
import csv
import html
import io
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "outputs/final_artifacts"
PANELS = ROOT / "final/demo/panels"
FIELDS = ("requested_change", "preservation", "usability")


def image_uri(candidates):
    for path in candidates:
        if path.exists():
            image = Image.open(path).convert("RGB")
            image.thumbnail((640, 640))
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=88)
            return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode(), path
    raise SystemExit(f"no image found; tried {', '.join(str(p) for p in candidates)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", default="removal_0249_3")
    parser.add_argument("--out", default=str(ROOT / "final/demo/demo.html"))
    args = parser.parse_args()
    t = args.task

    task = next(r for r in csv.DictReader(open(ROOT / "final/manifest.csv")) if r["task_id"] == t)
    calls = {}
    for line in open(ART / "calls.jsonl"):
        row = json.loads(line)
        if row.get("task_id") == t:
            calls[row["job_id"].split(":", 1)[1]] = row
    rated = {r["stage"]: r for r in csv.DictReader(open(ART / "final_ratings_consensus.csv")) if r["task_id"] == t}
    conditions = {r["condition"]: r for r in csv.DictReader(open(ART / "conditions_test_v2.csv")) if r["task_id"] == t}
    check = calls["v2:check"]
    compare = calls.get("v2:compare_agent")
    repair = calls.get("v2:repair")
    if not (repair and compare):
        raise SystemExit(f"{t} was not repaired, so it cannot show the full loop")

    full = ROOT / "outputs/final" / t
    source_uri, source_from = image_uri([ROOT / task["source_path"], PANELS / "source.png"])
    first_uri, _ = image_uri([full / "first/edited.png", PANELS / "first.png"])
    repair_uri, _ = image_uri([full / "v2/repair/edited.png", PANELS / "repair.png"])
    resolution = "full resolution" if source_from == ROOT / task["source_path"] else \
        "~400 px panels cropped from the frozen case gallery (extract final_outputs.tgz for full resolution)"

    def verdict(stage):
        row = rated[stage]
        marks = "".join(
            f'<span class="chip {"ok" if row[f] == "1" else "no"}">{f.replace("_", " ")} '
            f'{"✓" if row[f] == "1" else "✗"} <small>{row[f + "_votes"]}/3</small></span>' for f in FIELDS)
        overall = "Full success" if row["full_success"] == "1" else "Not a full success"
        return f'<div class="verdict"><b>Humans:</b> {overall}<div class="chips">{marks}</div></div>'

    picked = compare["stages"][compare["decision"]["better"]]
    other = "first" if picked == "repair" else "repair"
    d = check["decision"]
    e = html.escape
    one_shot, two_sample, agent = conditions["one_shot"], conditions["two_sample"], conditions["editagentlite"]

    steps = [
        ("The task", f"""
         <div class="row one"><figure><img src="{source_uri}"><figcaption>Source image</figcaption></figure></div>
         <p class="instr">“{e(task['instruction'])}”</p>
         <p>Complex-Edit image {e(task['source_id'])}, held-out test split.
         Budget: at most two editing actions.</p>"""),
        ("1 · First edit", f"""
         <div class="row two"><figure><img src="{source_uri}"><figcaption>Source</figcaption></figure>
         <figure><img src="{first_uri}"><figcaption>First edit</figcaption></figure></div>
         <p>{e(calls['first']['tool_or_model'])}, seed {calls['first']['seed']}, {calls['first']['elapsed_seconds']:.1f} s.
         One-shot stops here.</p>{verdict('first')}"""),
        ("2 · Qwen diagnosis", f"""
         <div class="row one"><figure><img src="{first_uri}"><figcaption>First edit, as Qwen saw it</figcaption></figure></div>
         <dl class="json">
           <dt>label</dt><dd><code>{e(d['label'])}</code> (flagged → repair)</dd>
           <dt>observed_error</dt><dd>“{e(d['observed_error'])}”</dd>
           <dt>repair_action</dt><dd><code>{e(d['repair_action'])}</code></dd>
           <dt>repair_instruction</dt><dd>“{e(d['repair_instruction'])}”</dd>
         </dl>
         <p>{e(check['tool_or_model'])}, {check['elapsed_seconds']:.1f} s. Humans agree there is a problem; Qwen named the
         artifacting but not the bigger one: the scene itself was not preserved.</p>"""),
        ("3 · Targeted repair", f"""
         <div class="row two"><figure><img src="{first_uri}"><figcaption>First edit</figcaption></figure>
         <figure><img src="{repair_uri}"><figcaption>Repair</figcaption></figure></div>
         <p>BAGEL runs again from the <b>original</b> source with Qwen's rewritten instruction
         (seed {repair['seed']}, {repair['elapsed_seconds']:.1f} s). The two-sample baseline's second attempt uses the
         same seed with the original instruction, so the instruction is the only difference.</p>{verdict('repair')}"""),
        ("4 · Final pick", f"""
         <div class="row two"><figure class="{'picked' if picked == 'first' else ''}"><img src="{first_uri}"><figcaption>First edit</figcaption></figure>
         <figure class="{'picked' if picked == 'repair' else ''}"><img src="{repair_uri}"><figcaption>Repair</figcaption></figure></div>
         <dl class="json"><dt>better</dt><dd><code>{e(compare['decision']['better'])}</code> = {e(picked)}</dd>
         <dt>reason</dt><dd>“{e(compare['decision']['reason'])}”</dd></dl>
         <p>Qwen compare, {compare['elapsed_seconds']:.1f} s. EditAgentLite returns the <b>{e(picked)}</b>
         over the {e(other)}.</p>"""),
        ("What it cost, and what it got", f"""
         <table><tr><th>Condition</th><th>Returned</th><th>Edit actions</th><th>Qwen calls</th><th>Seconds</th><th>Humans</th></tr>
         {''.join(f"<tr><td>{n}</td><td>{e(c['selected_stage'])}</td><td>{c['edit_actions']}</td><td>{c['qwen_calls']}</td><td>{float(c['seconds']):.1f}</td><td>{'success' if rated[c['selected_stage']]['full_success'] == '1' else 'fail'} ({'/'.join(rated[c['selected_stage']][f] for f in FIELDS)})</td></tr>" for n, c in (('One-shot', one_shot), ('Two-sample', two_sample), ('EditAgentLite', agent)))}
         </table>
         <p class="honest"><b>The honest reading.</b> The loop worked as designed: Qwen spotted a real problem, asked for a
         targeted repair, and picked the cleaner result, which raters found usable. But no rater found the scene
         preserved, because BAGEL regenerates the whole frame, so the task is still a failure under every condition.
         Across all 30 test tasks no repair turned a failure into a success (0/11).</p>"""),
    ]

    nav = "".join(f'<button data-i="{i}">{e(title)}</button>' for i, (title, _) in enumerate(steps))
    sections = "".join(f'<section data-i="{i}"><h2>{e(title)}</h2>{body}</section>' for i, (title, body) in enumerate(steps))
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EditAgentLite demo: {e(t)}</title>
<style>
:root {{ --ink:#1d1d1f; --muted:#5f6368; --line:#e3e3e3; --bg:#fafaf8; --ok:#0b7a53; --no:#b3261e; --accent:#00b894; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; color:var(--ink); background:var(--bg); }}
header {{ padding:20px 28px 8px; }}
header h1 {{ margin:0; font-size:20px; }} header p {{ margin:2px 0 0; color:var(--muted); font-size:14px; }}
nav {{ display:flex; flex-wrap:wrap; gap:6px; padding:8px 28px 14px; border-bottom:1px solid var(--line); }}
nav button {{ font:inherit; font-size:14px; border:1px solid var(--line); background:#fff; border-radius:999px; padding:5px 12px; cursor:pointer; }}
nav button.on {{ background:var(--ink); color:#fff; border-color:var(--ink); }}
main {{ max-width:980px; margin:0 auto; padding:18px 28px 40px; }}
section {{ display:none; }} section.on {{ display:block; }}
h2 {{ font-size:22px; margin:6px 0 14px; }}
.row {{ display:grid; gap:14px; }} .row.one {{ grid-template-columns:minmax(0,420px); }} .row.two {{ grid-template-columns:repeat(2,minmax(0,420px)); }}
figure {{ margin:0; border:2px solid transparent; border-radius:8px; padding:4px; }} figure.picked {{ border-color:var(--accent); }}
figure.picked figcaption::after {{ content:"  ← picked"; color:var(--ok); font-weight:600; }}
img {{ width:100%; display:block; border-radius:5px; }}
figcaption {{ font-size:13px; color:var(--muted); margin-top:4px; }}
.instr {{ font-size:19px; font-style:italic; }}
dl.json {{ display:grid; grid-template-columns:max-content 1fr; gap:4px 14px; background:#fff; border:1px solid var(--line); border-radius:8px; padding:12px 14px; font-size:14px; }}
dl.json dt {{ font-family:ui-monospace,Menlo,monospace; color:var(--muted); }} dl.json dd {{ margin:0; }}
.verdict {{ margin-top:10px; font-size:14px; }} .chips {{ display:flex; flex-wrap:wrap; gap:6px; margin-top:4px; }}
.chip {{ border-radius:999px; padding:2px 10px; font-size:13px; border:1px solid; }}
.chip.ok {{ color:var(--ok); border-color:var(--ok); }} .chip.no {{ color:var(--no); border-color:var(--no); }}
table {{ border-collapse:collapse; font-size:14px; background:#fff; }} th,td {{ border-bottom:1px solid var(--line); padding:6px 12px; text-align:left; }}
.honest {{ background:#fff; border-left:3px solid var(--ink); padding:10px 14px; }}
footer {{ display:flex; justify-content:space-between; max-width:980px; margin:0 auto; padding:0 28px 30px; color:var(--muted); font-size:13px; }}
footer button {{ font:inherit; border:1px solid var(--line); background:#fff; border-radius:6px; padding:6px 14px; cursor:pointer; }}
@media (max-width:640px) {{ .row.two {{ grid-template-columns:1fr 1fr; gap:8px; }} main,header,nav {{ padding-left:14px; padding-right:14px; }} }}
@media print {{ section {{ display:block; break-inside:avoid; margin-bottom:24px; }} nav,footer {{ display:none; }} }}
</style></head><body>
<header><h1>EditAgentLite: one task through the loop</h1>
<p>{e(t)} · first edit → Qwen diagnosis → repair → final pick · images: {e(resolution)}</p></header>
<nav>{nav}</nav><main>{sections}</main>
<footer><button id="prev">← Back</button><span>Arrow keys step through · data: calls.jsonl, final_ratings_consensus.csv</span><button id="next">Next →</button></footer>
<script>
const s=[...document.querySelectorAll('section')], b=[...document.querySelectorAll('nav button')]; let i=0;
function go(n){{ i=Math.max(0,Math.min(s.length-1,n)); s.forEach((x,k)=>x.classList.toggle('on',k===i)); b.forEach((x,k)=>x.classList.toggle('on',k===i)); }}
b.forEach((x,k)=>x.onclick=()=>go(k)); document.getElementById('prev').onclick=()=>go(i-1); document.getElementById('next').onclick=()=>go(i+1);
document.addEventListener('keydown',e=>{{ if(e.key==='ArrowRight')go(i+1); if(e.key==='ArrowLeft')go(i-1); }}); go(0);
</script></body></html>"""
    Path(args.out).write_text(page)
    print(f"wrote {args.out} ({resolution})")


if __name__ == "__main__":
    main()
