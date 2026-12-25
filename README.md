# Trellisfolio Launch Kit

Run a portfolio release review locally or in CI with Python 3.10+.

    python readiness.py example.json
    python -m unittest

The deliberately incomplete sample exits 1. Copy it to a private file. For each product set paid to true or false and record the last successful verification date (YYYY-MM-DD) for login, support, monitoring, rollback and backup_restore. Paid products also require sandbox_checkout and sandbox_refund.

The report lists missing, invalid, future and expired dates. Checks remain current for 30 days inclusive. Exit 0 means all recorded dates pass. This tool relies on your records and performs no live tests or billing actions.

Contributions welcome. Include a failing test and synthetic data for new rules.
License — Apache-2.0

## Reproduce a release decision

    python readiness.py example.json --product Demo --as-of 2026-01-15 --max-age 14 --json

This checks only Demo against a two-week window ending January 15, 2026.
The sample login passes. The six remaining checks lack evidence.
Omit --product to assess every product. Omit --as-of to use the local date.

## CI integration

    python readiness.py portfolio.json --json > readiness-report.json

Use the command exit code to gate the release. Exit 0 means ready, 1 means
blocked, and 2 means invalid input or usage. Both 0 and 1 produce JSON
with a ready boolean and a blockers array containing product, check and
reason. On exit 2 read stderr instead. Duplicate keys are rejected to
prevent a later entry silently replacing a product or check.

Keep real portfolio files and reports out of public build logs and source
control. Use only synthetic records in issues and pull requests.
