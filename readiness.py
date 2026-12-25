"""Check release evidence across products. No network access."""
import json
import sys
from datetime import date

CHECKS = ('login', 'support', 'monitoring', 'rollback', 'backup_restore')


def blockers(products, today, max_age=30):
    if not isinstance(products, dict) or not products:
        raise ValueError("Expected a nonempty product map")
    for name, product in products.items():
        if not name.strip() or type(product.get('paid')) is not bool:
            raise ValueError("Each named product needs a boolean paid flag")
        checks = CHECKS + (('sandbox_checkout', 'sandbox_refund') if product['paid'] else ())
        for check in checks:
            value = product.get(check)
            try:
                age = (today - date.fromisoformat(value)).days
            except (TypeError, ValueError):
                yield name, check, 'missing or invalid'
                continue
            if age < 0 or age > max_age:
                yield name, check, 'future date' if age < 0 else 'expired'


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf8') as source:
        issues = list(blockers(json.load(source), date.today()))
    for issue in issues:
        print(*issue, sep=' | ')
    print(len(issues), 'blockers')
    sys.exit(int(bool(issues)))
