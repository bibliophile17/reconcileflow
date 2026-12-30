# Evaluation report (synthetic data, seed 42)

Regenerate with `python -m scripts.evaluate`. These figures are NOT real-world accuracy: the same author
wrote the generator and the matcher.

## Order-payment matching approaches
| dataset | approach | confirmed | false_matches | precision | recall | false_match_rate | abstention_rate |
|---|---|---|---|---|---|---|---|
| as generated | order ID only | 2020 | 20 | 0.9901 | 0.995 | 0.0099 | 0.0 |
| as generated | amount and date only | 1941 | 46 | 0.9763 | 0.9428 | 0.0237 | 0.0 |
| as generated | ordered rules with abstention | 1980 | 0 | 1.0 | 0.9851 | 0.0 | 0.0049 |
| as generated | rules + auto-accept candidates | 1980 | 0 | 1.0 | 0.9851 | 0.0 | 0.0049 |
| 20% of order IDs removed | order ID only | 1614 | 17 | 0.9895 | 0.7945 | 0.0105 | 0.0 |
| 20% of order IDs removed | amount and date only | 1941 | 46 | 0.9763 | 0.9428 | 0.0237 | 0.0 |
| 20% of order IDs removed | ordered rules with abstention | 1565 | 0 | 1.0 | 0.7786 | 0.0 | 0.202 |
| 20% of order IDs removed | rules + auto-accept candidates | 1953 | 2 | 0.999 | 0.9706 | 0.001 | 0.202 |

A link means the payment belongs to the order, even if the amount is wrong, so recall below 1.0 includes
links deliberately held back. Abstention rate is the share of payment rows sent to review or only suggested.
Order ID only confirms more links but accepts wrong amounts and duplicate copies. Amount and date needs no IDs
but can link unrelated records. The ordered rules hold uncertain items back. Auto-accepting candidates raises
recall at the risk of false matches.

## Exception detection
| scenario | planted | detected | false_alarms | precision | recall |
|---|---|---|---|---|---|
| bank_shortfall | 3 | 3 | 0 | 1.0 | 1.0 |
| missing_bank_deposit | 3 | 3 | 0 | 1.0 | 1.0 |
| delayed_settlement | 5 | 5 | 0 | 1.0 | 1.0 |
| unexpected_deposit | 3 | 3 | 0 | 1.0 | 1.0 |
| fee_overcharge | 10 | 10 | 0 | 1.0 | 1.0 |
| fee_arithmetic | 5 | 5 | 0 | 1.0 | 1.0 |
| duplicate_refund | 10 | 10 | 0 | 1.0 | 1.0 |
| chargeback | 15 | 15 | 0 | 1.0 | 1.0 |
| missing_payment | 20 | 20 | 0 | 1.0 | 1.0 |
| wrong_amount | 20 | 20 | 0 | 1.0 | 1.0 |
| duplicate_payment | 20 | 20 | 0 | 1.0 | 1.0 |
