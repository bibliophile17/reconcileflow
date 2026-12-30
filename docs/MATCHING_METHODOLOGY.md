# Matching methodology
No model or LLM decides a match.

**Orders to payments:** isolate duplicates; conflicting IDs go to review; match by order ID and total
(split payments summed); a different total is a mismatch; several full-value payments are a possible double
charge. Without an order ID, same amount and a date window only proposes candidates. Scores rank them.

**Payments to settlement lines:** transaction ID and amount confirm. Without an ID, order ID and amount are
only a suggestion. Competing records go to review.

**Settlement to bank:** confirmed only by bank reference (UTR) and amount.

**Refunds and chargebacks:** linked by transaction ID; settlement deductions by refund or dispute reference.
Each event counts once. Returns above the captured amount are flagged.
