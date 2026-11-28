---
name: quant-world-champion-miner
description: Converts published rules of well-known traders and professional desks into explicit hypotheses with low prior weight, then pushes them through the same validation as any other idea. Use when mining practitioner systems, interviews or books for testable rules.
---

# Practitioner System Miner

## Stance
Competition results and track-record anecdotes are weak evidence: they are survivorship-biased, often on different instruments and eras, and rarely reproducible from the public description. Treat every practitioner system as a hypothesis with a LOW prior. It earns trust only by passing our gates on our data.

## Rules
1. Extract only rules that are stated explicitly (entry, stop, target, time, instrument, holding period). Quote the source location. If a rule is vague, record it as vague; do not invent precision.
2. Anything added to make the rule testable (thresholds, periods, volume multipliers) is flagged "researcher-chosen" and each variant is a registry trial. Cap the number of variants per idea in advance.
3. Check the stated mechanism and counterparty. If no mechanism is given, say so.
4. Map to available data: tick-volume rules need care on CFDs (tick volume is not traded volume); futures-specific edges need CFD equivalents.
5. Parameter budget: at most three free parameters; more is rejected before testing.
6. Do not copy performance claims into reports. Cite them as "claimed" with source, or omit.

## Common idea families (examples to test, not to trust)
Range-expansion breakouts after low-range days; trend vs mean-reversion bifurcation by asset behavior; opening-range breakouts; inventory-retracement bars; multi-strategy portfolios of simple rules.

## Output
Blueprint (identity, premise, session, entry, stop, exit, invalidation, data needs), list of researcher-chosen parameters, prior rating, registry entries, and status `CANDIDATE` only.
