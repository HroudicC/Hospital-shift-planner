import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "src"))   # kvuli importu ze src slozky

from config import load_config
from manager import SearchManager
from solver import Solver


class TestManager(unittest.TestCase):

    def run_search(self, name, days, processes):
        config = load_config(os.path.join(ROOT, "configs", name))
        config["days"] = days
        config["run"]["processes"] = processes
        manager = SearchManager(config)
        manager.start()
        manager.wait()
        return config, manager

    def test_same_result_as_one_process(self):
        for processes in (1, 2, 4):
            with self.subTest(processes=processes):
                config, manager = self.run_search("vt2.json", 3, processes)
                solver = Solver(config)
                expected = list(solver.search([], solver.shift_count))
                self.assertEqual(manager.found(), len(expected))

    def test_no_duplicates(self):
        config, manager = self.run_search("vo1.json", 2, 4)
        different = {tuple(schedule) for schedule in manager.schedules}
        self.assertEqual(len(manager.schedules), 4)
        self.assertEqual(len(different), 4)


if __name__ == "__main__":
    unittest.main()