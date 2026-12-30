# Accounting assumptions
- INR only, integer paise. Times without a zone are IST; timestamps are stored as UTC.
- Expected batch net = signed gross - fee - tax over lines, each event counted once.
- Fee rates are checked only against a supplied schedule (1 paisa rounding allowance).
- "Reversal" returns money for an earlier chargeback. Chargebacks come only from the settlement report.
- Delay is in calendar days (default 3); weekends and holidays are not modelled.
- A refund not yet deducted may fall in a later settlement.
- "Unexplained bank difference" sums shortfalls, excesses, missing and unexpected deposits as absolute values.
- Exception amounts overlap between categories and must not be added into one exposure figure.
- "Approve" accepts the proposed match or signs off the exception; "reject" declines it. Neither changes
  source records or results.
- This is not a general ledger: no journal entries, tax filing or period close.
