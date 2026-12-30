import os
import sys
import unittest
from itertools import islice, product

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "src"))   # kvuli importu ze src slozky

from config import load_config
from solver import Solver, find_impossible_day


def load(name):
    return load_config(os.path.join(ROOT, "configs", name))


class TestSolver(unittest.TestCase):

    def test_vo1_all_solutions(self):
        solver = Solver(load("vo1.json"))
        found = [tuple(schedule) for schedule in solver.search([], 4)]

        # hruba sila: vsech 16 moznosti, plati ty, kde den a noc nema stejny lekar
        expected = []
        for teams in product([("Adam",), ("Barbora",)], repeat=4):
            if teams[0] != teams[1] and teams[2] != teams[3]:
                expected.append(teams)

        self.assertEqual(len(found), 4)
        self.assertEqual(sorted(found), sorted(expected))

    def test_split_search(self):
        # hledani rozdelene na zacatky musi najit totez co hledani vcelku
        config = load("vt2.json")
        config["days"] = 3
        solver = Solver(config)
        whole = list(solver.search([], 6))
        parts = []
        for start in solver.search([], 2):
            parts.extend(solver.search(start, 6))
        self.assertGreater(len(whole), 0)
        self.assertEqual(whole, parts)

    def test_vu3_ten_different(self):
        solver = Solver(load("vu3.json"))
        found = [tuple(schedule) for schedule in islice(solver.search([], 14), 10)]
        self.assertEqual(len(set(found)), 10)

    def test_o4v_one_schedule(self):
        solver = Solver(load("o4v.json"))
        schedule = next(solver.search([], 56))
        self.assertEqual(len(schedule), 56)

    def test_impossible_day(self):
        self.assertEqual(find_impossible_day(load("r5x.json")), 4)   # patek
        for name in ("vo1.json", "vt2.json", "vu3.json", "o4v.json"):
            with self.subTest(name=name):
                self.assertIsNone(find_impossible_day(load(name)))


if __name__ == "__main__":
    unittest.main()