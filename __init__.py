"""Visualize: findings and choices drawn inline. A Hermes port of the Pi Roam plugin `mark.visualize`."""

from __future__ import annotations

import json
import logging
import re
import sys
import time
import uuid
from pathlib import Path

from . import conduit, page, spec, text

logger = logging.getLogger(__name__)

REPLY = re.compile(r"^Visualize ([0-9a-f]{12}):\n(.+)\Z", re.S)

CHOOSE_DESCRIPTION = (
    "Shows the person 1 to 8 questions inline, confirmed together with one button: put all the questions of a round in "
    "one call. Each has 2 to 4 options compared on 2 to 6 short criteria (two make a grid, the first up and the second "
    "across; three or more a radar per option). Each option has one score per criterion, 1 to 5, higher is always "
    "better (so name a cost criterion 'Savings'), what it gets and what it gives up, and `default: true` on the one you "
    "recommend. Scores are your judgment, not measurements. Their picks, or their own words in place of one, reach you "
    "together as their next message. Follow the `do_next` of the result."
)
EXPLAIN_DESCRIPTION = (
    "Explains a finding inline: `answer` (one sentence, first), then 1 to 8 blocks, each a heading, the one sentence "
    "its figure shows (`takeaway`) and a figure: numbers (the deciding figures, large), bars (compare amounts), lines "
    "(change over ordered x), scatter (two measures), table (exact or worded facts; `mark` the row that matters). Put "
    "evidence and what you did not check in `notes`. Real data only, never invented. Use it for findings with numbers, "
    "comparisons, change over time or many facts; plain text for simple answers. Follow the `do_next` of the result."
)
ASK_TEXT = (
    "Visualize: when the person in this chat has to decide between options that trade off on two or more things (a "
    "grilling or design round, a proposed approach to confirm), ask with visualize_choose instead of prose or clarify, "
    "also where a skill gives a written question format. Make one call per round with all its independent questions. "
    "Compare on criteria that differ between the options and mark your recommendation `default`. Then end your turn; "
    "the picks arrive together as one message. A plain yes/no or an open question stays with clarify or prose."
)
SENT_CONTEXT = (
    "[visualize] This message is the person pressing Confirm on your choice card: take each line as their answer and "
    "carry on, replying normally. The card already shows Sent; don't edit its file."
)


def _data_dir() -> Path:
    from hermes_constants import get_hermes_home

    path = Path(get_hermes_home()) / "plugin-data" / "visualize"
    path.mkdir(parents=True, exist_ok=True)
    return path


def detect_surface() -> str:
    """Best effort from the connection bound to this turn; the call's `surface` overrides it."""
    try:
        transport = getattr(sys.modules.get("tui_gateway.transport"), "current_transport", lambda: None)()
        peers = transport.transports() if callable(getattr(transport, "transports", None)) else [transport]
        for peer in peers:
            headers = getattr(getattr(peer, "_ws", None), "headers", None)
            if headers is not None and str(headers.get("x-conduit-client") or "").lower() == "conduit":
                return "conduit"
        session = getattr(sys.modules.get("gateway.session_context"), "get_session_env", None)
        platform = (session("HERMES_SESSION_PLATFORM", "") if session else "").lower()
        if platform not in ("", "local", "desktop", "tui", "cli"):
            return "text"
    except Exception:  # noqa: BLE001 — unknown: draw for desktop
        logger.debug("visualize: surface unreadable", exc_info=True)
    return "desktop"


# The desktop half pings every 10 minutes while it is loaded and on.
DESKTOP_FRESH_SECONDS = 20 * 60


def _native() -> bool:
    try:
        return time.time() - (_data_dir() / "desktop-seen").stat().st_mtime < DESKTOP_FRESH_SECONDS
    except OSError:
        return False


def _write(kind: str, identifier: str, args: dict, html: str) -> dict:
    """Keep a card for the desktop half (`<id>.json`) and as a page, and say which line draws it."""
    folder = _data_dir()
    card = {"kind": kind, "args": {k: v for k, v in args.items() if k != "surface"}, "sent": None}
    (folder / f"{identifier}.json").write_text(json.dumps(card), encoding="utf-8")
    path = folder / f"{kind}-{identifier}.html"
    path.write_text(html, encoding="utf-8")
    native = _native()
    line = f'::visualize{{id="{identifier}"}}' if native else f'::preview{{file="{path}"}}'
    return {"surface": "desktop", "native": native, "file": str(path), "do_next": (
        f"Put this line alone on its own line in your reply: {line}\nAdd at most two lines; don't repeat what it shows.")}


