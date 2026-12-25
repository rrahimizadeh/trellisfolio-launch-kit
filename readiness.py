"""Check release evidence across products. No network access."""
import argparse
import json
import re
import sys
from datetime import date

CHECKS = ('login', 'support', 'monitoring', 'rollback', 'backup_restore')
PAID_CHECKS = ('sandbox_checkout', 'sandbox_refund')


def required_checks(product):
    return CHECKS + (PAID_CHECKS if product['paid'] else ())


def calendar_date(value):
    """Parse YYYY-MM-DD only. Python 3.11+ also accepts week dates and 20260115."""
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        raise ValueError('Expected YYYY-MM-DD')
    return date.fromisoformat(value)


def blockers(products, today, max_age=30):
    if not isinstance(products, dict) or not products:
        raise ValueError("Expected a nonempty product map")
    for name, product in products.items():
        if not isinstance(product, dict) or not name.strip() or type(product.get('paid')) is not bool:
            raise ValueError("Each named product needs a boolean paid flag")
        for check in required_checks(product):
            value = product.get(check)
            try:
                age = (today - calendar_date(value)).days
            except (TypeError, ValueError):
                yield name, check, 'missing or invalid'
                continue
            if age < 0 or age > max_age:
                yield name, check, 'future date' if age < 0 else 'expired'


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def load(path):
    with open(path, encoding='utf-8-sig') as source:
        data = json.load(source, object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or not data:
        raise ValueError('Expected a nonempty product map')
    return data


def compare(previous, current, today, max_age=30):
    """Classify every blocker in two snapshots under one date and policy.

    Only a check that is still required and now passes counts as resolved.
    An empty previous snapshot means every current product is added.
    """
    before = {(p, c): r for p, c, r in blockers(previous, today, max_age)} if previous else {}
    after = {(p, c): r for p, c, r in blockers(current, today, max_age)}
    result = {key: [] for key in (
        'newly_blocked', 'resolved', 'still_blocked', 'no_longer_required',
        'added_products', 'removed_products')}

    def snapshot_only(name, issues):
        return {'product': name, 'blockers': [
            {'check': c, 'reason': r} for (p, c), r in issues.items() if p == name]}

    for name in sorted(previous.keys() | current.keys()):
        if name not in previous:
            result['added_products'].append(snapshot_only(name, after))
            continue
        if name not in current:
            result['removed_products'].append(snapshot_only(name, before))
            continue
        required = required_checks(current[name])
        for check in CHECKS + PAID_CHECKS:
            old, new = before.get((name, check)), after.get((name, check))
            row = {'product': name, 'check': check}
            if new:
                key = 'still_blocked' if old else 'newly_blocked'
                result[key].append({**row, 'reason': new})
            elif old:
                key = 'resolved' if check in required else 'no_longer_required'
                result[key].append({**row, 'previous_reason': old})
    return result


def visible(value):
    """Show control, bidi and surrogate characters as escapes, on one line."""
    return ''.join(c if c.isprintable() else json.dumps(c)[1:-1] for c in value)


def markdown_code(value):
    """Render untrusted text inertly: no markup, links, mentions or table breaks."""
    return '<code>' + ''.join(
        c if c.isascii() and (c.isalnum() or c == ' ') else f'&#{ord(c)};'
        for c in visible(value)) + '</code>'


def comparison_sections(comparison):
    """Yield (title, item count, rows) for the text and Markdown reports."""
    for key, items in comparison.items():
        rows = []
        for item in items:
            if 'blockers' not in item:
                rows.append((item['product'], item['check'],
                             item.get('reason') or 'was ' + item['previous_reason']))
            elif item['blockers']:
                rows += [(item['product'], b['check'], b['reason']) for b in item['blockers']]
            else:
                rows.append((item['product'], '-', 'no blockers'))
        yield key.replace('_', ' ').capitalize(), len(items), rows


def text_comparison(comparison):
    for title, count, rows in comparison_sections(comparison):
        yield f'{title}: {count}'
        for name, check, reason in rows:
            yield f'  {visible(name)} | {check} | {reason}'


def markdown_report(report):
    def table(rows):
        if not rows:
            return ['None.']
        return ['| Product | Check | Status |', '| --- | --- | --- |'] + [
            f'| {markdown_code(name)} | {check} | {reason} |' for name, check, reason in rows]

    issues = report['blockers']
    lines = [
        '# Release readiness', '',
        f"- Status: **{'ready' if report['ready'] else 'blocked'}**",
        f"- As of: {report['as_of']}",
        f"- Maximum evidence age: {report['max_age']} days",
        f"- Products: {report['products']}", '',
        f'## Blockers ({len(issues)})', '',
        *table([(i['product'], i['check'], i['reason']) for i in issues])]
    if 'comparison' in report:
        lines += ['', '# Changes since baseline', '',
                  'Both snapshots use the date and maximum age above. '
                  'Removed products are not fixes.']
        for title, count, rows in comparison_sections(report['comparison']):
            lines += ['', f'## {title} ({count})', '', *table(rows)]
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('portfolio')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('--format', choices=('text', 'json', 'markdown'), default='text')
    output.add_argument('--json', action='store_const', const='json', dest='format',
                        help='emit a JSON report (same as --format json)')
    parser.add_argument('--as-of', type=calendar_date, default=date.today())
    parser.add_argument('--max-age', type=int, default=30, help='days, inclusive')
    parser.add_argument('--product', help='check one named product')
    parser.add_argument('--baseline', metavar='PORTFOLIO',
                        help='earlier snapshot to compare, using the same date and max-age')
    args = parser.parse_args(argv)
    if args.max_age < 0:
        parser.error('max-age must be nonnegative')
    try:
        data = load(args.portfolio)
        previous = None if args.baseline is None else load(args.baseline)
        if args.product is not None:
            if args.product not in data:
                raise ValueError('Unknown product')
            data = {args.product: data[args.product]}
            if previous is not None:
                previous = {k: v for k, v in previous.items() if k == args.product}
        if previous is not None:
            data = dict(sorted(data.items()))
        issues = list(blockers(data, args.as_of, args.max_age))
        comparison = None if previous is None else compare(
            previous, data, args.as_of, args.max_age)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    report = {
        'as_of': args.as_of.isoformat(), 'max_age': args.max_age,
        'products': len(data), 'ready': not issues,
        'blockers': [dict(product=p, check=c, reason=r) for p, c, r in issues]
    }
    if comparison is not None:
        report['comparison'] = comparison
    if args.format == 'json':
        print(json.dumps(report))
    elif args.format == 'markdown':
        print(markdown_report(report))
    elif comparison is not None:
        print(*text_comparison(comparison), sep='\n')
        print(len(issues), 'current blockers')
    else:
        for issue in issues:
            print(*issue, sep=' | ')
        print(len(issues), 'blockers')
    return int(bool(issues))


if __name__ == '__main__':
    sys.exit(main())
