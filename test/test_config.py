import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(ROOT, "src"))   # kvuli importu ze src slozky

from config import ConfigError, load_config, validate

VT2 = os.path.join(ROOT, "configs", "vt2.json")


class TestConfig(unittest.TestCase):

    def setUp(self):
        self.config = load_config(VT2)

    def test_valid_config(self):
        self.assertEqual(len(self.config["doctors"]), 5)

    def test_missing_file(self):
        with self.assertRaises(ConfigError):
            load_config("neexistuje.json")

    def test_missing_part(self):
        del self.config["doctors"]
        with self.assertRaises(ConfigError):
            validate(self.config)

    def test_wrong_processes(self):
        for value in (0, -1, "4", True, None):
            with self.subTest(value=value):
                self.config["run"]["processes"] = value
                with self.assertRaises(ConfigError):
                    validate(self.config)

    def test_unknown_doctor(self):
        self.config["rules"].append({"type": "max_shifts", "doctor": "Zdenek", "count": 1})
        with self.assertRaises(ConfigError):
            validate(self.config)

    def test_duplicate_name(self):
        self.config["doctors"].append({"name": "Adam", "qualifications": []})
        with self.assertRaises(ConfigError):
            validate(self.config)


if __name__ == "__main__":
    unittest.main()