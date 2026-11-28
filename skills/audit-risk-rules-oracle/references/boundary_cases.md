# Boundary and edge cases for risk logic (test each at 5k, 10k, 25k and under two firm variants)

1. Equity exactly at the daily floor; one cent above; one cent below.
2. Equity exactly at the trailing floor; peak updated at the same tick as the drop (order of update vs check).
3. Day reset: one second before and after the reset time, in a winter week and a summer week; a reset between two ticks with no tick exactly at the boundary.
4. Reset while positions are open and floating loss exists: baseline uses balance, equity or higher-of per profile.
5. Restart: at 00:00, mid-day after a loss, mid-day after a lock; baseline and lock restored.
6. Trailing lock: the first time floor reaches the initial balance; profit exactly at the lock level; post-payout reset.
7. Consistency: ratio exactly at the threshold; total profit tiny (division by near zero); negative total; single trade exceeding the cap alone.
8. Min-lot: minimum lot risk equals allowed risk exactly; allowed risk below min-lot risk by one cent; zero allowed headroom.
9. Lot rounding: floor vs nearest at the step; lot rounds to zero; very large lot above broker maximum.
10. Spread blowout: spread exceeding 5% of the stop; zero spread; negative price or NaN.
11. Concurrent signals within the same millisecond on one account; two accounts same signal; per-account vs per-cluster open-trade limit.
12. Gap through stop: realized loss 3x the planned risk; ceiling exceeded by a single event; the lock still engages and flatten runs.
13. Weekend cutoff: minute before and after; position opened during the cutoff minute; flatten fire-once; Monday reset.
14. Payout: eligibility with exactly the minimum days/profitable days; the day a payout is withdrawn; floor after reset; inactivity day count at the limit.
15. Negative or zero balance/equity; equity above balance by a large floating gain; margin call level.
