# PROP FARM ACTIVE STRATEGIES: TRIGGER TIME & ALLOWED SESSION SPECIFICATION
> **Document Version:** v5.0.0-AUTHORITATIVE | **Status:** PRODUCTION COMPLIANCE ARMED  
> **Source Systems:** `Prop Farm/system/backend/edges/cfd/`, `Quant Lab Upgraded/strategies/prop_farm/`, MT5 Headless Execution Bridge  
> **Timezone Benchmarks:** 
> - **MT5 Server Time:** EET (UTC+2 in Winter / UTC+3 in Summer)
> - **NY EST Time:** Eastern Standard Time (UTC-5)
> - **UTC Time:** Universal Coordinated Time (UTC+0)
> - **PKT Time:** Pakistan Standard Time (UTC+5)

---

## 1. COMPREHENSIVE STRATEGY SESSION & TRIGGER AUDIT TABLE

| # | Strategy Edge ID | Symbol | TF | Mode | Order Type | MT5 Broker Window | NY EST Window | UTC Window | PKT Window (UTC+5) | Microstructure & Session Driver | Code vs. Dossier |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| **1** | `EDGE_NAS100_AFZAL_WAVY_BASE_H1_LONDON_v2` | NAS100 | H1 | **Harvest** | `MARKET` | **08:00 – 15:00** | 01:00 – 08:00 | 06:00 – 13:00 | **11:00 – 18:00 PKT**<br>(11:00 AM – 06:00 PM) | **London Core Session:** Pre-NY momentum drive and dynamic EMA contraction expansion. | **100% MATCH** |
| **2** | `EDGE_NAS100_GLOBEX_OVERNIGHT_DRIFT_M15` | NAS100 | M15 | **Harvest** | `MARKET` | **22:00 Entry**<br>(Exits 08:00) | 15:00 Entry<br>(Exits 01:00) | 20:00 Entry<br>(Exits 06:00) | **01:00 AM PKT Entry**<br>(Exits 11:00 AM PKT) | **NY Fed Dealer Inventory Drift:** Post-pit close equity inventory unwinding across Globex holding into London open. | **100% MATCH** |
| **3** | `EDGE_NAS100_M5_MATIO_DRIFT_VWAP` | NAS100 | M5 | **Sprint** | `LIMIT` | **17:30 – 22:30** | 10:30 – 15:30 | 15:30 – 20:30 | **20:30 – 01:30 PKT**<br>(08:30 PM – 01:30 AM) | **Post-Discovery US Cash Session:** Avoids 09:30–10:30 EST auction chop; passive limit entry at session VWAP. | **100% MATCH** |
| **4** | `EDGE_NAS100_MIDWEEK_CASH_MOMENTUM_M15_LONG_v2` | NAS100 | M15 | **Sprint** | `MARKET` | **Wed 17:00 – 18:00** | Wed 10:00 – 11:00 | Wed 15:00 – 16:00 | **Wed 20:00 – 21:00 PKT**<br>(08:00 PM – 09:00 PM) | **Midweek Cash Allocation:** Captures documented Wednesday morning institutional capital rebalancing. | **100% MATCH** |
| **5** | `EDGE_NAS100_OVERNIGHT_BIAS_ORB_M15_Sprint_v1` | NAS100 | M15 | **Sprint** | `MARKET` | **16:30 – 17:00** | 09:30 – 10:00 | 14:30 – 15:00 | **07:30 PM – 08:00 PM PKT** | **US Cash Opening Range Breakout:** Overnight bias filtered opening bar impulse (Asymmetric 0.50R sprint). | **100% MATCH** |
| **6** | `EDGE_NAS100_OVERNIGHT_BIAS_ORB_M15_Harvest_v2` | NAS100 | M15 | **Harvest** | `MARKET` | **16:30 – 17:00** | 09:30 – 10:00 | 14:30 – 15:00 | **07:30 PM – 08:00 PM PKT** | **US Cash Opening Range Breakout:** Overnight bias filtered opening bar impulse (Expanded 1.5R–2.0R harvest). | **100% MATCH** |
| **7** | `EDGE_NAS100_OVERNIGHT_INVENTORY_DRIFT_M15` | NAS100 | M15 | **Harvest** | `MARKET` | **23:15 – 24:00 Entry**<br>(Exits 07:00) | 16:15 – 17:00 Entry<br>(Exits 00:00) | 21:15 – 22:00 Entry<br>(Exits 05:00) | **02:15 – 03:00 PKT Entry**<br>(Exits 10:00 AM PKT) | **Post-Cash Close Imbalance Drift:** Triggered at 23:15 MT5 following NYSE cash close, holding across Asia into Frankfurt open. | **100% MATCH** |
| **8** | `EDGE_NAS100_VAULT_BREAK_M30` | NAS100 | M30 | **Sprint** | `LIMIT` | **18:00 – 22:30** | 11:00 – 15:30 | 16:00 – 20:30 | **21:00 – 01:30 PKT**<br>(09:00 PM – 01:30 AM) | **Chianti Noise Envelope Expansion:** Passive limit resting at $0.30\times\text{ATR}$ boundary anchored to CME Midnight (`08:00 MT5`). | **100% MATCH** |
| **9** | `EDGE_SPX500_TURN_OF_MONTH_M15_Sprint_v1` | SPX500 | M15 | **Sprint** | `MARKET` | **18:00 – 19:00**<br>(Days -1 to +4) | 11:00 – 12:00<br>(Days -1 to +4) | 16:00 – 17:00<br>(Days -1 to +4) | **21:00 – 22:00 PKT**<br>(09:00 PM – 10:00 PM) | **Turn-of-Month Institutional Flow:** Monthly systematic retirement fund liquidity inflows (Sprint exit profile). | **100% MATCH** |
| **10** | `EDGE_SPX500_TURN_OF_MONTH_M15_Harvest_v2` | SPX500 | M15 | **Harvest** | `MARKET` | **18:00 – 19:00**<br>(Days -1 to +4) | 11:00 – 12:00<br>(Days -1 to +4) | 16:00 – 17:00<br>(Days -1 to +4) | **21:00 – 22:00 PKT**<br>(09:00 PM – 10:00 PM) | **Turn-of-Month Institutional Flow:** Monthly systematic retirement fund liquidity inflows (Harvest 2.0R runner). | **100% MATCH** |
| **11** | `EDGE_STRAT129_XAUUSD_D1_COSTA_MACRO_BREAKOUT_Sprint_v1` | XAUUSD | D1 | **Sprint** | `MARKET` | **00:00**<br>(Daily Bar Close) | 17:00<br>(Daily Close) | 22:00<br>(Daily Close) | **03:00 AM PKT**<br>(Daily Roll / Close) | **Global Macro Volatility Expansion:** Donchian 20-day high breakout evaluated at daily bar close. | **100% MATCH** |
| **12** | `EDGE_STRAT129_XAUUSD_D1_COSTA_MACRO_BREAKOUT_Harvest_v2` | XAUUSD | D1 | **Harvest** | `MARKET` | **00:00**<br>(Daily Bar Close) | 17:00<br>(Daily Close) | 22:00<br>(Daily Close) | **03:00 AM PKT**<br>(Daily Roll / Close) | **Global Macro Volatility Expansion:** Donchian 20-day breakout evaluated at daily bar close (Extended trend runner). | **100% MATCH** |
| **13** | `EDGE_STRAT134_XAUUSD_M15_THOPHET_SMC` | XAUUSD | M15 | **Harvest** | `LIMIT` | **16:00 – 22:00** | 09:00 – 15:00 | 14:00 – 20:00 | **19:00 – 01:00 PKT**<br>(07:00 PM – 01:00 AM) | **US Cash Institutional Retracement:** 50% discount equilibrium entry into confirmed M15 order blocks. | **100% MATCH** |
| **14** | `EDGE_STRAT25_SPX500_CONNORS_MR_D1_Sprint_v1` | SPX500 | D1 | **Sprint** | `MARKET` | **00:00**<br>(Daily Bar Close) | 17:00<br>(Daily Close) | 22:00<br>(Daily Close) | **03:00 AM PKT**<br>(Daily Roll / Close) | **Connors Extreme Mean Reversion:** RSI-2 $< 10$ snap-back evaluated at daily bar close (2-day holding sprint). | **100% MATCH** |
| **15** | `EDGE_STRAT25_SPX500_CONNORS_MR_D1_Harvest_v2` | SPX500 | D1 | **Harvest** | `MARKET` | **00:00**<br>(Daily Bar Close) | 17:00<br>(Daily Close) | 22:00<br>(Daily Close) | **03:00 AM PKT**<br>(Daily Roll / Close) | **Connors Extreme Mean Reversion:** RSI-2 $< 10$ snap-back evaluated at daily bar close (Multi-day mean reversion). | **100% MATCH** |
| **16** | `EDGE_USDJPY_ASIAN_DONCHIAN_BREAK_H1_Sprint_v1` | USDJPY | H1 | **Sprint** | `MARKET` | **10:00 – 13:00**<br>(Asian Box: 02:00–09:00) | 03:00 – 06:00<br>(Asian Box: 19:00–02:00) | 08:00 – 11:00<br>(Asian Box: 00:00–07:00) | **13:00 – 16:00 PKT**<br>(01:00 PM – 04:00 PM PKT;<br>Box: 05:00 AM – 12:00 PM) | **London Cash Open Drive:** Breakout of Asian channel driven by European morning FX order flow. | **100% MATCH** |
| **17** | `EDGE_USDJPY_ASIAN_DONCHIAN_BREAK_H1_Harvest_v2` | USDJPY | H1 | **Harvest** | `MARKET` | **10:00 – 13:00**<br>(Asian Box: 02:00–09:00) | 03:00 – 06:00<br>(Asian Box: 19:00–02:00) | 08:00 – 11:00<br>(Asian Box: 00:00–07:00) | **13:00 – 16:00 PKT**<br>(01:00 PM – 04:00 PM PKT;<br>Box: 05:00 AM – 12:00 PM) | **London Cash Open Drive:** Breakout of Asian channel holding for multi-session trend continuation into EOD. | **100% MATCH** |
| **18** | `EDGE_XAUUSD_OVERNIGHT_REGIME_DRIFT_M15_Sprint_v1` | XAUUSD | M15 | **Sprint** | `MARKET` | **01:00 – 02:00 Entry**<br>(Exits 10:00) | 18:00 – 19:00 Entry<br>(Exits 03:00) | 23:00 – 00:00 Entry<br>(Exits 08:00) | **04:00 – 05:00 AM PKT Entry**<br>(Exits 01:00 PM PKT) | **Asian Bullion Dealer Rebalance:** Enters at Tokyo open, holding through Asian session into European LBMA open. | **100% MATCH** |
| **19** | `EDGE_XAUUSD_OVERNIGHT_REGIME_DRIFT_M15_Harvest_v2` | XAUUSD | M15 | **Harvest** | `MARKET` | **01:00 – 02:00 Entry**<br>(Exits 10:00) | 18:00 – 19:00 Entry<br>(Exits 03:00) | 23:00 – 00:00 Entry<br>(Exits 08:00) | **04:00 – 05:00 AM PKT Entry**<br>(Exits 01:00 PM PKT) | **Asian Bullion Dealer Rebalance:** Asian session entry holding for multi-session expansion into European liquidity. | **100% MATCH** |
| **20** | `EDGE_XAUUSD_PWH_BREAKOUT_H1` | XAUUSD | H1 | **Harvest** | `MARKET` | **08:00 – 20:00** | 01:00 – 13:00 | 06:00 – 18:00 | **11:00 – 23:00 PKT**<br>(11:00 AM – 11:00 PM) | **Prior Week Liquidity Breakout:** Active during London & NY Cash hours when prior week high/low liquidity sweeps occur. | **100% MATCH** |

