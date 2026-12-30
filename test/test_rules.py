import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "src"))   # kvuli importu ze src slozky

from config import ConfigError
from rules import create_rules

# cisla smen:
# 0 = pondeli den, 1 = pondeli noc
# 2 = utery den, 3 = utery noc...


def make_rule(data, days=7):
    config = {
        "days": days,
        "doctors": [
            {"name": "Adam", "qualifications": ["surgery"]},
            {"name": "Barbora", "qualifications": []},
            {"name": "Cyril", "qualifications": []},
        ],
        "rules": [data],
    }
    return create_rules(config)[0]


class TestRules(unittest.TestCase):

    def test_unavailable(self):
        rule = make_rule({"type": "unavailable", "doctor": "Adam", "weekdays": ["Mon"]})
        self.assertFalse(rule.allows([], 0, ("Adam",)))
        self.assertTrue(rule.allows([], 0, ("Barbora",)))
        self.assertTrue(rule.allows([], 2, ("Adam",)))    # utery

    def test_unavailable_week(self):
        rule = make_rule({"type": "unavailable", "doctor": "Adam", "weeks": [2]}, days=14)
        self.assertTrue(rule.allows([], 13, ("Adam",)))   # nedele noc, 1. tyden
        self.assertFalse(rule.allows([], 14, ("Adam",)))  # pondeli den, 2. tyden

    def test_qualification(self):
        rule = make_rule({"type": "qualification", "qualification": "surgery", "count": 1})
        self.assertTrue(rule.allows([], 0, ("Adam", "Barbora")))
        self.assertFalse(rule.allows([], 0, ("Barbora", "Cyril")))

    def test_not_together(self):
        rule = make_rule({"type": "not_together", "group": ["Adam", "Barbora"]})
        self.assertFalse(rule.allows([], 0, ("Adam", "Barbora")))
        self.assertTrue(rule.allows([], 0, ("Adam", "Cyril")))

    def test_only_with(self):
        rule = make_rule({"type": "only_with", "doctor": "Cyril", "group": ["Adam"]})
        self.assertTrue(rule.allows([], 0, ("Adam", "Cyril")))
        self.assertFalse(rule.allows([], 0, ("Barbora", "Cyril")))

    def test_no_day_after_night(self):
        rule = make_rule({"type": "no_day_after_night"})
        schedule = [("Adam",), ("Barbora",)]
        self.assertFalse(rule.allows(schedule, 2, ("Barbora",)))
        self.assertTrue(rule.allows(schedule, 2, ("Adam",)))

    def test_max_in_row(self):
        rule = make_rule({"type": "max_in_row", "doctor": "Adam", "count": 2})
        two_days = [("Adam",), ("Cyril",), ("Adam",), ("Cyril",)]
        with_break = [("Adam",), ("Cyril",), ("Barbora",), ("Cyril",)]
        self.assertTrue(rule.allows(two_days[:2], 2, ("Adam",)))   # druhy den jeste smi
        self.assertFalse(rule.allows(two_days, 4, ("Adam",)))      # treti uz ne
        self.assertTrue(rule.allows(with_break, 4, ("Adam",)))

    def test_max_shifts_per_day(self):
        rule = make_rule({"type": "max_shifts", "count": 1, "per": "day"})
        self.assertFalse(rule.allows([("Adam",)], 1, ("Adam",)))
        self.assertTrue(rule.allows([("Adam",), ("Cyril",)], 2, ("Adam",)))

    def test_min_shifts(self):
        # jeden den = dve smeny, Adam musi mit aspon jednu
        rule = make_rule({"type": "min_shifts", "doctor": "Adam", "count": 1}, days=1)
        self.assertTrue(rule.allows([], 0, ("Cyril",)))              # jeste to muze stihnout
        self.assertFalse(rule.allows([("Cyril",)], 1, ("Barbora",)))  # uz nestihne

    def test_invalid_rules(self):
        invalid = (
            {"type": "neexistuje"},
            {"type": "max_shifts"},
            {"type": "unavailable", "weekdays": ["Pondeli"]},
            {"type": "unavailable", "shift": ["day"]},
            {"type": "not_together", "group": ["Adam", "Zdenek"]},
        )
        for data in invalid:
            with self.subTest(data=data):
                with self.assertRaises(ConfigError):
                    make_rule(data)


if __name__ == "__main__":
    unittest.main()