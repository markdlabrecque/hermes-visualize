"""The self-contained HTML a `::preview` draws. All text from the call is escaped; nothing in a call runs."""

from __future__ import annotations

import json
import math
from html import escape

from .spec import number, place, value_range

# The preview frame supplies --foreground and friends; the fallbacks are for the file opened on its own.
STYLE = """
<style>
:root{--c0:var(--accent,#3b82f6);--c1:#d9822b;--c2:#8b6fd6;--c3:#2f9e77;
--fg:var(--foreground,#1c1c1e);--dim:var(--muted-foreground,#6e6e73);--line:var(--border,#d2d2d7)}
body{color:var(--fg);font-size:14px;line-height:1.45}
.wrap{display:flex;flex-direction:column;gap:16px;max-width:48rem;padding:2px}
p,h4{margin:0}h4{font-size:1em}.quiet{color:var(--dim);font-size:.93em}.lead{font-size:1.1em}
.block{display:flex;flex-direction:column;gap:6px;min-width:0}
.numbers,.legend{display:flex;flex-wrap:wrap;gap:24px}.big{font-size:2rem;font-weight:600;line-height:1.2}
.name{display:inline-flex;flex-wrap:wrap;align-items:center;gap:6px}
.dot{width:.6rem;height:.6rem;border-radius:50%;background:var(--k);display:inline-block}
.bar{display:grid;grid-template-columns:minmax(5rem,30%) minmax(0,1fr);align-items:center;gap:8px;overflow-wrap:anywhere}
.bar-row{display:flex;align-items:center;gap:8px}.track{position:relative;flex:1;height:.8rem}
.track i{position:absolute;top:0;bottom:0;min-width:1px;border-radius:2px;background:var(--k)}
.value{min-width:5rem;font-variant-numeric:tabular-nums}.marked{font-weight:700}
.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse}
th,td{padding:3px 8px 3px 0;border-bottom:1px solid var(--line);text-align:left}
tr.marked{background:color-mix(in srgb,currentColor 8%,transparent)}
svg.chart{width:100%;max-width:40rem;overflow:visible}svg text{fill:var(--dim);font-size:12px}
.ring{fill:none;stroke:var(--line)}.series{fill:none;stroke:var(--k);stroke-width:2}.pt{fill:var(--k)}
.shape{fill:var(--k);fill-opacity:.22;stroke:var(--k);stroke-width:2}
summary{cursor:pointer}ul{margin:4px 0;padding-left:1.2rem}
.q{display:flex;flex-direction:column;gap:10px}.q+.q{padding-top:14px;border-top:1px solid var(--line)}
.options{display:grid;grid-template-columns:repeat(auto-fit,minmax(13rem,1fr));gap:8px}
.option{display:flex;flex-direction:column;gap:6px;padding:8px;border:1px solid var(--line);border-radius:8px;
background:none;color:inherit;font:inherit;text-align:left;overflow-wrap:anywhere;cursor:pointer}
.option[aria-pressed=true]{border-color:var(--k);box-shadow:0 0 0 1px var(--k)}
.tag{font-style:normal;font-size:.8em;padding:0 6px;border:1px solid var(--line);border-radius:1rem;color:var(--c0)}
.radar{width:100%;overflow:visible}
.graph{border:2px solid transparent;border-radius:8px;padding:4px}
.option:hover .graph,.option[aria-pressed=true] .graph{border-color:#fff}
.plot{display:grid;border-bottom:2px solid var(--line);border-left:2px solid var(--line)}
.cell{display:flex;flex-direction:column;justify-content:center;gap:6px;min-width:0;padding:4px;
border-top:1px dashed var(--line);border-right:1px dashed var(--line)}.end{text-align:right}
input{min-width:0;padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:none;color:inherit;font:inherit}
.foot{display:flex;flex-wrap:wrap;align-items:center;gap:10px}
.go{padding:5px 16px;border:1px solid var(--fg);border-radius:6px;background:none;color:inherit;font:inherit;
font-weight:600;cursor:pointer}.go:disabled{opacity:.4;cursor:default}
pre{white-space:pre-wrap;user-select:all;margin:0;width:100%}
</style>
"""

WIDTH, LEFT, RIGHT, TOP, BOTTOM = 480, 56, 464, 16, 196
e = escape


def _color(index: int) -> str:
    return f'style="--k:var(--c{index % 4})"'


def _document(body: str) -> str:
    return f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{STYLE}{body}'


def _legend(names: list) -> str:
    spans = "".join(f'<span class="name" {_color(i)}><i class="dot"></i>{e(n)}</span>' for i, n in enumerate(names))
    return f'<div class="legend">{spans}</div>'


