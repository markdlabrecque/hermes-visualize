"""Markdown for a terminal or messaging chat, where nothing draws."""

from __future__ import annotations

from .spec import number


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def _table(columns: list, rows: list) -> str:
    lines = ["| " + " | ".join(map(_cell, columns)) + " |", "|" + " --- |" * len(columns)]
    return "\n".join(lines + ["| " + " | ".join(map(_cell, row)) + " |" for row in rows])


def _figure(figure: dict) -> str:
    kind, unit = figure["kind"], figure.get("unit")
    if kind == "numbers":
        return "\n".join(f"- **{i['value']}** {i['label']}" for i in figure["items"])
    if kind == "table":
        return _table(figure["columns"], figure["rows"])
    if kind == "bars":
        names = figure.get("series") or ["Value"]
        return _table(["", *names], [[i["label"], *[number(v, unit) for v in i["values"]]] for i in figure["items"]])
    if kind == "lines":
        return _table(["", *[s["name"] for s in figure["series"]]],
                      [[x, *[number(s["values"][n], unit) for s in figure["series"]]]
                       for n, x in enumerate(figure["x"])])
    return _table(["", figure["x"], figure["y"]],
                  [[p["label"], number(p["x"]), number(p["y"])] for p in figure["points"]])


def explanation(args: dict) -> str:
    parts = [f"**{args['title']}**", args["answer"]]
    for block in args["blocks"]:
        parts += [f"**{block['heading']}**: {block['takeaway']}", _figure(block["figure"])]
    if args.get("notes"):
        parts.append("How this is known:\n" + "\n".join(f"- {note}" for note in args["notes"]))
    return "\n\n".join(parts)


def choice(questions: list) -> str:
    parts = []
    for n, question in enumerate(questions, 1):
        lines = [f"**{n}. {question['question']}**"]
        for letter, option in zip("abcd", question["options"]):
            scores = ", ".join(f"{c} {s}/5" for c, s in zip(question["criteria"], option["scores"]))
            default = " (recommended)" if option.get("default") else ""
            lines.append(f"{letter}) {option['name']}{default}: {scores}. Gets {option['gets']}; gives up {option['gives']}.")
        parts.append("\n".join(lines))
    return "\n\n".join(parts)
