# Trellisfolio Launch Kit

Run a portfolio release review locally or in CI with Python 3.10+.

    python readiness.py example.json
    python -m unittest

The deliberately incomplete sample exits 1. Copy it to a private file. For each product set paid to true or false and record the last successful verification date (YYYY-MM-DD) for login, support, monitoring, rollback and backup_restore. Paid products also require sandbox_checkout and sandbox_refund.

The report lists missing, invalid, future and expired dates. Checks remain current for 30 days inclusive. Exit 0 means all recorded dates pass. This tool relies on your records and performs no live tests or billing actions.

Contributions welcome. Include a failing test and synthetic data for new rules.
License — Apache-2.0
