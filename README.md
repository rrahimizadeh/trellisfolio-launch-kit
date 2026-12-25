# Trellisfolio Launch Kit

Run a portfolio release review locally or in CI with Python 3.10+.

    python readiness.py example.json
    python -m unittest

Or install the `trellisfolio-readiness` command, which takes the same
arguments and has no runtime dependencies:

    python -m venv .venv
    .venv/bin/python -m pip install .
    .venv/bin/trellisfolio-readiness examples/ready.json --as-of 2026-01-15

That example prints `0 blockers` and exits 0. On Windows use `.venv\Scripts`.

The deliberately incomplete sample exits 1. Copy it to a private file. For each product set paid to true or false and record the last successful verification date (YYYY-MM-DD) for login, support, monitoring, rollback and backup_restore. Paid products also require sandbox_checkout and sandbox_refund.

The report lists missing, invalid, future and expired dates. Checks remain current for 30 days inclusive. Exit 0 means all recorded dates pass. This tool relies on your records and performs no live tests or billing actions.

Contributions welcome. Include a failing test and synthetic data for new rules.
License — Apache-2.0

## Reproduce a release decision

    python readiness.py example.json --product Demo --as-of 2026-01-15 --max-age 14 --json

This checks only Demo against a two-week window ending January 15, 2026.
The sample login passes. The six remaining checks lack evidence.
Omit --product to assess every product. Omit --as-of to use the local date.

## Compare two snapshots

    python readiness.py examples/current.json --baseline examples/previous.json --as-of 2026-01-15

Both snapshots are judged with the same date and --max-age. Output:

    Newly blocked: 1
      Beacon | sandbox_refund | expired
    Resolved: 1
      Atlas | support | was missing or invalid
    Still blocked: 1
      Atlas | rollback | expired
    No longer required: 0
    Added products: 1
      Dune | monitoring | missing or invalid
    Removed products: 1
      Cedar | login | missing or invalid
    3 current blockers

- Resolved means the check is still required and now passes.
- No longer required covers blocked sandbox checks dropped by setting paid to
  false. They are not fixes.
- Removed products list the blockers they left with. They are not fixes. A
  renamed product appears as one removed and one added.
- The exit code reflects the current snapshot only, so review removals before
  relying on exit 0. With --product, a product missing from the current
  snapshot exits 2.

Add --json for the usual report plus a comparison object. Products are sorted
by name, so input order never changes the result.

## Markdown report

    python readiness.py examples/current.json --baseline examples/previous.json --as-of 2026-01-15 --format markdown > report.md

Works with or without --baseline, offline. Product names are escaped so they
cannot add markup, links, mentions or table cells. They remain readable, so
treat reports on real portfolios as private.

## CI integration

    python readiness.py portfolio.json --json > readiness-report.json

Use the command exit code to gate the release. Exit 0 means ready, 1 means
blocked, and 2 means invalid input or usage. Both 0 and 1 produce JSON
with a ready boolean and a blockers array containing product, check and
reason. On exit 2 read stderr instead. Duplicate keys are rejected to
prevent a later entry silently replacing a product or check.

Keep real portfolio files and reports out of public build logs and source
control. Use only synthetic records in issues and pull requests.
