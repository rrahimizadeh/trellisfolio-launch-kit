"""Check release evidence across products. No network access."""
import argparse
import json
import sys
from datetime import date

CHECKS = ('login', 'support', 'monitoring', 'rollback', 'backup_restore')


def blockers(products, today, max_age=30):
    if not isinstance(products, dict) or not products:
        raise ValueError("Expected a nonempty product map")
    for name, product in products.items():
        if not isinstance(product, dict) or not name.strip() or type(product.get('paid')) is not bool:
            raise ValueError("Each named product needs a boolean paid flag")
        checks = CHECKS + (('sandbox_checkout', 'sandbox_refund') if product['paid'] else ())
        for check in checks:
            value = product.get(check)
            try:
                if not isinstance(value, str) or len(value) != 10:
                    raise ValueError
                age = (today - date.fromisoformat(value)).days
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('portfolio')
    parser.add_argument('--json', action='store_true', help='emit a JSON report')
    parser.add_argument('--as-of', type=date.fromisoformat, default=date.today())
    parser.add_argument('--max-age', type=int, default=30, help='days, inclusive')
    parser.add_argument('--product', help='check one named product')
    args = parser.parse_args(argv)
    if args.max_age < 0:
        parser.error('max-age must be nonnegative')
    try:
        with open(args.portfolio, encoding='utf-8-sig') as source:
            data = json.load(source, object_pairs_hook=unique_keys)
        if args.product is not None:
            if not isinstance(data, dict) or args.product not in data:
                raise ValueError('Unknown product')
            data = {args.product: data[args.product]}
        issues = list(blockers(data, args.as_of, args.max_age))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps({
            'as_of': args.as_of.isoformat(), 'max_age': args.max_age,
            'products': len(data), 'ready': not issues,
            'blockers': [dict(product=p, check=c, reason=r) for p, c, r in issues]
        }))
    else:
        for issue in issues:
            print(*issue, sep=' | ')
        print(len(issues), 'blockers')
    return int(bool(issues))


if __name__ == '__main__':
    sys.exit(main())
