import contextlib
import html
import io
import json
import tempfile
import unittest
from pathlib import Path

from readiness import blockers, CHECKS, PAID_CHECKS, date, main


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
        raw = '{"A":{"paid":true},"B":{"paid":false}}'
        code, report = self.run_cli(raw, '--product', 'A', '--json')
        self.assertEqual(code, 1)
        self.assertEqual(len(json.loads(report)['blockers']), 7)
        self.assertEqual(self.run_cli(raw, '--product', 'C')[0], 2)
        self.assertEqual(self.run_cli(raw, '--max-age', '-1')[0], 2)

    def test_zero_day(self):
        app = dict.fromkeys(CHECKS, '2026-01-01')
        app['paid'] = False
        self.assertEqual(self.run_cli(json.dumps({'A': app}), '--max-age', '0')[0], 0)
        app['login'] = '20260101'
        self.assertEqual(self.run_cli(json.dumps({'A': app}))[0], 1)

    def test_legacy_output(self):
        raw = '{"A":{"paid":false,"login":"2026-01-01"}}'
        self.assertEqual(self.run_cli(raw), (1, (
            'A | support | missing or invalid\n'
            'A | monitoring | missing or invalid\n'
            'A | rollback | missing or invalid\n'
            'A | backup_restore | missing or invalid\n'
            '4 blockers\n')))
        code, out = self.run_cli(raw, '--json')
        self.assertEqual(list(json.loads(out)), ['as_of', 'max_age', 'products', 'ready', 'blockers'])
        self.assertEqual(self.run_cli(raw, '--format', 'json'), (code, out))
        self.assertEqual(self.run_cli(raw, '--json', '--format', 'markdown')[0], 2)


def product(paid=False, **changes):
    checks = CHECKS + (PAID_CHECKS if paid else ())
    return {'paid': paid, **dict.fromkeys(checks, '2026-01-10'), **changes}


class CompareCase(unittest.TestCase):
    def run_cli(self, previous, current, *args):
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / 'previous.json', Path(folder) / 'current.json']
            for path, data in zip(paths, (previous, current)):
                path.write_text(json.dumps(data), encoding='utf8')
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
                try:
                    code = main([str(paths[1]), '--baseline', str(paths[0]), '--as-of', '2026-01-15', *args])
                except SystemExit as exc:
                    code = exc.code
        return code, out.getvalue()


