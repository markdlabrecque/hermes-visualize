"""The same findings and choices as arguments for Conduit's `conduit_show`, which draws natively on the phone.

A `::preview` page can't send from Conduit, so a choice is a card with fields and a tap button.
"""

from __future__ import annotations

import json

from .spec import number

# The phone draws charts inside a composed card (kind chart), and standalone line, bar, area and pie cards, 24
# labels at most (learned from `conduit_show` itself). So figures are cards of their own, and what it can't chart is a
# table. A question is 5 sections (heading, labels, charts, picks, detail) of the 8 a card may have, so one to a card.
PER_CARD = 1
MAX_CARDS = 12
CHART_LABELS = 24
TABLE_ROWS = 50


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _text(text: str, role: str = "body") -> dict:
    return {"kind": "text", "role": role, "text": _clip(text, 500)}


def _tables(columns: list, rows: list) -> list[dict]:
    """Table cards: 6 columns and 50 rows each at most, so a bigger one is split, the first column repeated."""
    parts = [[0, *range(start, min(start + 5, len(columns)))] for start in range(1, len(columns), 5)]
    return [{"type": "table", "table": {
        "columns": [_clip(columns[i] or " ", 40) for i in part],
        "rows": [[_clip(row[i] or " ", 80) for i in part] for row in rows[start:start + TABLE_ROWS]]}}
        for part in parts for start in range(0, len(rows), TABLE_ROWS)]


def _chart(kind: str, labels: list, series: list, unit: str | None) -> list[dict]:
    chart = {"kind": kind, "labels": [_clip(v, 24) for v in labels],
             "series": [{"name": _clip(name, 40), "values": values} for name, values in series]}
    if unit:
        chart["unit"] = unit
    return [{"type": "chart", "chart": chart}]


def _figure(figure: dict) -> list[dict]:
    """The cards that draw one figure."""
    kind, unit = figure["kind"], figure.get("unit")
    if kind == "numbers":
        return [{"type": "stats", "stats": [{"value": i["value"], "label": _clip(i["label"], 40)}
                                            for i in figure["items"]]}]
    if kind == "bars":
        items, mark = figure["items"], figure.get("mark")
        labels = [("★ " if item["label"] == mark else "") + item["label"] for item in items]
        names = figure.get("series") or ["Value"]
        if len(labels) > CHART_LABELS:
            return _tables(["", *names], [[label, *[number(v, unit) for v in item["values"]]]
                                          for label, item in zip(labels, items)])
        return _chart("bar", labels, [(n, [item["values"][i] for item in items]) for i, n in enumerate(names)], unit)
    if kind == "lines":
        series = figure["series"]
        if len(figure["x"]) > CHART_LABELS:
            return _tables(["", *[s["name"] for s in series]],
                           [[x, *[number(s["values"][i], unit) for s in series]] for i, x in enumerate(figure["x"])])
        return _chart("line", figure["x"], [(s["name"], s["values"]) for s in series], unit)
    if kind == "scatter":
        return _tables(["", figure["x"], figure["y"]],
                       [[p["label"], number(p["x"]), number(p["y"])] for p in figure["points"]])
    columns, rows = figure["columns"], [list(row) for row in figure["rows"]]
    if figure.get("mark"):
        rows[figure["mark"] - 1][0] = "▶ " + rows[figure["mark"] - 1][0]
    return _tables(columns, rows)


def explanation(args: dict) -> dict:
    head = [{"type": "callout", "callout": {"tone": "tip", "text": args["answer"]}}]
    notes = []
    if args.get("notes"):
        notes = [{"type": "composed", "title": "How this is known", "sections": [
            {"more": True, "items": [_text(f"• {note}", "caption") for note in args["notes"][i:i + 6]]}
            for i in range(0, len(args["notes"]), 6)]}]
    drawn = [(block, _figure(block["figure"])) for block in args["blocks"]]
    spare = MAX_CARDS - len(head) - len(notes) - sum(len(cards) for _, cards in drawn)
    cards = list(head)
    for block, figures in drawn:
        takeaway = block["takeaway"]
        # A card's title holds 80 characters: a longer takeaway gets a card above its figure while there is room.
        if len(takeaway) > 80 and spare > 0:
            spare -= 1
            cards.append({"type": "composed", "title": block["heading"], "sections": [{"items": [_text(takeaway)]}]})
            takeaway = block["heading"]
        cards += [{**card, "title": _clip(takeaway, 80)} for card in figures]
    cards += notes
    return {"title": _clip(args["title"], 80), "cards": cards[:MAX_CARDS]}


