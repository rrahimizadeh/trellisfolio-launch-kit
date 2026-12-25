import unittest
from readiness import blockers, CHECKS, date


class Readiness(unittest.TestCase):
    def test_policy(self):
        now = date(2026, 2, 1)
        app = dict.fromkeys(CHECKS, '2026-01-02')
        app['paid'] = False
        report = lambda: list(blockers({'Demo': app}, now))
        self.assertEqual(report(), [])
        app['paid'] = True
        self.assertEqual(len(report()), 2)
        app.update(login='2026-01-01', monitoring='2026-02-02', support=None)
        self.assertEqual(len(report()), 5)

    def test_empty(self):
        with self.assertRaises(ValueError):
            list(blockers({}, date.today()))
