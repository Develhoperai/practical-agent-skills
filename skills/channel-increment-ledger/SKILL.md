---
name: channel-increment-ledger
description: Reconcile mature order and campaign ledgers for a treatment/control comparison. Use when the task needs duplicate checks, matched exposure and exact net contribution before a budget decision. Do not use for causal inference or campaign execution.
---

# Channel increment ledger

Use the local Python calculator rather than totaling free-form sales figures. It compares two groups using confirmed exposure denominators. A positive difference is an observation, not evidence that advertising caused it.

1. Confirm the owner has authorized these local inputs. Map the currency, settlement window, refund horizon, complete variable costs and spend to [CONTRACT.md](CONTRACT.md). Do not mix units, substitute zero for missing data, or silently aggregate multi-line orders.
2. From this skill directory, try the fictional example: `python3 -B ledger.py --json examples/input.json`. For an actual export, run `python3 -B ledger.py --config config.json --orders orders.csv --spend spend.csv` on trusted files only. Do not upload the ledgers. No external package or network access is required by the calculator.
3. If it returns `RECONCILE`, explain the reason and request the smallest correction; do not override the error. Otherwise report per-arm unique orders, exposure, contribution and spend; label the exact exposure-adjusted difference as descriptive. Fractional minor units have a numerator and denominator.
4. Inspect the external design and uncertainty bound separately. Without both, do not recommend expanding spend. A bounded extension is a proposal to the owner, never permission to act. A stopped or unresolved comparison must not modify a campaign.

**Example:** the supplied three-order sample has a positive point comparison, yet its external net interval crosses the decision threshold. Return `BOUNDED_TEST`, not an instruction to scale. See `examples/output.json` for the complete fictional result.
