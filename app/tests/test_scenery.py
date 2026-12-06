import sys
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))


class SceneryTests(unittest.TestCase):
    def test_locations_and_residents_follow_content(self):
        from scenery import illustration

        prism = illustration("physics", {"scene": "棱镜小屋", "example": "白光穿过玻璃棱镜，在墙上形成光带。"})
        orchard = illustration("biology", {"scene": "藤蔓果园", "example": "园丁沿果树的枝条寻找花粉。"})
        self.assertNotEqual(prism["backdrop"], orchard["backdrop"])
        self.assertNotEqual(prism["resident"], orchard["resident"])
        self.assertTrue(prism["residentName"])
        self.assertLess(prism["variation"], 1000)
        for entry in (prism, orchard):
            self.assertTrue((APP / "web" / entry["backdrop"].lstrip("/")).is_file())
            self.assertTrue((APP / "web" / entry["resident"].lstrip("/")).is_file())
