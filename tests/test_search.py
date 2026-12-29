import json
import shutil
import tempfile
import unittest
from pathlib import Path
from fair import read, search


class SearchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name) / "examples"
        shutil.copytree("examples", folder)
        self.policy = folder / "policy.json"
        self.alt = folder / "alternatives.json"

    def change(self, path, **updates):
        obj = read(path)
        (obj if isinstance(obj, dict) else obj[0]).update(updates)
        path.write_text(json.dumps(obj), encoding="utf-8")

    def test_choices(self):
        result = search(self.policy)
        self.assertEqual([r["id"] for r in result["ranked"]], ["Demo D", "Demo A"])
        self.assertEqual({r["id"] for r in result["excluded"]}, {"Demo B", "Demo C"})
        self.assertEqual(len(result["steps"]), 2)

    def test_source_order_changes_steps_but_not_ranking(self):
        sources = read(self.policy)["sources"]
        before = search(self.policy)
        self.change(self.policy, sources=sources[::-1])
        after = search(self.policy)

        self.assertEqual(
            [(r["id"], r["score"]) for r in before["ranked"]],
            [(r["id"], r["score"]) for r in after["ranked"]],
        )
        self.assertEqual(
            {r["id"] for r in before["excluded"]},
            {r["id"] for r in after["excluded"]},
        )
        self.assertEqual([s["source"] for s in before["steps"]], sources)
        self.assertEqual([s["source"] for s in after["steps"]], sources[::-1])

    def test_user_controls_weights(self):
        self.change(self.policy, priorities={"long-cable": 4})
        self.assertEqual(search(self.policy)["ranked"][0]["id"], "Demo A")

    def test_sales_do_not_change_rank(self):
        before = search(self.policy)
        self.change(self.alt, sales=10000000, brand="Example")
        self.assertEqual(before, search(self.policy))

    def test_unavailable_source_blocks_partial_ranking(self):
        self.alt.unlink()
        result = search(self.policy)
        self.assertEqual((result["status"], result["ranked"]), ("blocked", []))

    def test_unknown_disclosure(self):
        self.change(self.alt, sponsored=None)
        self.assertEqual(len(search(self.policy)["ranked"]), 1)

    def test_conflict(self):
        self.change(self.alt, id="Demo A")
        self.assertEqual(search(self.policy)["ranked"], [])

    def test_invalid_weight(self):
        self.change(self.policy, priorities={"long-cable": -1})
        self.assertEqual(search(self.policy)["status"], "blocked")

    def test_no_match(self):
        self.assertEqual(search(self.policy, ["speaker"])["ranked"], [])