def _board(arguments: dict) -> dict:
    return {"surface": "conduit", "conduit_show": arguments, "do_next": (
        "Call conduit_show (through tool_call if it is deferred) with exactly the arguments in `conduit_show`. "
        "Then add at most two lines; don't repeat what the cards show.")}


def _markdown(body: str) -> dict:
    return {"surface": "text", "markdown": body, "do_next": "Put `markdown` in your reply as it is."}


def _run(args: dict, problem, build) -> str:
    wrong = problem(args)
    if wrong:
        return json.dumps({"error": f"visualize: {wrong}"})
    try:
        return json.dumps(build(args.get("surface") or detect_surface()), ensure_ascii=False)
    except Exception as error:  # noqa: BLE001 — a tool answers, never raises
        logger.warning("visualize failed", exc_info=True)
        return json.dumps({"error": f"visualize: could not draw: {error}"})


def explain(args: dict, **_) -> str:
    def build(surface: str) -> dict:
        if surface == "conduit":
            return _board(conduit.explanation(args))
        if surface == "text":
            return _markdown(text.explanation(args))
        return _write("explain", uuid.uuid4().hex[:12], args, page.explanation(args))

    return _run(args, spec.explain_problem, build)


def choose(args: dict, **_) -> str:
    def build(surface: str) -> dict:
        identifier = uuid.uuid4().hex[:12]
        questions = args["questions"]
        if surface == "conduit":
            return _board(conduit.choice(identifier, questions))
        if surface == "text":
            return _markdown(text.choice(questions))
        return _write("choose", identifier, args, page.choice(identifier, questions))

    return _run(args, spec.choose_problem, build)


def parse_reply(body: str, questions: list) -> list | None:
    """The answers in a card's message, one per question, or None if it isn't one."""
    lines = body.split("\n")
    if len(lines) != len(questions):
        return None
    answers = []
    for n, (line, question) in enumerate(zip(lines, questions), 1):
        flat = re.sub(r"\s*\n\s*", " ", question["question"]).strip()
        rest = line.removeprefix(f"{n}. ").removeprefix(f"{flat} ")
        names = [o["name"] for o in question["options"]]
        if rest.startswith("Something else: "):
            answers.append({"other": rest.removeprefix("Something else: ")})
            continue
        said = rest.removeprefix("Go with: ")
        if said in names:
            answers.append({"name": said})
        elif said in [f"option {i + 1}" for i in range(len(names))]:
            answers.append({"name": names[int(said.split()[1]) - 1]})
        else:
            return None
    return answers


def mark_sent(user_message=None, **_):
    """pre_llm_call: redraw an answered card as Sent, so it stays so after a reload."""
    try:
        match = REPLY.match(user_message.strip()) if isinstance(user_message, str) else None
        if not match:
            return None
        identifier, body = match.groups()
        folder = _data_dir()
        card = json.loads((folder / f"{identifier}.json").read_text(encoding="utf-8"))
        if card["kind"] != "choose":
            return None
        questions = card["args"]["questions"]
        answers = parse_reply(body, questions)
        if answers is None:
            return None
        (folder / f"{identifier}.json").write_text(json.dumps({**card, "sent": answers}), encoding="utf-8")
        (folder / f"choose-{identifier}.html").write_text(page.choice(identifier, questions, answers), encoding="utf-8")
        return {"context": SENT_CONTEXT}
    except FileNotFoundError:
        return None
    except Exception:  # noqa: BLE001 — marking is a nicety; the turn goes on
        logger.warning("visualize: could not mark a card sent", exc_info=True)
        return None


def ask_section(info) -> str:
    return ASK_TEXT if info.get("platform") == "desktop" else ""


def register(ctx) -> None:
    for name, handler, description, parameters, emoji in (
        ("visualize_choose", choose, CHOOSE_DESCRIPTION, spec.CHOOSE_PARAMETERS, "⚖️"),
        ("visualize_explain", explain, EXPLAIN_DESCRIPTION, spec.EXPLAIN_PARAMETERS, "📊"),
    ):
        ctx.register_tool(
            name=name, toolset="visualize", handler=handler, emoji=emoji,
            schema={"name": name, "description": description, "parameters": parameters},
        )
    ctx.register_hook("pre_llm_call", mark_sent)
    ctx.register_system_prompt_section("visualize", ask_section)
