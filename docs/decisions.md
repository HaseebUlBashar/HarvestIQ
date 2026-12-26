# HarvestIQ – Decision Log

## 26 December 2026 | Client Design Review Feedback

### 1. Market Rate Comparison and Advances
- Compare cooperative purchase rates with market rates before deducting advances.
- Advance adjustments must remain separate and must not reduce the purchase rate used for market comparison.

### 2. Saraku and Gorabalu Market Coverage
- Compare only when the relevant APMC has at least 10 distinct days of valid prices in the calendar month for the relevant variety.
- If fewer than 10 valid days are available, mark the comparison as `No market data`.
- Do not estimate, interpolate, or fill missing market prices.

### 3. Advance-Only Transactions
- Transactions containing an advance but no corresponding supply quantity must be set aside.
- Exception reason: `advance only`.

### 4. No-Tender Lots
- Lots with available stock but no corresponding tender sale must be set aside.
- Exception reason: `no tender`.
- Exclude these lots from completed tender sales and tender margin calculations.

### 5. Chali Classification
- Standardise Chali as Rashi for analytical reporting.
- Preserve the original source variety in raw data for traceability.

### 6. Additional Assumption: 10-Day Threshold
- Count distinct dates with valid APMC price observations for the relevant variety within each calendar month.
- Missing market observations must not be interpolated or treated as actual prices.

**Status:** These rules are recorded following client feedback. Written design approval is still pending.
