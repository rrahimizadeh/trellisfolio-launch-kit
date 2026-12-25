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


class Command(unittest.TestCase):
    def run_cli(self, raw, *args):
        import contextlib
        import io
        import tempfile
        from pathlib import Path
        from readiness import main

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'data.json'
            path.write_text(raw, encoding='utf8')
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
                try:
                    code = main([str(path), '--as-of', '2026-01-01', *args])
                except SystemExit as exc:
                    code = exc.code
                return code, out.getvalue()

    def test_input_errors(self):
        for raw in ['{', '{}', '{"A":null}', '{"A":{"paid":false,"paid":true}}']:
            self.assertEqual(self.run_cli(raw), (2, ''))

    def test_selection(self):
        import json
        raw = '{"A":{"paid":true},"B":{"paid":false}}'
        code, report = self.run_cli(raw, '--product', 'A', '--json')
        self.assertEqual(code, 1)
        self.assertEqual(len(json.loads(report)['blockers']), 7)
        self.assertEqual(self.run_cli(raw, '--product', 'C')[0], 2)
        self.assertEqual(self.run_cli(raw, '--max-age', '-1')[0], 2)

    def test_zero_day(self):
        import json
        app = dict.fromkeys(CHECKS, '2026-01-01')
        app['paid'] = False
        self.assertEqual(self.run_cli(json.dumps({'A': app}), '--max-age', '0')[0], 0)
        app['login'] = '20260101'
        self.assertEqual(self.run_cli(json.dumps({'A': app}))[0], 1)
