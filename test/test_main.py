import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "src"))   # kvuli importu ze src slozky

from main import App, day_name, format_schedule


class TestApp(unittest.TestCase):

    def test_day_name(self):
        self.assertEqual(day_name(0), "Po (tyden 1)")
        self.assertEqual(day_name(13), "Ne (tyden 2)")

    def test_format_schedule(self):
        lines = format_schedule([("Adam", "Eva"), ("Cyril",)]).split("\n")
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[1].split(), ["Po", "(tyden", "1)", "Adam,", "Eva", "Cyril"])

    def test_nothing_starts_by_itself(self):
        app = App(os.path.join(ROOT, "configs", "vt2.json"))
        self.assertEqual(app.state(), "ready")

    def test_load(self):
        self.assertIsNotNone(App(os.path.join(ROOT, "configs", "vt2.json")).load())
        self.assertIsNone(App(os.path.join(ROOT, "configs", "r5x.json")).load())   # nejde obsadit
        self.assertIsNone(App("neexistuje.json").load())


if __name__ == "__main__":
    unittest.main()