---
name: quant-ssrn-academic-miner
description: Turns peer-reviewed and working-paper research into registered, testable hypotheses for CFD instruments, with verified citations, replication-first discipline and realistic expectations about decay. Use when ingesting a paper, an academic anomaly or a published rule.
---

# Academic Anomaly Miner

## Rules
1. Cite only what you can verify: authors, year, venue, and a DOI or URL. If you cannot verify a reference, mark it `UNVERIFIED CITATION` and do not use its numbers.
2. Published effects are claims to replicate on our data, instrument, costs and period. Expect smaller effects after publication; apply a haircut and require the effect to survive costs.
3. Report what the paper actually measured (asset, period, horizon, statistic) and what it did not. Do not stretch a result to other assets, horizons or session definitions.
4. Do not repeat strong summaries ("eliminates crashes", "over 100% of returns") as facts. Record them as the paper's claim, with the caveat and any replication or contrary evidence you find.

## Candidate topics for CFD intraday/swing work (verify each)
Overnight versus intraday return split in index products (check CFD financing costs and the fact that CFD prices follow near-24h futures); turn-of-month calendar effect; time-of-day and session effects; volatility-managed sizing (evidence is mixed out of sample); liquidity and spread dynamics around events; cross-asset momentum or carry only where tradable as CFDs.
Out of scope without data: order-book imbalance, single-stock earnings drift, 13F flows.

## Ingestion protocol
1. Extract: asset, sample period, horizon, rule, reported statistic (t-stat or Sharpe), cost treatment.
2. Hurdle: reported t > `t_stat_literature_claims` (3.0) for novel factors, otherwise treat as weak prior.
3. Mechanism and counterparty written in plain words.
4. Cost check: round-turn commission, P90 spread, financing/swap on overnight holds for the actual CFD.
5. Convert to a blueprint with a complete rule set; every parameter the paper does not specify is flagged "researcher-chosen" and each variant counts as a trial.
6. Register hypothesis and trial before testing (see ledger skill). Output to `strategies/candidate/`.

## Output
Blueprint file, citation list with verification status, expected sign and size, cost sensitivity, registry entry.
