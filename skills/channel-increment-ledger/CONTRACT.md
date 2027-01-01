# Channel Increment Ledger v1.1.0
Offline stdlib Python reference implementation, independent of text model. This is a local computation, not an authorization engine or a certificate of experimental validity.

## Inputs
One JSON object with exactly `config` (object), `orders` (array), `spend` (array), or `--config config.json --orders orders.csv --spend spend.csv`. CSV headers must be exactly the fields listed, any order. UTF-8, optional BOM; CSV integers decimal digits. JSON keys may not repeat. JSON numeric fields are integers (booleans and floats rejected); row monetary amounts and counts are nonnegative, up to 10^15 per field, all money expressed in the same **minor currency unit** (the "cents" suffix means currency minor units). The tool does not exchange currencies or determine a currency's decimal exponent. Limit 500,000 rows per ledger and 192 MiB per file. IDs/SKUs are nonblank, at most 256 characters, with no ASCII C0 controls (U+0000–U+001F, including quoted newlines/tabs) and no DEL (U+007F). CSV quoting is not an exception: RECONCILE rather than stripping or normalizing such characters; use opaque synthetic or anonymized IDs. Currency must be three uppercase letters. Dates are YYYY-MM-DD inclusive; all use one externally reconciled timezone/day convention.

### config
- `currency,start,end,as_of`: strings. Window start ≤ end ≤ as_of. Whole cohort must satisfy as_of − end >= return_days.
- `return_days,control_units,treatment_units,required_surplus_cents,extension_cap_cents,proposed_test_spend_cents`: integers. Both exposures strictly positive. Units must describe the same eligible unit and assignment process in both arms, not clicks from one platform vs people from another. Cap refers to a reviewed proposal for the **next** test/extension; its existence does not authorize execution.
- `orders_complete,spend_complete,variable_costs_complete,spend_disjoint,control_validated`: booleans. The first four must be true before accounting. The reviewer supplies control_validated only after assessing comparable assignment, contamination, interference, seasonality, unit and time windows. An operator-generated flag is not proof.
- `incremental_net_bound_cents`: optional null or object `{low:int,high:int}` signed and ordered. `bound_method`: optional text (nonempty for bound use). Supply an independent qualified, prespecified interval **in treatment-total minor units**, for the *net contribution contrast* defined below. The tool does not infer the interval from summaries; it checks numerical compatibility and relies only on an explicit reviewer attestation. It must cover the computed descriptive contrast; otherwise HOLD/BOUNDED_TEST.

### orders fields
`order_id,arm,sku,currency,sale_date,paid_cents,net_refund_cents,tax_cents,cogs_cents,shipping_cents,fees_cents,observed_until`.
One complete settled-order record, including canceled/refunded orders relevant to this cohort. Multiple line items or snapshots must be normalized upstream to a complete unique order, not independently counted. Product cost includes all variable product cost; shipping covers variable logistics/fulfilment; fees include per-order commissions and processing. `paid_cents` is the gross captured amount; `net_refund_cents` denotes the total refunded amount including reversed taxes (not a second tax deduction); `tax_cents` is net tax retained/remitted **after** refunds. This naming convention is historical: do not supply refund excluding tax. Sum of refund plus net tax cannot exceed paid. COGS, shipping and fee amounts may remain positive after full refunds.

### spend fields
`id,arm,currency,date,cents`: one settled, variable campaign-expense entry, not already in order fees or other costs. Refund of a spend entry must be netted upstream; negative entries rejected. A complete empty ledger is valid for zero expenditure. Both arms can carry spend.

## Accounting and decisions
All input syntax and IDs are checked before use, even outside the window. Exact duplicate ID/record pairs are deduplicated; same ID with conflicting data triggers RECONCILE. Unique rows outside the window are counted, not summed. No future spending/order observation. Included orders must have been observed at least return_days beyond sale date and no later than as_of. Included rows must have same currency. If a refund or adjustment risk remains beyond the observed horizon, revisit the contract, do not claim maturity by calendar alone.

For each arm:
`contribution = paid − refund − net tax − COGS − shipping − order fees`
`net = contribution − campaign spend`

The descriptive contrast is exactly `treatment.net − control.net × treatment.units / control.units`. Fractions retain numerator and positive denominator, without rounding. It includes all SKUs actually observed; do not interpret a changing product mix as the same product margin or extrapolate to a future mix. Relative exposure scaling is descriptive, not proof that scaling orders/risk is linear. Zero orders in one/both arms may be accounted for if complete with positive exposure, but is not proof of a causal null.

`cap_valid` means 0 < proposed_test_spend_cents ≤ extension_cap_cents.
- Invalid/incomplete/immature/inconsistent input → RECONCILE.
- No attested design, absent bounds, absent method or bound incompatible with contrast → BOUNDED_TEST if cap_valid else HOLD.
- Valid interval upper ≤ 0 → STOP.
- 0 < upper ≤ required surplus → HOLD.
- Lower > required surplus → BOUNDED_EXTENSION if cap_valid else HOLD.
- Lower ≤ hurdle < upper → BOUNDED_TEST if cap_valid else HOLD.
These are conservative recommendation labels in a reviewed analysis. No budget access, vendor calls or actions. A next-step test or extension still requires the owner's approval and a defensible measurement plan.

## Output
JSON object with schema/operator_version, decision, reason_codes (stable nonempty categories), audit counts (input rows/identical duplicates/excluded unique rows, separately for order/spend), currency on success, arms.control/treatment {units,orders,paid_cents,refund_cents,tax_cents,cogs_cents,shipping_cents,fees_cents,contribution_cents,spend_cents,net_cents,net_per_unit_cents,orders_per_unit}, exact descriptive_delta_cents {num,den}, interval_net_cents null or externally attested {low,high,origin}, formula label. Errors have null aggregates and no original rows, identifiers, filenames or external texts; input issues are a successful structured RECONCILE, parse/file/mode problems exit 2 with valid JSON. `extension_allowed:false`, `action_taken:false` and `execution_authorized:false` **always**, including BOUNDED_EXTENSION.

## Limits and accounting references
Only use trusted local files you are authorized to read. This is not a sandbox for untrusted paths or uploads. The implementation reads the supplied records into memory; the row/file maxima are rejection limits, not a hardware guarantee. Test large exports on representative hardware.

This is a custom contribution ledger, not an implementation of an accounting standard or any vendor's reporting layout. Illustrations of why fields must be mapped explicitly: [Shopify’s sales-report definitions](https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/default-reports/sales-report) distinguish sales, reversals and product costs. For the difference between attribution and an experiment, see [Google Ads’ introduction to Conversion Lift](https://support.google.com/google-ads/answer/12003020). Neither vendor implements or endorses the formulas or decision labels in this package.
