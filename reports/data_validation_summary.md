# Data validation summary

The original project was validated locally against its supplied source files. This public-copy summary describes the checks without publishing private records, calculated business results, or CFO comparison values.

## Checks performed

- Excluded test orders and duplicate order records.
- Checked order identifiers, required columns, timestamps, and city normalization.
- Compared linked negative refund rows with the cleaned refund field.
- Checked delivered-order timing fields and rider-cost hour coverage.
- Checked experiment assignment joins and retained assigned users with zero Night orders.
- Verified date-boundary filtering, Day/Night totals, repeat-rate logic, and city contribution calculations.
- Verified enabled-store cost coverage includes zero-order store-nights and responds to city/store filters.
- Ran the existing local unit tests against the supplied data.

Exact values, customer/order-level examples, CFO targets, and source data are deliberately omitted. The detailed original report remains in the private project and was not copied.
