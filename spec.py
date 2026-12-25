"""What the two tools take, and why a call cannot be drawn. Ported from pi-visualize's choice.ts and explain.ts."""

from __future__ import annotations

from typing import Any


def _str(maximum: int, minimum: int = 1) -> dict:
    return {"type": "string", "minLength": minimum, "maxLength": maximum}


def _arr(items: dict, minimum: int, maximum: int) -> dict:
    return {"type": "array", "items": items, "minItems": minimum, "maxItems": maximum}


def _obj(required: list[str], **properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


_SCORE = {"type": "integer", "minimum": 1, "maximum": 5}
_NUM = {"type": "number"}
_LABEL = _str(80)
_UNIT = _str(16)

_OPTION = _obj(["name", "scores", "gets", "gives"], name=_str(60), scores=_arr(_SCORE, 2, 6), gets=_str(160),
               gives=_str(160), default={"type": "boolean"})
_QUESTION = _obj(["question", "criteria", "options"], question=_str(200), criteria=_arr(_str(24), 2, 6),
                 options=_arr(_OPTION, 2, 4))


def _figure(kind: str, required: list[str], **properties: dict) -> dict:
    return _obj(["kind", *required], kind={"type": "string", "enum": [kind]}, **properties)


_FIGURES = [
    _figure("table", ["columns", "rows"], columns=_arr(_str(60, 0), 2, 8), rows=_arr(_arr(_str(200, 0), 2, 8), 1, 40),
            mark={"type": "integer", "minimum": 1}),
    _figure("bars", ["items"], unit=_UNIT, series=_arr(_LABEL, 1, 4),
            items=_arr(_obj(["label", "values"], label=_LABEL, values=_arr(_NUM, 1, 4)), 1, 30), mark=_LABEL),
    _figure("lines", ["x", "series"], unit=_UNIT, x=_arr(_str(24), 2, 60),
            series=_arr(_obj(["name", "values"], name=_LABEL, values=_arr(_NUM, 1, 60)), 1, 4)),
    _figure("scatter", ["x", "y", "points"], x=_LABEL, y=_LABEL,
            points=_arr(_obj(["label", "x", "y"], label=_str(24), x=_NUM, y=_NUM), 2, 30)),
    _figure("numbers", ["items"], items=_arr(_obj(["value", "label"], value=_str(24), label=_LABEL), 1, 4)),
]

_SURFACE = {
    "type": "string", "enum": ["desktop", "conduit", "text"],
    "description": "Where the person is reading. Leave unset normally. Set 'conduit' when this turn carries a "
                   "Conduit note (the person is on the phone app), 'text' for a terminal or messaging chat.",
}

CHOOSE_PARAMETERS = _obj(["questions"], questions=_arr(_QUESTION, 1, 8), surface=_SURFACE)
EXPLAIN_PARAMETERS = _obj(
    ["title", "answer", "blocks"], title=_str(120), answer=_str(300),
    blocks=_arr(_obj(["heading", "takeaway", "figure"], heading=_LABEL, takeaway=_str(240),
                     figure={"anyOf": _FIGURES}), 1, 8),
    notes=_arr(_str(400), 1, 12), surface=_SURFACE)


def shape_problem(value: Any, schema: dict, path: str = "args") -> str | None:
    """The first way `value` misses `schema` (only the keywords used above), or None."""
    if "anyOf" in schema:
        kind = value.get("kind") if isinstance(value, dict) else None
        for branch in schema["anyOf"]:
            if branch["properties"]["kind"]["enum"] == [kind]:
                return shape_problem(value, branch, path)
        return f"{path}.kind must be one of table, bars, lines, scatter, numbers"
    kind = schema["type"]
    if kind == "object":
        if not isinstance(value, dict):
            return f"{path} must be an object"
        for key in schema["required"]:
            if key not in value:
                return f"{path}.{key} is missing"
        for key, each in value.items():
            if key not in schema["properties"]:
                return f"{path}.{key} is not a field"
            wrong = shape_problem(each, schema["properties"][key], f"{path}.{key}")
            if wrong:
                return wrong
    elif kind == "array":
        if not isinstance(value, list) or not schema["minItems"] <= len(value) <= schema["maxItems"]:
            return f"{path} must be a list of {schema['minItems']} to {schema['maxItems']}"
        for index, each in enumerate(value):
            wrong = shape_problem(each, schema["items"], f"{path}[{index}]")
            if wrong:
                return wrong
    elif kind == "string":
        if not isinstance(value, str) or not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 10**6):
            return f"{path} must be text of {schema.get('minLength', 0)} to {schema.get('maxLength')} characters"
        if "enum" in schema and value not in schema["enum"]:
            return f"{path} must be one of {', '.join(schema['enum'])}"
    elif kind == "boolean":
        if not isinstance(value, bool):
            return f"{path} must be true or false"
    else:
        # NaN and infinity fail the comparison with themselves or the bound below.
        number = isinstance(value, int if kind == "integer" else (int, float)) and not isinstance(value, bool)
        if not number or not -1e300 < value < 1e300:
            return f"{path} must be {'a whole number' if kind == 'integer' else 'a number'}"
        if not schema.get("minimum", value) <= value <= schema.get("maximum", value):
            return f"{path} is out of range"
    return None


def choose_problem(args: dict) -> str | None:
    wrong = shape_problem(args, CHOOSE_PARAMETERS)
    if wrong:
        return wrong
    for number, question in enumerate(args["questions"], 1):
        options = question["options"]
        width = len(question["criteria"])
        if any(len(option["scores"]) != width for option in options):
            return f"question {number}: give each option one score per criterion ({width})"
        if len({option["name"] for option in options}) != len(options):
            return f"question {number}: option names must differ"
        if sum(bool(option.get("default")) for option in options) > 1:
            return f"question {number}: at most one option is the default"
    return None


def _figure_problem(figure: dict) -> str | None:
    kind = figure["kind"]
    if kind == "table":
        if any(len(row) != len(figure["columns"]) for row in figure["rows"]):
            return "every row needs one cell per column"
        if figure.get("mark", 0) > len(figure["rows"]):
            return "mark names no row"
    elif kind == "bars":
        width = len(figure.get("series") or [None])
        if any(len(item["values"]) != width for item in figure["items"]):
            return "every item needs one value per series"
        if "mark" in figure and all(item["label"] != figure["mark"] for item in figure["items"]):
            return "mark names no item"
    elif kind == "lines":
        if any(len(line["values"]) != len(figure["x"]) for line in figure["series"]):
            return "every line needs one value per x label"
    return None


def explain_problem(args: dict) -> str | None:
    wrong = shape_problem(args, EXPLAIN_PARAMETERS)
    if wrong:
        return wrong
    for number, block in enumerate(args["blocks"], 1):
        wrong = _figure_problem(block["figure"])
        if wrong:
            return f"figure {number}: {wrong}"
    return None


def number(value: float, unit: str | None = None) -> str:
    text = f"{value:,.4f}".rstrip("0").rstrip(".")
    text = "0" if text == "-0" else text
    return f"{text} {unit}" if unit else text


def value_range(values: list, zero: bool = False) -> tuple[float, float]:
    """The range an axis covers, never empty; `zero` takes zero in, as a bar's length must."""
    low = min([*values, 0] if zero else values)
    high = max([*values, 0] if zero else values)
    return (low, low + 1) if low == high else (low, high)


def place(value: float, bounds: tuple[float, float]) -> float:
    return (value - bounds[0]) / (bounds[1] - bounds[0])
