# Public strategy lessons

This document summarizes process changes from prior slip review and project use. It does not establish that the revised approach is more predictive. Individual slips are too small a sample to prove a strategy works.

## What changed

- The old research path could return zero selections despite hundreds of discovered fixtures because it required current-season squad-depth records, five evidence scores, non-result markets only, and a narrow recency gate. Those requirements measured context coverage rather than whether a public, priced forecast existed.
- The generator now accepts any source-backed pre-match market, including 1X2, double chance, draw-no-bet, and goal markets. It ranks by the published selection probability and keeps one selection per fixture.
- It adds the highest-ranked selections until the combined public reference odds reach 50.0, using a single daily slip. A missing lineup, squad file, comment, or narrative score no longer removes an otherwise priced forecast.
- Every probability and price still needs a source and recent retrieval time. The system cannot truthfully manufacture them if the feed is empty or a market is unavailable.
- The report shows per-leg probabilities and the product of those estimates as a rough accumulator illustration. That product assumes independence and is not a calibrated joint probability; same-slate game outcomes and model errors may be correlated.

## Limits to keep visible

- A 50.0 decimal price implies roughly a 2% break-even chance before bookmaker margin. Reaching the odds floor by adding legs makes the ticket harder to land, not safer.
- Tipster percentages are estimates, not observed guarantees. Compare their market definitions and timestamps and call out disagreements.
- Public reference odds from other regions may differ from SportyBet Nigeria. Confirm each selection and current price manually before entry.
- Track each pick before kickoff and review settled results across a large sample before claiming improvement. Do not change the model based on one win or loss.

The match-by-match source review and booked market history stay local in `work/` and are excluded from the public GitHub sync.
