import unittest
from datetime import datetime, timedelta, timezone

from session_lifecycle import end_reason, observed_logout, opening_uid


class SessionLifecycleTests(unittest.TestCase):
    def test_opening(self):
        cases = [
            (True, True, "aa", False, "aa"),
            (True, True, "", True, None),
            (True, False, "aa", True, ""),
            (True, False, "", False, None),
            (False, True, "aa", True, None),
            (None, True, "aa", True, None),
            (True, None, "", True, None),
        ]
        for source, allowed, uid, arc, expected in cases:
            with self.subTest(source=source, allowed=allowed, uid=uid, arc=arc):
                self.assertEqual(opening_uid(source, allowed, uid, arc), expected)

    def test_closing(self):
        cases = [
            ("aa", True, True, "aa", False, None),
            ("aa", True, False, "", True, "logout"),
            ("aa", True, False, "", False, "unknown"),
            ("aa", True, True, "bb", False, "welder_changed"),
            ("aa", True, True, "", False, None),
            ("aa", True, None, "", False, None),
            ("aa", None, False, "", False, None),
            ("aa", False, False, "", True, "source_off"),
            ("", True, False, "", False, None),
            ("", False, False, "", False, "source_off"),
            ("", True, True, "aa", False, "unknown"),
        ]
        for current, source, allowed, uid, logout, expected in cases:
            with self.subTest(current=current, source=source, allowed=allowed, uid=uid):
                self.assertEqual(end_reason(current, source, allowed, uid, logout=logout), expected)

    def test_logout_requires_new_matching_tap(self):
        previous = datetime(2026, 12, 10, tzinfo=timezone.utc)
        at = previous + timedelta(seconds=1)
        tap = {"tap_seq": 6, "tap_uid": "AA", "tap_ok": True, "tap_age": 0.5}
        self.assertTrue(observed_logout(tap, "aa", 5, previous, at))
        for overrides in ({"tap_seq": 5}, {"tap_seq": 1}, {"tap_uid": "BB"},
                          {"tap_ok": False}, {"tap_age": 2}, {"tap_age": -1},
                          {"tap_age": None}, {"tap_age": "nan"}):
            with self.subTest(overrides=overrides):
                self.assertFalse(observed_logout({**tap, **overrides}, "aa", 5, previous, at))
        self.assertFalse(observed_logout(tap, "aa", 5, None, at))
        self.assertFalse(observed_logout(tap, "aa", None, previous, at))


if __name__ == "__main__":
    unittest.main()