def _table(columns: list, rows: list, mark: int | None = None) -> str:
    head = "".join(f"<th>{e(c)}</th>" for c in columns)
    body = "".join(
        f'<tr{" class=marked aria-current=true" if mark == n else ""}>{"".join(f"<td>{e(c)}</td>" for c in row)}</tr>'
        for n, row in enumerate(rows, 1))
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _values(columns: list, rows: list) -> str:
    return f'<details><summary class="quiet">The values as a table</summary>{_table(columns, rows)}</details>'


def _bars(figure: dict) -> str:
    scale = value_range([v for item in figure["items"] for v in item["values"]], zero=True)
    zero = place(0, scale)
    out = [_legend(figure["series"])] if figure.get("series") else []
    for item in figure["items"]:
        marked = " marked" if figure.get("mark") == item["label"] else ""
        rows = "".join(
            f'<div class="bar-row" {_color(i)}><div class="track"><i style="left:{min(place(v, scale), zero) * 100:.2f}%;'
            f'width:{abs(place(v, scale) - zero) * 100:.2f}%"></i></div>'
            f'<span class="value">{e(number(v, figure.get("unit")))}</span></div>'
            for i, v in enumerate(item["values"]))
        out.append(f'<div class="bar{marked}"><span>{e(item["label"])}</span><div>{rows}</div></div>')
    return "".join(out)


def _levels(bounds: tuple, unit: str | None = None) -> str:
    low, high = bounds
    out = []
    for at in (0, 0.5, 1):
        y = BOTTOM - at * (BOTTOM - TOP)
        label = number(low + at * (high - low), unit if at == 1 else None)
        out.append(f'<line class="ring" x1="{LEFT}" x2="{RIGHT}" y1="{y}" y2="{y}"/>'
                   f'<text text-anchor="end" x="{LEFT - 6}" y="{y + 4}">{e(label)}</text>')
    return "".join(out)


def _svg(label: str, inner: str) -> str:
    return f'<svg class="chart" role="img" aria-label="{e(label)}" viewBox="0 0 {WIDTH} 220">{inner}</svg>'


def _lines(figure: dict, label: str) -> str:
    xs, series, unit = figure["x"], figure["series"], figure.get("unit")
    scale = value_range([v for line in series for v in line["values"]])
    x = lambda at: LEFT + at / (len(xs) - 1) * (RIGHT - LEFT)
    y = lambda v: BOTTOM - place(v, scale) * (BOTTOM - TOP)
    inner = [_levels(scale, unit)]
    for i, line in enumerate(series):
        points = " ".join(f"{x(at):.1f},{y(v):.1f}" for at, v in enumerate(line["values"]))
        dots = "".join(f'<circle class="pt" cx="{x(at):.1f}" cy="{y(v):.1f}" r="3"/>' for at, v in enumerate(line["values"]))
        inner.append(f'<g {_color(i)}><polyline class="series" points="{points}"/>{dots}</g>')
    # About five x labels, the last always among them.
    last = len(xs) - 1
    step = max(1, math.ceil(last / 4))
    for at in [*[a for a in range(last + 1) if a % step == 0 and last - a >= step / 2], last]:
        anchor = "start" if at == 0 else "end" if at == last else "middle"
        inner.append(f'<text text-anchor="{anchor}" x="{x(at):.1f}" y="{BOTTOM + 18}">{e(xs[at])}</text>')
    rows = [[name, *[number(line["values"][at], unit) for line in series]] for at, name in enumerate(xs)]
    return (_legend([line["name"] for line in series]) + _svg(label, "".join(inner))
            + _values(["", *[line["name"] for line in series]], rows))


def _scatter(figure: dict, label: str) -> str:
    points = figure["points"]
    across = value_range([p["x"] for p in points])
    up = value_range([p["y"] for p in points])
    inner = [_levels(up)]
    for point in points:
        x = LEFT + 16 + place(point["x"], across) * (RIGHT - LEFT - 32)
        y = BOTTOM - place(point["y"], up) * (BOTTOM - TOP)
        side = -1 if x > WIDTH / 2 else 1
        inner.append(f'<g {_color(0)}><circle class="pt" cx="{x:.1f}" cy="{y:.1f}" r="5"/>'
                     f'<text text-anchor="{"end" if side < 0 else "start"}" x="{x + 8 * side:.1f}" y="{y - 6:.1f}">'
                     f'{e(point["label"])}</text></g>')
    inner.append(f'<text x="{LEFT + 16}" y="{BOTTOM + 18}">{e(number(across[0]))}</text>'
                 f'<text text-anchor="end" x="{RIGHT - 16}" y="{BOTTOM + 18}">{e(number(across[1]))}</text>')
    rows = [[p["label"], number(p["x"]), number(p["y"])] for p in points]
    return (f'<div class="quiet">↑ {e(figure["y"])}</div>{_svg(label, "".join(inner))}'
            f'<div class="quiet end">{e(figure["x"])} →</div>' + _values(["", figure["x"], figure["y"]], rows))


