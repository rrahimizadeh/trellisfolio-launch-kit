import unittest
from contextlib import redirect_stderr
from datetime import date
from io import StringIO

from readiness import blockers, calendar_date, main


class CalendarDates(unittest.TestCase):
    """Python 3.10 and 3.11+ must reach the same release decision."""

    def test_calendar_date(self):
        self.assertEqual(calendar_date('2026-01-15'), date(2026, 1, 15))
        for value in ('2026-W03-4', '20260115', '2026-02-30', ' 2026-01-15', '2026-01-15\n', None, 20260115):
            with self.subTest(value=value), self.assertRaises(ValueError):
                calendar_date(value)

    def test_week_date_is_not_evidence(self):
        product = dict.fromkeys(('support', 'monitoring', 'rollback', 'backup_restore'), '2026-01-15')
        product.update(paid=False, login='2026-W03-4')
        self.assertEqual(list(blockers({'Demo': product}, date(2026, 1, 15))),
                         [('Demo', 'login', 'missing or invalid')])

    def test_as_of_is_strict(self):
        for value in ('20260115', '2026-W03-4'):
            with self.subTest(value=value), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    main(['example.json', '--as-of', value])
                self.assertEqual(caught.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
