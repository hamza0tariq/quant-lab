---
name: audit-risk-rules-oracle
description: Differential testing of the production risk engine and prop-rule logic against an independent reference oracle, plus a rule-exact Monte Carlo sanity check of reported pass, breach and payout probabilities. Use when auditing daily/trailing drawdown, thermostat tiers, consistency, payout eligibility, min-lot gates, locks and flatten logic, or when verifying that a firm profile is implemented exactly.
---

# Risk and Rules Oracle (differential testing)

## Idea
Two independent implementations disagreeing is a bug lead. The oracle (`scripts/prop_rules_oracle.py`) encodes drawdown and rule definitions explicitly and is itself tested (`scripts/oracle_selftest.py`, 17 hand-computed checks). You write a thin adapter around the production functions and run both on identical event streams.

## Procedure
1. Verify the oracle: `python scripts/oracle_selftest.py` must print all checks passed.
2. Read the firm profile (or the owner's reference rules) and the production risk code. Encode the profile in `Rules(...)`. Record each choice: daily basis, daily amount base, trailing type, trailing amount base, lock, reset time zone, equality semantics, consistency definition.
3. Write `adapter.py` (see `references/adapter_guide.md`): a function that takes an event (time, balance, equity, traded) and returns production's floors, headroom, breach, tier multiplier, lock/flatten decision. Use temporary DB/config copies and mocked clocks only.
4. Generate event streams: (a) boundary cases from `references/boundary_cases.md`; (b) random walks with seeds, including gaps, restarts mid-day, day boundaries in both daylight-saving regimes; (c) the real equity history if available.
5. Compare after every event: floors within 1e-6 relative, identical breach and lock decisions, tier multipliers at the same thresholds. Any difference = lead; find which definition production uses and whether it matches the firm profile. Production may be right and the profile wrong: confirm against the firm's official text.
6. Check protective margin: for each cluster, internal ceiling vs firm limit (buffer in percentage points and dollars at 5k/10k/25k). Zero or negative buffer is a finding. Compute the worst-case loss from one gap through the stop on each open position plus slippage and compare with the buffer.
7. Sizing checks at each account size using each edge's REAL stop-distance distribution: intended vs actual risk, min-lot overflow rate, effect of lot rounding (floor vs nearest), spread and commission inclusion.
8. Lock/flatten behavior: ceiling hit, flatten command sent, confirmation handled, retry on failure, lock persisted across restart, unlock only on the profile's reset event, flatten fired once.
9. Payout logic: eligibility conditions vs profile; no lock before eligibility can still be achieved; post-payout baseline reset; inactivity.
10. Economics sanity: `python scripts/prop_mc.py --daily daily_pnl.csv --col pnl_pct --window 30 --runs 20000 --target <t> --daily-limit <d> --max-dd <m> --dd-type <type> --intraday-adverse-pct <proxy> --haircut 0.5`. Compare with the system's reported probabilities; large unexplained gaps are findings. Report upper bounds, never "zero". Run with `--risk-scale` 0.5/1/1.5 and `--haircut` 0/0.5 to show sensitivity.
11. Fleet view: identical signals across N accounts breach together; compute fleet loss and fee-at-risk with correlation 1 and with the actual overlap.

## Property tests to add to the repo test suite
- Monotonicity: a lower equity never gives a higher headroom.
- Trailing floor never decreases (except documented post-payout reset).
- Day reset happens exactly at the profile's time in its time zone (both daylight regimes).
- A restart at any minute reproduces the same floors from persisted baselines.
- Lot size never exceeds allowed risk by more than the documented tolerance; zero or negative inputs produce no order, not an exception.

## Outputs
Adapter and comparison logs, list of disagreements with root cause, buffer table per cluster and account size, sizing table (intended vs actual), Monte Carlo sensitivity output, findings.
