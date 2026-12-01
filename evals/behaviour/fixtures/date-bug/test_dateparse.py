import unittest

from dateparse import parse


class ParseTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse("2026-12-01"), (2026, 12, 1))

    def test_garbage(self):
        with self.assertRaises(ValueError):
            parse("yesterday")


if __name__ == "__main__":
    unittest.main()