---

## 2. CHRONOLOGICAL PKT TIMELINE (24-HOUR TRADING DAY IN PAKISTAN TIME)

For live monitoring from Pakistan (`UTC+5`), the strategies trigger across 4 distinct institutional operational windows throughout the day:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        24-HOUR PKT OPERATIONAL TRADING TIMELINE                        │
└────────────────────────────────────────────────────────────────────────────────────────┘

 [03:00 AM - 05:00 AM PKT] • ASIAN SESSION OPEN & DAILY ROLL
  ├─ 03:00 AM PKT: Daily Close Evaluations (Costa Gold D1, Connors SPX D1)
  └─ 04:00 AM - 05:00 AM PKT: Gold Overnight Regime Drift (Tokyo Open Entry)

 [11:00 AM - 04:00 PM PKT] • LONDON CASH MORNING DRIVE
  ├─ 11:00 AM PKT: Afzal Wavy Base H1 & Gold PWH Breakout H1 activate
  ├─ 12:00 PM PKT: USDJPY Asian Range completes (Box established)
  └─ 01:00 PM - 04:00 PM PKT: USDJPY London Donchian Breakout triggers

 [07:00 PM - 10:00 PM PKT] • NEW YORK CASH OPEN & OPENING DRIVE
  ├─ 07:00 PM PKT: Thophet SMC M15 activates for US Cash Session
  ├─ 07:30 PM - 08:00 PM PKT: NAS100 ORB M15 (Sprint & Harvest) Cash Open Breakout
  ├─ 08:00 PM - 09:00 PM PKT (Wednesdays): NAS100 Midweek Cash Momentum M15
  └─ 09:00 PM - 10:00 PM PKT (Turn-of-Month): SPX500 Turn of Month Drift M15

 [08:30 PM - 03:00 AM PKT] • POST-DISCOVERY INSTITUTIONAL DRIFT & CLOSE
  ├─ 08:30 PM - 01:30 AM PKT: NAS100 Matio VWAP Drift M5 (Passive Limit Orders)
  ├─ 09:00 PM - 01:30 AM PKT: NAS100 Vault Break M30 (Passive Limit Orders)
  ├─ 01:00 AM PKT: NAS100 Globex Overnight Drift M15 Entry
  └─ 02:15 AM - 03:00 AM PKT: NAS100 Overnight Inventory Drift M15 Entry
```

---
*Governed autonomously by the Quant Lab Validation Operator under Protocol v5.0.*
