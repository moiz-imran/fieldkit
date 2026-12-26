# Riley: H2 2026 review notes

Evidence: [evidence.md](out/evidence.md), July 1 to December 31, 2026. Scale: 1 to 5, where 3 meets the level.

## Delivery

- Shipped multi-currency balances, the payments split and monthly PDF statements, each in under two weeks from first PR to merge (E-008, E-011, E-019).
- Fixed month-end statement totals for UTC+ customers, and the customer ticket closed the next day (E-023, E-024).
- Shipped the audit log, then closed its bulk-edit gap two weeks later (E-027, E-030).
- Partial refunds has been open as a draft since September 15 with no merge (E-013). Worth asking what's blocking it.

Score: 4/5

## Code review

- Reviewed 12 PRs from 4 teammates, spread evenly across the half, two a month (E-002, E-012, E-018, E-029).
- Reviewed all three of the new hire's first PRs, from local setup to their first endpoint (E-020, E-022, E-025).

Score: 3/5

## Ownership and collaboration

- Wrote the failed-payouts runbook in September, two weeks before the bank outage (E-014).
- Took the on-call incident when payouts stuck after that outage, and shipped the retry fix the next day (E-016, E-017).
- Followed the incident with an alert for payouts stuck over 24 hours (E-032).
- Owned onboarding the new hire to the ledger codebase (E-026).

Score: 4/5