def _figure(figure: dict, label: str) -> str:
    kind = figure["kind"]
    if kind == "table":
        return _table(figure["columns"], figure["rows"], figure.get("mark"))
    if kind == "bars":
        return _bars(figure)
    if kind == "lines":
        return _lines(figure, label)
    if kind == "scatter":
        return _scatter(figure, label)
    items = "".join(f'<div><div class="big">{e(i["value"])}</div><div class="quiet">{e(i["label"])}</div></div>'
                    for i in figure["items"])
    return f'<div class="numbers">{items}</div>'


def explanation(args: dict) -> str:
    blocks = "".join(
        f'<section class="block"><h4>{e(b["heading"])}</h4><p class="quiet">{e(b["takeaway"])}</p>'
        f'{_figure(b["figure"], b["takeaway"])}</section>' for b in args["blocks"])
    notes = ""
    if args.get("notes"):
        items = "".join(f"<li>{e(n)}</li>" for n in args["notes"])
        notes = f'<details><summary class="quiet">How this is known</summary><ul>{items}</ul></details>'
    return _document(f'<article class="wrap"><header><strong>{e(args["title"])}</strong>'
                     f'<p class="lead">{e(args["answer"])}</p></header>{blocks}{notes}</article>')


def _name(option: dict) -> str:
    tag = '<em class="tag">Default</em>' if option.get("default") else ""
    return f'<span class="name"><i class="dot"></i><b>{e(option["name"])}</b>{tag}</span>'


def _button(q: int, o: int, option: dict, inner: str, picked: bool) -> str:
    return (f'<button type="button" class="option" data-q="{q}" data-o="{o}" aria-pressed="{str(picked).lower()}" '
            f'{_color(o)}>{inner}</button>')


def _radar(criteria: list, option: dict) -> str:
    def at(index: int, radius: float) -> tuple[float, float]:
        angle = -math.pi / 2 + index * 2 * math.pi / len(criteria)
        return math.cos(angle) * radius, math.sin(angle) * radius

    def shape(radius) -> str:
        return " ".join("{:.1f},{:.1f}".format(*at(i, radius(i))) for i in range(len(criteria)))

    label = ", ".join(f"{c} {option['scores'][i]}" for i, c in enumerate(criteria))
    rings = "".join(f'<polygon class="ring" points="{shape(lambda _, r=r: r)}"/>' for r in (20, 40, 60))
    texts = ""
    for i, criterion in enumerate(criteria):
        x, y = at(i, 72)
        anchor = "middle" if abs(x) < 5 else "start" if x > 0 else "end"
        texts += f'<text text-anchor="{anchor}" x="{x:.1f}" y="{y + 4:.1f}">{e(criterion)}</text>'
    return (f'<svg class="radar" role="img" aria-label="{e(label)}" viewBox="-150 -88 300 176">{rings}'
            f'<polygon class="shape" points="{shape(lambda i: option["scores"][i] * 12)}"/>{texts}</svg>')


def grid(question: dict) -> tuple[int, int, list]:
    """Where each option sits on a two-criteria grid: columns by the second score, rows by the first, best top right."""
    options = question["options"]
    up = sorted({o["scores"][0] for o in options})
    across = sorted({o["scores"][1] for o in options})
    cells = [(len(up) - up.index(o["scores"][0]), across.index(o["scores"][1]) + 1) for o in options]
    return len(up), len(across), cells


