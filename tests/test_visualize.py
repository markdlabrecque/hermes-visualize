import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec_ = importlib.util.spec_from_file_location("visualize_plugin", ROOT / "__init__.py",
                                               submodule_search_locations=[str(ROOT)])
plugin = importlib.util.module_from_spec(spec_)
sys.modules["visualize_plugin"] = plugin
spec_.loader.exec_module(plugin)

FIXTURES = json.loads((ROOT / "tests" / "fixtures.json").read_text())
CONDUIT = Path(os.environ.get("CONDUIT_PLUGIN", Path.home() / ".hermes/plugins/conduit_push"))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        constants = types.ModuleType("hermes_constants")
        constants.get_hermes_home = lambda: self.tmp.name
        before = sys.modules.get("hermes_constants")
        sys.modules["hermes_constants"] = constants
        self.addCleanup(lambda: sys.modules.__setitem__("hermes_constants", before) if before
                        else sys.modules.pop("hermes_constants"))


class Validation(Base):
    def test_fixtures_are_valid(self):
        self.assertIsNone(plugin.spec.choose_problem(FIXTURES["choose"]))
        self.assertIsNone(plugin.spec.explain_problem(FIXTURES["explain"]))

    def test_refuses_what_cannot_be_drawn(self):
        for change, expected in (
            (lambda q: q["options"][0]["scores"].append(3), "one score per criterion"),
            (lambda q: q["options"][1].update(name=q["options"][0]["name"]), "names must differ"),
            (lambda q: [o.update(default=True) for o in q["options"]], "at most one"),
            (lambda q: q["options"][0].update(scores=[9, 9]), "out of range"),
        ):
            args = json.loads(json.dumps(FIXTURES["choose"]))
            change(args["questions"][0])
            self.assertIn(expected, json.loads(plugin.choose(args))["error"])
        args = json.loads(json.dumps(FIXTURES["explain"]))
        args["blocks"][0]["figure"] = {"kind": "bars", "items": [{"label": "a", "values": [1, 2]}]}
        self.assertIn("one value per series", json.loads(plugin.explain(args))["error"])
        args["blocks"][0]["figure"] = {"kind": "pie"}
        self.assertIn("kind must be one of", json.loads(plugin.explain(args))["error"])


class Pages(Base):
    def test_text_from_a_call_is_escaped(self):
        args = json.loads(json.dumps(FIXTURES["choose"]))
        args["questions"][0]["question"] = "</script><img src=x onerror=alert(1)>"
        result = json.loads(plugin.choose(args))
        html = Path(result["file"]).read_text()
        self.assertNotIn("<img src=x", html)
        self.assertEqual(html.count("</script>"), 1)

    def test_grid_puts_the_best_top_right(self):
        rows, columns, cells = plugin.page.grid({"options": [{"scores": [5, 5]}, {"scores": [1, 2]}]})
        self.assertEqual((rows, columns, cells), (2, 2, [(1, 2), (2, 1)]))

    def test_every_figure_draws(self):
        result = json.loads(plugin.explain(FIXTURES["explain"]))
        html = Path(result["file"]).read_text()
        for expected in ("<polyline", "class=\"big\"", "class=\"track\"", "aria-current", "How this is known", "↑ "):
            self.assertIn(expected, html)
        self.assertIn(f'::preview{{file="{result["file"]}"}}', result["do_next"])


class Sent(Base):
    def test_a_reply_marks_its_card(self):
        result = json.loads(plugin.choose(FIXTURES["choose"]))
        identifier = Path(result["file"]).stem.removeprefix("choose-")
        first, second = FIXTURES["choose"]["questions"]
        reply = (f"Visualize {identifier}:\n1. {first['question']} Go with: {first['options'][1]['name']}\n"
                 f"2. Something else: neither, wait")
        self.assertIn("context", plugin.mark_sent(user_message=reply))
        html = Path(result["file"]).read_text()
        self.assertIn('value="neither, wait"', html)
        self.assertEqual(html.count('aria-pressed="true" style'), 1)

    def test_the_desktop_half_gets_its_own_line_and_the_answers(self):
        data = Path(self.tmp.name) / "plugin-data" / "visualize"
        self.assertIn("::preview", json.loads(plugin.choose(FIXTURES["choose"]))["do_next"])
        (data / "desktop-seen").touch()
        result = json.loads(plugin.choose(FIXTURES["choose"]))
        identifier = Path(result["file"]).stem.removeprefix("choose-")
        self.assertIn(f'::visualize{{id="{identifier}"}}', result["do_next"])
        first = FIXTURES["choose"]["questions"][0]
        plugin.mark_sent(user_message=f"Visualize {identifier}:\n1. Go with: {first['options'][0]['name']}\n2. Go with: Managed")
        card = json.loads((data / f"{identifier}.json").read_text())
        self.assertEqual(card["sent"], [{"name": first["options"][0]["name"]}, {"name": "Managed"}])

    def test_other_messages_are_left_alone(self):
        for message in ("hello", "Visualize 000000000000:\n1. Go with: x", None, [{"type": "text"}]):
            self.assertIsNone(plugin.mark_sent(user_message=message))


@unittest.skipUnless((CONDUIT / "card_schema.py").exists(), "Conduit plugin not installed")
class Conduit(Base):
    """The boards go through the installed Conduit plugin's own validator: nothing dropped or cut."""

    def normalize(self, board):
        sys.path.insert(0, str(CONDUIT))
        self.addCleanup(sys.path.remove, str(CONDUIT))
        import card_schema

        notes = []
        cards = card_schema.normalize_cards(board["cards"], notes)
        self.assertEqual(notes, [])
        self.assertEqual(len(cards), len(board["cards"]))
        # What the validator takes but the phone's Conduit would turn into text or thin out.
        for card in cards:
            if card["type"] == "composed":
                self.assertLessEqual(len(card["sections"]), 8)
                kinds = {item["kind"] for section in card["sections"] for item in section["items"]}
                self.assertFalse(kinds & {"table"})
                for section in card["sections"]:
                    self.assertLessEqual(len(section["items"]), 6)
                    for item in section["items"]:
                        if item["kind"] == "chart":
                            self.assertEqual(item["chart"]["kind"], "bar")
                            self.assertLessEqual(len(item["chart"]["labels"]), 24)
            if card["type"] == "chart":
                self.assertIn(card["chart"]["kind"], ("line", "bar"))
                self.assertLessEqual(len(card["chart"]["labels"]), 24)
        return cards

    def test_explanation(self):
        self.normalize(json.loads(plugin.explain({**FIXTURES["explain"], "surface": "conduit"}))["conduit_show"])

    def test_long_figures_and_takeaways_fit(self):
        long = {"heading": "Long", "takeaway": "t" * 200, "figure": {
            "kind": "lines", "x": [str(i) for i in range(60)], "series": [{"name": "a", "values": [1] * 60}]}}
        args = {**FIXTURES["explain"], "blocks": [long] * 8, "surface": "conduit"}
        self.normalize(json.loads(plugin.explain(args))["conduit_show"])

    def test_eight_questions_keep_every_field(self):
        args = {"surface": "conduit", "questions": [FIXTURES["choose"]["questions"][1]] * 8}
        cards = self.normalize(json.loads(plugin.choose(args))["conduit_show"])
        fields = [i["id"] for c in cards for s in c["sections"] for i in s["items"] if i["kind"] == "field"]
        self.assertEqual(len(fields), 16)
        self.assertTrue(all(c["actions"][0]["action"] == "tap" for c in cards))


if __name__ == "__main__":
    unittest.main()
