"""Charging window and boundary behavior."""
from datetime import datetime
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "beny_modbus"))
from schedule import parse_windows, window_state


class ScheduleTests(unittest.TestCase):
    def test_daily_boundaries_and_midnight(self):
        windows = parse_windows("22:00-10:00\n12:00-13:00")
        def at(day, hour, minute=0):
            return window_state(windows, datetime(2026, 12, day, hour, minute))
        self.assertFalse(at(6, 10)[0])
        self.assertTrue(at(6, 22)[0])
        self.assertTrue(at(7, 0)[0])
        self.assertFalse(at(7, 10)[0])
        self.assertTrue(at(7, 12)[0])
        self.assertNotEqual(at(7, 11)[1], at(7, 12)[1])
        self.assertEqual(at(7, 12)[1], at(7, 12, 59)[1])

    def test_comma_separated_entity_input(self):
        self.assertEqual(parse_windows("22:00-06:00,10:00-11:00"),
                         parse_windows("22:00-06:00\n10:00-11:00"))

    def test_reject_ambiguous_intervals(self):
        for raw in ("10:00-10:00", "24:00-10:00", "10:00-11:00\n10:30-12:00",
                    "22:00-03:00\n02:00-04:00", "10:00", "9:00-10:00"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_windows(raw)