def _question(q: int, question: dict, answer: dict | None, other_max: int) -> str:
    criteria, options = question["criteria"], question["options"]
    picked = (answer or {}).get("name")
    if len(criteria) == 2:
        rows, columns, cells = grid(question)
        places = ""
        for row in range(1, rows + 1):
            for column in range(1, columns + 1):
                here = "".join(_button(q, o, option, _name(option), option["name"] == picked)
                               for o, option in enumerate(options) if cells[o] == (row, column))
                places += f'<div class="cell" style="grid-area:{row}/{column}">{here}</div>'
        chart = (f'<div><div class="quiet">↑ {e(criteria[0])}</div><div class="plot" style="grid-template-rows:'
                 f'repeat({rows},minmax(3.5rem,auto));grid-template-columns:repeat({columns},minmax(0,1fr))">{places}</div>'
                 f'<div class="quiet end">{e(criteria[1])} →</div></div>')
    else:
        chart = '<div class="options">' + "".join(
            _button(q, o, option, _name(option) + '<div class="graph">' + _radar(criteria, option) + '</div>', option["name"] == picked)
            for o, option in enumerate(options)) + "</div>"
    tradeoffs = "".join(f'<p><b>{e(o["name"])}</b><br>Gets: {e(o["gets"])}<br>'
                        f'<span class="quiet">Gives up: {e(o["gives"])}</span></p>' for o in options)
    other = (answer or {}).get("other", "")
    return (f'<section class="q"><strong>{e(question["question"])}</strong>{chart}'
            f'<input data-other="{q}" aria-label="Something else: {e(question["question"])}" maxlength="{other_max}" '
            f'placeholder="Something else…" value="{e(other)}">'
            f'<details><summary class="quiet">Pros and cons</summary>{tradeoffs}</details></section>')


SCRIPT = """
<script>
(() => {
const data = __DATA__;
const answers = data.sent ? data.sent.slice() : data.questions.map(() => null);
let sent = data.sent ? JSON.stringify(data.sent) : null, pending = false;
const go = document.getElementById('go'), status = document.getElementById('status');
const oneLine = t => t.replace(/\\s*\\n\\s*/g, ' ').trim();
const reply = () => answers.map(a => !a ? null : 'name' in a ? {name: a.name} : a.other.trim() ? {other: a.other.trim()} : null);
// The app takes 500 characters a send: with the questions if they fit, else numbered, else by option number.
function message() {
  const head = 'Visualize ' + data.id + ':\\n';
  const build = style => head + reply().map((a, i) => {
    const q = data.questions[i];
    const said = 'other' in a ? 'Something else: ' + oneLine(a.other)
      : 'Go with: ' + (style === 2 ? 'option ' + (q.names.indexOf(a.name) + 1) : a.name);
    return (i + 1) + '. ' + (style === 0 ? oneLine(q.question) + ' ' : '') + said;
  }).join('\\n');
  return [0, 1, 2].map(build).find(t => t.length <= 500) || build(2);
}
function draw() {
  document.querySelectorAll('button.option').forEach(b => {
    const q = +b.dataset.q, a = answers[q];
    b.setAttribute('aria-pressed', !!a && a.name === data.questions[q].names[+b.dataset.o]);
  });
  document.querySelectorAll('input[data-other]').forEach(i => {
    const a = answers[+i.dataset.other];
    if (!a || !('other' in a)) i.value = '';
  });
  const r = reply(), done = JSON.stringify(r) === sent;
  go.disabled = pending || done || r.includes(null);
  status.textContent = done ? 'Sent' : '';
}
document.addEventListener('click', ev => {
  const b = ev.target.closest('button.option');
  if (!b) return;
  answers[+b.dataset.q] = {name: data.questions[+b.dataset.q].names[+b.dataset.o]};
  draw();
});
document.addEventListener('input', ev => {
  if (!ev.target.dataset.other) return;
  answers[+ev.target.dataset.other] = {other: ev.target.value};
  draw();
});
go.addEventListener('click', async () => {
  const text = message(), now = JSON.stringify(reply());
  pending = true; draw();
  let result = {ok: false};
  try { if (window.hermes && window.hermes.send) result = await window.hermes.send(text); } catch (err) {}
  pending = false;
  if (result && result.ok) { sent = now; draw(); return; }
  draw();
  status.textContent = result && result.error === 'throttled'
    ? 'Too soon, press Confirm again.' : "This view can't send. Copy this as your reply:";
  if (!result || result.error !== 'throttled') document.getElementById('copy').textContent = text;
});
draw();
})();
</script>
"""


def choice(identifier: str, questions: list, sent: list | None = None) -> str:
    """One card for a set of questions with one Confirm button; `sent` marks what was already answered."""
    other_max = min(300, 360 // len(questions))
    body = "".join(_question(i, q, sent[i] if sent else None, other_max) for i, q in enumerate(questions))
    data = {"id": identifier, "sent": sent,
            "questions": [{"question": q["question"], "names": [o["name"] for o in q["options"]]} for q in questions]}
    # `<` must not reach the script as itself, or a question could close it.
    payload = json.dumps(data).replace("<", "\\u003c")
    return _document(
        f'<div class="wrap">{body}<div class="foot"><button type="button" class="go" id="go" disabled>Confirm</button>'
        f'<output id="status" class="quiet"></output><pre id="copy"></pre></div></div>'
        + SCRIPT.replace("__DATA__", payload))
