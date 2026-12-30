import os
import sys
import unittest
import time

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

    # VT2 na cely tyden, trva nekolik sekund, takze jde behem hledani ovladat
    def start_long_search(self, mode="all", limit=10, timeout=60):
        config = load_config(os.path.join(ROOT, "configs", "vt2.json"))
        config["run"] = {"processes": 2, "mode": mode, "limit": limit, "timeout": timeout}
        manager = SearchManager(config)
        manager.start()
        self.addCleanup(manager.stop)
        return manager

    def wait_for_first(self, manager):
        end = time.monotonic() + 10
        while manager.found() == 0 and time.monotonic() < end:
            time.sleep(0.05)
        self.assertGreater(manager.found(), 0)

    def test_limit(self):
        manager = self.start_long_search("limit", limit=1500)
        manager.wait()
        different = {tuple(schedule) for schedule in manager.schedules}
        self.assertEqual(manager.state, "limit")
        self.assertEqual(len(manager.schedules), 1500)
        self.assertEqual(len(different), 1500)

    def test_timeout(self):
        manager = self.start_long_search("timeout", timeout=1)
        manager.wait()
        self.assertEqual(manager.state, "timeout")
        self.assertLess(manager.elapsed(), 2)

    def test_pause_and_resume(self):
        manager = self.start_long_search()
        self.wait_for_first(manager)
        manager.pause()
        time.sleep(0.5)   # procesy dojdou k nejblizsi kontrole
        found = manager.found()
        elapsed = manager.elapsed()
        time.sleep(0.5)
        self.assertEqual(manager.found(), found)
        self.assertEqual(manager.elapsed(), elapsed)
        manager.resume()
        time.sleep(0.5)
        self.assertGreater(manager.found(), found)

    def test_stop_when_paused(self):
        manager = self.start_long_search()
        manager.pause()
        manager.stop()
        self.assertEqual(manager.state, "stopped")
        self.assertFalse(any(worker.is_alive() for worker in manager.workers))

    def test_restart_with_new_config(self):
        manager = self.start_long_search()
        self.wait_for_first(manager)
        manager.restart(load_config(os.path.join(ROOT, "configs", "vo1.json")))
        manager.wait()
        self.assertEqual(manager.state, "finished")
        self.assertEqual(len(manager.schedules), 4)

    def test_crashed_worker(self):
        for paused in (False, True):
            with self.subTest(paused=paused):
                manager = self.start_long_search()
                self.wait_for_first(manager)
                if paused:
                    manager.pause()
                manager.workers[0].kill()
                manager.wait()
                self.assertEqual(manager.state, "error")

if __name__ == "__main__":
    unittest.main()