def choice(identifier: str, questions: list) -> dict:
    """One card per question:  heading, a chart per option side by side, and radio-style buttons.

    Conduit cards have no hover and cannot hide an element, so the pick is shown with a green "✓ Selected" label above
    the chosen option's chart. The label is a text element whose text follows the pick (`q<n>` holds it, `derive` works
    out each label on the device): a blank one falls back to its own text, so the others carry a small dot as theirs.
    """
    cards = []
    groups = [questions[i:i + PER_CARD] for i in range(0, len(questions), PER_CARD)]
    for at, group in enumerate(groups):
        sections, state, names, derived = [], [], [], []
        for offset, question in enumerate(group):
            n = at * PER_CARD + offset + 1
            options = question["options"]
            criteria = [_clip(c, 24) for c in question["criteria"]]
            picked = [o["name"] for o in options if o.get("default")]
            # Starts on the recommended option, else the first. A starting value that is not one of the options makes
            # the app add an extra "–" segment for "nothing picked", so there is always a real pick.
            state.append({"name": f"q{n}", "text": (picked or [options[0]["name"]])[0]})
            names.append(f"const N{n}={json.dumps([o['name'] for o in options])};")
            derived.append(f"for(let i=0;i<N{n}.length;i++)o['s{n}_'+i]=s.q{n}===N{n}[i]?'\u2713 Selected':'\u2007';")
            columns = 2 if len(options) > 3 else len(options)
            head = [_text(f"{n}. {question['question']}", "heading")]
            if picked:
                head.append(_text(f"Recommended: {picked[0]}", "caption"))
            sections.append({"items": head})
            # A grid section per row of options: that row's "Selected" labels, then its charts under them. With four
            # options (two columns) each chart row so has its own label row; two whole-question grids would put every
            # label above the first row of charts. A section holds 6 items at most, and a row is 3 labels + 3 charts.
            for row in range(0, len(options), columns):
                chunk = range(row, min(row + columns, len(options)))
                cells = [{"kind": "text", "role": "caption", "tone": "good", "text": "\u00b7",
                          "bind": [{"to": "text", "expr": f"s{n}_{i}"}]} for i in chunk]
                cells += [{"kind": "chart", "label": _clip(options[i]["name"], 40),
                           "chart": {"kind": "bar", "labels": criteria,
                                     "series": [{"name": _clip(options[i]["name"], 40), "values": options[i]["scores"]}]}}
                          for i in chunk]
                sections.append({"layout": "grid", "columns": columns, "items": cells})
            sections.append({"items": [
                {"kind": "field", "id": f"q{n}", "input": "segmented", "label": f"Question {n}: your pick",
                 "options": [o["name"] for o in options], "bind": [{"to": "value", "expr": f"q{n}"}]},
                {"kind": "field", "id": f"other{n}", "input": "text", "label": f"Question {n}: something else"}]})
            sections.append({"more": True, "items": [
                _text(f"{o['name']}. Gets: {o['gets']}. Gives up: {o['gives']}.") for o in options]})
        code = "\n".join([*names, "function derive(s){const o={};" + "".join(derived) + "return o;}"])
        part = f" ({at + 1} of {len(groups)})" if len(groups) > 1 else ""
        live = f"visualize-{identifier}-{at + 1}"
        cards.append({"type": "composed", "title": f"Your call{part}", "live": live, "sections": sections,
                      "state": state, "code": code,
                      "actions": [{"label": "Confirm", "action": "tap", "style": "primary", "id": live}]})
    return {"title": "Choose", "cards": cards}
