import json
import sys
import unittest
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
from scenery import illustration


class CatalogTests(unittest.TestCase):
    def test_each_scope_offers_distinct_playable_concepts_with_illustrations(self):
        seen_ids, seen_terms, seen_scenes = set(), set(), set()
        paintings = set()
        models = {"orbit", "wave", "flow", "balance", "particles", "network", "geometry", "growth", "mirror"}
        for category in ("general", "physics", "math", "chemistry", "biology"):
            items = json.loads((APP / "data" / f"{category}.json").read_text(encoding="utf-8"))
            scopes = Counter(item["scope"] for item in items)
            if category == "general":
                self.assertEqual(set(scopes), {"具体名词", "抽象名词", "动词", "性质词", "关系词", "文化概念"})
            else:
                self.assertEqual(set(scopes), {"初中", "高中", "大学"})
            self.assertGreaterEqual(min(scopes.values()), 5)
            for item in items:
                with self.subTest(concept=item["id"]):
                    for key in ("id", "term", "scope", "clue", "definition", "example", "boundary", "scene"):
                        self.assertTrue(isinstance(item.get(key), str) and item[key].strip(), key)
                    self.assertNotIn(item["id"], seen_ids)
                    self.assertNotIn((category, item["scope"], item["term"]), seen_terms)
                    self.assertNotIn(item["scene"], seen_scenes)
                    seen_ids.add(item["id"])
                    seen_terms.add((category, item["scope"], item["term"]))
                    seen_scenes.add(item["scene"])
                    for name in [item["term"], *item.get("aliases", [])]:
                        self.assertNotIn(name, item["clue"] + item["scene"])
                    self.assertIn(item["model"], models)
                    self.assertGreaterEqual(len(set(item["objects"])), 2)
                    visual = illustration(category, item)
                    painting = illustration(category, item, revealed=True)["backdrop"]
                    self.assertNotEqual(visual["backdrop"], painting)
                    self.assertNotIn(painting, paintings)
                    paintings.add(painting)
                    for path in [visual["backdrop"], visual["resident"], painting]:
                        self.assertTrue((APP / "web" / path.lstrip("/")).is_file(), path)