class Comparison(CompareCase):
    def changes(self, previous, current, *args):
        code, out = self.run_cli(previous, current, '--json', *args)
        report = json.loads(out)
        self.assertEqual(code, int(bool(report['blockers'])))
        return report['comparison']

    def assert_only(self, changes, **expected):
        self.assertEqual({k: v for k, v in changes.items() if v}, expected)

    def test_new_resolved_and_still_blocked(self):
        self.assert_only(
            self.changes({'A': product(login=None, support=None)},
                         {'A': product(support='2025-01-01', rollback='2026-02-01')}),
            newly_blocked=[{'product': 'A', 'check': 'rollback', 'reason': 'future date'}],
            resolved=[{'product': 'A', 'check': 'login', 'previous_reason': 'missing or invalid'}],
            still_blocked=[{'product': 'A', 'check': 'support', 'reason': 'expired'}])

    def test_removed_product_is_not_a_fix(self):
        self.assert_only(
            self.changes({'A': product(), 'B': product(login=None)}, {'A': product()}),
            removed_products=[{'product': 'B', 'blockers': [
                {'check': 'login', 'reason': 'missing or invalid'}]}])

    def test_added_product_is_not_newly_blocked(self):
        self.assert_only(
            self.changes({'A': product()}, {'A': product(), 'B': product(login=None), 'C': product()}),
            added_products=[
                {'product': 'B', 'blockers': [{'check': 'login', 'reason': 'missing or invalid'}]},
                {'product': 'C', 'blockers': []}])

    def test_paid_flag_change(self):
        paid, free = product(True, sandbox_refund=None), product()
        self.assert_only(self.changes({'A': paid}, {'A': free}), no_longer_required=[
            {'product': 'A', 'check': 'sandbox_refund', 'previous_reason': 'missing or invalid'}])
        self.assert_only(self.changes({'A': free}, {'A': paid}), newly_blocked=[
            {'product': 'A', 'check': 'sandbox_refund', 'reason': 'missing or invalid'}])

    def test_same_date_and_policy(self):
        old = {'A': product(login='2026-01-01')}
        self.assertEqual([k for k, v in self.changes(old, old, '--max-age', '7').items() if v], ['still_blocked'])
        self.assert_only(self.changes(old, old, '--max-age', '14'))

    def test_input_order_does_not_change_output(self):
        old = {'A': product(login=None), 'B': product(), 'C': product(login=None), 'D': product()}
        new = {'B': product(login=None), 'A': product(), 'F': product(login=None), 'E': product()}
        flip = lambda data: {k: dict(reversed(v.items())) for k, v in reversed(data.items())}
        for style in ('text', 'json', 'markdown'):
            self.assertEqual(self.run_cli(old, new, '--format', style),
                             self.run_cli(flip(old), flip(new), '--format', style))

    def test_product_filter(self):
        old = {'A': product(login=None), 'B': product(login=None)}
        new = {'A': product(), 'C': product()}
        self.assertEqual(list(filter(None, self.changes(old, new, '--product', 'A').values())),
                         [[{'product': 'A', 'check': 'login', 'previous_reason': 'missing or invalid'}]])
        self.assert_only(self.changes(old, new, '--product', 'C'),
                         added_products=[{'product': 'C', 'blockers': []}])
        # A removed product must never pass the gate as if it were ready.
        self.assertEqual(self.run_cli(old, new, '--product', 'B'), (2, ''))

    def test_invalid_baseline(self):
        for old in ({}, [], {'A': None}):
            self.assertEqual(self.run_cli(old, {'A': product()}), (2, ''))
        self.assertEqual(self.run_cli({}, {'A': product()}, '--product', 'A'), (2, ''))

    def test_text_names_stay_on_one_line(self):
        code, out = self.run_cli({'A': product()}, {'A\nResolved: 9\u202e\ud800': product(login=None)})
        self.assertEqual(code, 1)
        self.assertIn(r'  A\nResolved: 9\u202e\ud800 | login | missing or invalid', out.splitlines())

    def test_documented_example(self):
        folder = Path(__file__).parent / 'examples'
        old, new = (json.loads((folder / f'{n}.json').read_text()) for n in ('previous', 'current'))
        code, out = self.run_cli(old, new)
        self.assertEqual(code, 1)
        readme = (folder.parent / 'README.md').read_text(encoding='utf8')
        self.assertIn(''.join(f'    {line}\n' for line in out.splitlines()), readme)


class Markdown(CompareCase):
    def test_untrusted_names(self):
        name = 'x|y\n# <img src=x> [a](http://e.test) `@me` &amp; \\ *b* é \u202e\ud800'
        code, out = self.run_cli({name: product(login=None)}, {'B': product()}, '--format', 'markdown')
        self.assertEqual(code, 0)
        self.assertTrue(out.isascii())
        row, = [line for line in out.splitlines() if 'missing or invalid' in line]
        self.assertEqual(row.count('|'), 4)
        cell = row.split('|')[1].strip()
        body = cell.removeprefix('<code>').removesuffix('</code>')
        self.assertRegex(body, r'\A(?:[A-Za-z0-9 ]|&#[0-9]+;)+\Z')
        self.assertEqual(html.unescape(body), name.replace('\n', r'\n').replace(
            '\u202e', r'\u202e').replace('\ud800', r'\ud800'))

    def test_single_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'data.json'
            path.write_text(json.dumps({'A': product(login=None)}), encoding='utf8')
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = main([str(path), '--as-of', '2026-01-15', '--format', 'markdown'])
        self.assertEqual(code, 1)
        self.assertIn('- Status: **blocked**', out.getvalue())
        self.assertIn('| <code>A</code> | login | missing or invalid |', out.getvalue())
        self.assertNotIn('baseline', out.getvalue())


if __name__ == '__main__':
    unittest.main()
