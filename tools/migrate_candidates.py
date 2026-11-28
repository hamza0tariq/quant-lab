#!/usr/bin/env python3
"""
migrate_candidates.py — Phase 0 candidate reset + standardization (plan §23/§29/§30/§31/§32).

Reads the pre-revert strategies/ tree (read-only) and emits ONE canonical
CandidateSpec v6 file per unique strategy into candidate-staging, with:
  - YAML frontmatter per plan §23.2, extended with edge_brief (§30),
    sprint:/harvest: geometry profiles (§29; prop rules never gate, §33),
    IANA-timezone sessions (§31), legacy block (prior verdict NEVER trusted).
  - ALL result/verdict fields stripped (candidates carry spec only).
  - Dedupe: Sprint/Harvest variants collapse onto their base via
    predecessor_base_id; byte-identical twins and canonical-hash twins merge;
    else (symbol, timeframe, canonical engine, parameter vector).
  - Anything whose required fields cannot be extracted WITHOUT inventing
    (no engine match, prose-only rules, missing mechanism/provenance,
    non-canonical timeframe, templated-empty blueprint) goes to
    _manual_review/ with a MISSING_FIELDS list. Corrupt/unparseable input
    goes to _quarantine/ with a reason. Nothing is guessed.

Stdlib + PyYAML only. Runs on Python 3.12.

Usage:
  python3 migrate_candidates.py [--source DIR] [--out DIR] [--lab-root DIR]
Defaults point at the 2026-11-28 import layout.
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from pathlib import Path

import yaml

# --------------------------------------------------------------------------
# Canonical vocabularies (plan §23.2 / §23.3 / §30)
# --------------------------------------------------------------------------
TIMEFRAMES = {"M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"}
ASSET_CLASSES = {"index_cfd", "metals_cfd", "fx_major", "fx_cross",
                 "crypto_perp", "equity_cash", "futures"}
DIRECTIONS = {"LONG", "SHORT", "BOTH"}
# Driver taxonomy, plan §30 item 2 (fixed list; "other" requires text).
DRIVER_CLASSES = {
    "overnight_inventory", "session_open_expansion", "intraday_momentum",
    "mean_reversion", "volatility_regime", "calendar_seasonality",
    "microstructure_liquidity", "macro_news_drift", "cross_asset_lead_lag",
    "other",
}
# Canonical engines = evaluator functions in quant_core/validation/
# strategy_dispatch.py (+ _eval_multi_inside_bar_breakout in strategy_spec.py,
# which the dispatcher imports). The dispatcher routes by keyword on
# strategy_id/archetype; map_engine() below mirrors that router exactly so a
# candidate's `engine` names the evaluator that would actually run it.
CANONICAL_ENGINES = {
    "afzal_wavy_base", "connors_mean_reversion", "calendar_anomaly",
    "turn_of_month", "opening_range_breakout", "nr4_compression",
    "supertrend_pullback", "donchian_trend", "asian_sweep",
    "chianti_overnight_trisection", "silfrain_bollinger_reversal",
    "multi_inside_bar_breakout",
}
# Result/verdict keys that must NEVER appear in a candidate file (§23.2).
RESULT_KEYS = {
    "verdict", "final_label", "win_rate", "profit_factor", "net_sum_r",
    "net_r", "mean_r", "expectancy", "metrics", "score", "scores",
    "max_drawdown", "drawdown", "pf", "wfe", "dsr", "sharpe", "ci_lower",
    "ci_upper", "total_trades", "reason_codes", "stage_results",
    "validation_status", "qualified", "vault_trades", "vault_pf",
}
BROKER_TZ_NOTE = ("broker server time = ET+7 (UTC+2 winter / UTC+3 summer) "
                  "per plan §36; converted to America/New_York at ingest (§31/§34)")

SYMBOL_ASSET_CLASS = {
    "NAS100": "index_cfd", "SPX500": "index_cfd", "US30": "index_cfd",
    "DE40": "index_cfd", "GER40": "index_cfd", "US500": "index_cfd",
    "XAUUSD": "metals_cfd", "GOLD": "metals_cfd", "XAGUSD": "metals_cfd",
    "USDJPY": "fx_major", "EURUSD": "fx_major", "GBPUSD": "fx_major",
    "AUDUSD": "fx_major", "USDCAD": "fx_major", "USDCHF": "fx_major",
    "NZDUSD": "fx_major", "EURGBP": "fx_cross", "GBPJPY": "fx_cross",
    "EURJPY": "fx_cross", "AUDCAD": "fx_cross", "AUDJPY": "fx_cross",
    "BTCUSD": "crypto_perp", "ETHUSD": "crypto_perp",
}
FUTURES_NATIVE = {  # §31.4 futures<->CFD mapping (only when source says so)
    "NQ": "NAS100", "ES": "SPX500", "YM": "US30", "GC": "XAUUSD",
    "SI": "XAGUSD", "FDAX": "DE40", "6J": "USDJPY",
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def clean(s):
    if s is None:
        return None
    s = re.sub(r"\s+", " ", str(s)).strip().strip("`").strip()
    return s or None


def first_match(patterns, text, flags=re.I):
    for p in patterns:
        m = re.search(p, text, flags)
        if m:
            return m
    return None


# --------------------------------------------------------------------------
# Engine mapping — mirrors strategy_dispatch.get_strategy_eval_func routing.
# Returns (canonical_engine, how) or (None, reason). NEVER defaults silently:
# the dispatcher's final else-branch (opening_range_breakout) is NOT used,
# because plan §23.3 requires an unambiguous registry match.
# --------------------------------------------------------------------------
def map_engine(strategy_id, archetype, source_engine):
    sid = (strategy_id or "").lower()
    arch = (archetype or "").lower()
    src = (source_engine or "").lower()
    blob = f"{sid} {arch} {src}"
    rules = [
        (("dominant" in sid or "multi_inside" in sid), "multi_inside_bar_breakout"),
        (("chianti" in blob or "trisection" in blob), "chianti_overnight_trisection"),
        (("silfrain" in blob or "bollinger_bottom" in blob or "measured_wave" in blob),
         "silfrain_bollinger_reversal"),
        (("wavy" in blob or "afzal" in blob), "afzal_wavy_base"),
        (("connors" in blob or arch == "mean_reversion" or "mean_reversion" in src
          or "vwap_mean_reversion" in src or "rsi" in sid), "connors_mean_reversion"),
        (("donchian" in blob or "turtle" in blob), "donchian_trend"),
        (("turn_of_month" in blob or arch in ("calendar_flow", "turn_of_month")
          or "turn_of_month" in sid), "turn_of_month"),
        (("nr4" in blob or "compression" in blob or arch == "compression_breakout"
          or "inside_bar" in blob), "nr4_compression"),
        (("supertrend" in blob or "kichek" in blob or arch == "trend_pullback"
          or "pullback" in blob), "supertrend_pullback"),
        (("sweep" in blob or "asian" in blob or "pdh" in blob or "pwh" in blob
          or "fvg" in blob or arch == "session_anomaly"
          or "liquidity_sweep" in src), "asian_sweep"),
        (("orb" in sid or "opening" in blob or arch == "opening_range"
          or "opening_range" in src or "expansion" in sid), "opening_range_breakout"),
        (("drift" in blob or "overnight" in blob or "midweek" in blob
          or "monday" in blob or "calendar" in blob or "session_drift" in src
          or arch == "calendar_anomaly"), "calendar_anomaly"),
    ]
    for cond, eng in rules:
        if cond:
            return eng, f"dispatch-router keyword match -> {eng}"
    return None, "no unambiguous engine-registry match (dispatch router would fall through to default)"


def map_driver(strategy_id, archetype, engine, mechanism_text):
    """Driver class from explicit archetype/engine/keyword evidence only."""
    blob = f"{strategy_id} {archetype} {engine}".lower()
    table = [
        (("turn_of_month" in blob or "midweek" in blob or "monday" in blob
          or "thursday" in blob or "calendar" in blob), "calendar_seasonality"),
        (("overnight" in blob or "globex" in blob or "inventory" in blob),
         "overnight_inventory"),
        (("orb" in blob or "opening" in blob or "cash_open" in blob
          or "initial_balance" in blob or "session_breakout" in blob),
         "session_open_expansion"),
        (("mean_reversion" in blob or "connors" in blob or "fade" in blob
          or "exhaustion" in blob or "reversal" in blob), "mean_reversion"),
        (("nr4" in blob or "compression" in blob or "wavy" in blob
          or "squeeze" in blob or "volatility" in blob), "volatility_regime"),
        (("sweep" in blob or "fvg" in blob or "smc" in blob or "liquidity" in blob
          or "orderflow" in blob or "vwap" in blob), "microstructure_liquidity"),
        (("news" in blob or "pead" in blob or "macro" in blob or "earnings" in blob),
         "macro_news_drift"),
        (("momentum" in blob or "breakout" in blob or "donchian" in blob
          or "turtle" in blob or "trend" in blob), "intraday_momentum"),
    ]
    for cond, drv in table:
        if cond:
            return drv
    return None


# --------------------------------------------------------------------------
# Source parsing
# --------------------------------------------------------------------------
class Raw:
    def __init__(self, prior_status, prior_path):
        self.prior_status = prior_status
        self.prior_paths = [prior_path]
        self.strategy_id = None
        self.family_id = None
        self.parent_id = None
        self.predecessor_base_id = None
        self.cluster_mode = None          # SPRINT | HARVEST (variant files)
        self.symbol = None
        self.timeframe_raw = None
        self.direction_raw = None
        self.archetype = None
        self.source_engine = None
        self.canonical_hash = None
        self.title = None
        self.mechanism = None             # economic premise text (source words)
        self.provenance = {}              # type/ref/verbatim_claim
        self.session_raw = None           # raw session-window string
        self.flat_raw = None
        self.execution_raw = None
        self.tif_bars = None
        self.stop_raw = None              # parsed dict or None
        self.target_raw = None
        self.max_holding_bars = None
        self.max_trades_per_day = None
        self.max_losses_per_day = None
        self.params = OrderedDict()       # name -> {value, grid, unit}
        self.filters = {}
        self.sister_assets = []
        self.native_instrument = None
        self.variant_geometry = {}        # for Sprint/Harvest variant files
        self.body_excerpt = ""
        self.parse_error = None
        self.content_hash = None
        self.assumptions = []


def parse_yaml_header(text):
    m = re.search(r"```yaml\s*\n(.*?)```", text, re.S)
    if not m:
        return None
    try:
        y = yaml.safe_load(m.group(1))
        return y if isinstance(y, dict) else None
    except Exception:
        return None


def parse_prose_header(text, raw):
    """Files without a ```yaml header carry **Key:** `value` lines."""
    pats = {
        "strategy_id": [r"\*\*Strategy ID:\*\*\s*`([^`]+)`",
                        r"^#\s+(?:STRATEGY VALIDATION DOSSIER|Strategy Validation Dossier):\s*([A-Z0-9_]+)"],
        "family_id": [r"\*\*Family ID:\*\*\s*`([^`]+)`"],
        "canonical_hash": [r"\*\*Descriptor Hash:\*\*\s*`([0-9a-f]{64})`",
                           r"\*\*Canonical SHA-256 Hash:\*\*\s*`([0-9a-f]{64})`"],
    }
    for key, ps in pats.items():
        m = first_match(ps, text)
        if m:
            setattr(raw, key, clean(m.group(1)))
    m = first_match([r"\*\*Asset Symbol:\*\*\s*`([^`]+)`",
                     r"\*\*Target Asset:\*\*\s*([A-Z0-9]+)",
                     r"\*\*Asset Class:\*\*[^\n]*`([A-Z0-9]{3,8})`"], text)
    if m:
        raw.symbol = clean(m.group(1)).split()[0]
    m = first_match([r"\*\*Timeframe:\*\*\s*`([^`]+)`",
                     r"\*\*Base Timeframe:\*\*?\s*`?([A-Z0-9]+)`?"], text)
    if m:
        raw.timeframe_raw = clean(m.group(1))
    m = first_match([r"\*\*Directional Mandate:\*\*\s*`?([A-Za-z ]+)`?"], text)
    if m:
        raw.direction_raw = clean(m.group(1))


def blueprint_slice(text):
    """Spec extraction is scoped to the blueprint region (Stage 0/1). Stage 2+
    is RESULTS (baselines, sensitivity matrices, calibrated caps) and must
    never be mined for spec fields — that would be salvaging from outcomes."""
    m = re.search(r"\n#{2,3}\s*(?:STAGE 2|Stage 2|2\. Stage)\b", text)
    return text[:m.start()] if m else text


def extract_blueprint(text, raw):
    """Extract spec fields from dossier Stage-1 / blueprint prose. Regex only
    over explicit labelled lines; templated placeholders are treated as absent."""
    text = blueprint_slice(text)
    PLACEHOLDERS = {"aligned with core hypothesis", "declared catalyst hours",
                    "declared ex-ante", "n/a", "none", ""}
    def grab(pats):
        m = first_match(pats, text)
        if not m:
            return None
        v = clean(m.group(1))
        if v is None or v.lower() in PLACEHOLDERS:
            return None
        return v

    raw.session_raw = grab([
        r"Declared Session Window:\*\*\s*`([^`]+)`",
        r"Declared Session Window:\*\*\s*([^\n]+)",
        r"Allowed Trading Hours:\*\*\s*([^\n]+)",
        r"Session Gate:\*\*\s*([^\n]+)",
        r"Operating Window:\*\*\s*`([^`]+)`",
        r"Active Session Window:\*\*\s*`([^`]+)`",
    ])
    raw.flat_raw = grab([
        r"Mandatory flat at\s*`([^`]+)`",
        r"Hard Flat Time:\*\*\s*([^\n]+)",
        r"Mandatory Flat Time Cut:\*\*\s*`([^`]+)`",
        r"Mandatory Time Cut:[^\n]*flat at\s*`([^`]+)`",
        r"flat at\s*`?([0-9]{1,2}:[0-9]{2}\s*[A-Z]{2,4})`?",
        r"flat by\s*`?([0-9]{1,2}:[0-9]{2}[^`)]*)`?",
    ])
    mech = grab([
        r"Structural Macro (?:Trend )?Premise:\*\*\s*`([^`]+)`",
        r"Macro Trend Premise:\*\*\s*`([^`]+)`",
    ])
    if not mech or len(mech) < 40:
        # Full line after the label (premise often continues past the backticks)
        line = grab([r"Structural Macro (?:Trend )?Premise:\*\*\s*([^\n]+)",
                     r"Macro Trend Premise:\*\*\s*([^\n]+)"])
        if line:
            line = clean(re.sub(r"[`$\\]", " ", line))
            if line and len(line) >= 40:
                mech = line
    # Multi-line premise blocks: label line followed by indented bullets.
    block = first_match([
        r"(?:Structural Economic Premise|Economic Mechanism & Market Microstructure Premise|Structural Macro Driver & Theoretical Hypothesis|Structural Macro Trend Premise)[^\n]*:\*\*\s*\n((?:\s*\*[^\n]*\n?)+)",
        r"(?:Structural Economic Premise|Economic Mechanism & Market Microstructure Premise)[^\n]*:\*\*\s*([^\n]+)",
    ], text)
    if block:
        txt = clean(re.sub(r"\*\*|[*`$\\]", " ", block.group(1)))
        if txt and len(txt) >= 60 and txt.lower() not in PLACEHOLDERS:
            mech = txt[:2000]
    if mech and len(mech) >= 40:
        raw.mechanism = mech
    # Directional mandate in prose (when YAML header lacks it)
    if not raw.direction_raw:
        dm = grab([r"Directional Mandate:\*\*\s*`?([A-Za-z\- ]+)`?"])
        if dm:
            raw.direction_raw = dm
    if not raw.direction_raw:
        if re.search(r"\bLONG[ -]ONLY\b", text):
            raw.direction_raw = "LONG"
        elif re.search(r"\bSHORT[ -]ONLY\b", text):
            raw.direction_raw = "SHORT"
    raw.execution_raw = grab([
        r"Execution Mode:\*\*\s*`([^`]+)`",
        r"Order Execution Topology:\*\*\s*`([^`]+)`",
        r"Execution & Order Type:\*\*\s*([^\n]+)",
        r"Entry Execution:\*\*\s*`?\[?([a-z_ |]+)\]?`?",
    ])
    if not raw.execution_raw:
        if re.search(r"PASSIVE_LIMIT|passive limit order|resting limit order", text, re.I):
            raw.execution_raw = "passive_limit"
        elif re.search(r"entered at next bar open|Market Order at the open of the next|execution occurs strictly at `?open\[i \+ 1\]`?|orders enter on (?:the )?Market Open", text, re.I):
            raw.execution_raw = "market_next_open"
        elif re.search(r"pending_stop|stop order at", text, re.I):
            raw.execution_raw = "pending_stop"
    m = first_match([r"(?:Passive Limit )?Time-in-Force \(TIF\)[^:]*:\*\*\s*`?([0-9]+)\s*(?:[A-Z0-9]+\s*)?bars",
                     r"TIF[^:]*:\*\*\s*`?([0-9]+)\s*bars"], text)
    if m:
        raw.tif_bars = int(m.group(1))
    m = first_match([r"Holding Horizon Cap:\*\*\s*`?([0-9]+)\s*(?:daily\s*)?bars",
                     r"Holding Horizon:\*\*\s*`([0-9]+)\s*bars`",
                     r"Holding Horizon Cap:?\s*`?([0-9]+)\s*bars",
                     r"Holding Horizon / Expiry:\*\*\s*`?([0-9]+)\s*bars",
                     r"Time-Based Exit:[^\n]*within\s*([0-9]+)\s*bars",
                     r"([0-9]+)-bar \([^)]*\) intraday holding cap"], text)
    if m:
        raw.max_holding_bars = int(m.group(1))
    m = first_match([r"Max\s*([0-9]+)\s*trades/day", r"Maximum\s*([0-9]+)\s*trades per (?:day|session)",
                     r"Max\s*([0-9]+)\s*trade per day"], text)
    if m:
        raw.max_trades_per_day = int(m.group(1))
    m = first_match([r"Max\s*([0-9]+)\s*(?:consecutive\s*)?loss(?:es)?/day",
                     r"Max\s*([0-9]+)\s*loss per account per day"], text)
    if m:
        raw.max_losses_per_day = int(m.group(1))

    # --- stop / target (explicit numbers only) ---
    m = first_match([r"Stop Loss(?: Sizing)?:\s*(?:\*\*)?\s*`?\$?\s*([0-9.]+)\s*(?:\\times|\*|x)?\s*(?:\\text\{)?ATR",
                     r"Stop Loss =?\s*\$?\s*([0-9.]+)\s*(?:\\times\s*)?(?:\\text\{)?ATR",
                     r"Stop Buffer:\s*\$?\s*([0-9.]+)\s*(?:\\times\s*)?(?:\\text\{)?ATR",
                     r"ATR Stop Multiplier:\s*([0-9.]+)x",
                     r"stop_loss\":\s*\"([0-9.]+)\s*\*\s*ATR"], text)
    if m:
        v = float(m.group(1))
        # ATR period only when the source states it (ATR(14) / ATR_{14});
        # never default-fill a parameter the source did not declare.
        pm = re.search(r"ATR\}?[_(]\{?(\d+)\}?", text)
        period = int(pm.group(1)) if pm else None
        raw.stop_raw = {"mode": "atr_mult", "atr_period": period, "mult": v}
        raw.params.setdefault("sl_atr_mult", {"value": v, "grid": [v], "unit": "atr"})
    if not raw.stop_raw:
        m = first_match([r"Fixed Stop Loss:\s*`-?([0-9.]+)\s*index points`",
                         r"Initial Stop Loss =?\s*\$?\s*([0-9.]+)\s*(?:\\text\{\s*)?(?:index\s*)?points",
                         r"Stop Loss Specification:\*\*\s*`?([0-9.]+)\s*pts"], text)
        if m:
            raw.stop_raw = {"mode": "fixed_pts", "pts": float(m.group(1))}
    if not raw.stop_raw:
        m = first_match([r"Stop Loss:\*\*\s*Static\s*`([0-9.]+)%`"], text)
        if m:
            raw.stop_raw = {"mode": "level_offset", "pct": float(m.group(1))}
    if not raw.stop_raw:
        m = first_match([r"SL:\s*`?([^`|]+)`?", r"Stop Loss\):\*\*\s*Placed at\s*([^\n]+)",
                         r"Stop Buffer:\s*`?([^`|]+)`?"], text)
        if m and re.search(r"boundary|low|high|swing|extreme", m.group(1), re.I):
            raw.stop_raw = {"mode": "swing_extreme", "level": clean(m.group(1))[:120]}
    m = first_match([r"Target Risk(?::|-| )Reward(?: Ratio)?:\s*(?:\*\*)?\s*`?\$?\s*([0-9.]+)\s*(?:\\text\{)?R",
                     r"Take Profit =?\s*\$?\s*([0-9.]+)\s*(?:\\text\{\s*)?index points\}?\s*\$?\s*\(\$?([0-9.]+)",
                     r"Take Profit Architecture:\*\*\s*\$?\s*([0-9.]+)\s*(?:\\text\{)?R",
                     r"Primary Target:\*\*\s*1:([0-9.]+)",
                     r"Primary Target:\s*([0-9.]+)R",
                     r"RR\s*=\s*([0-9.]+):1",
                     r"TP:\s*([0-9.]+)R",
                     r"target_rr:\s*([0-9.]+)R"], text)
    if m:
        rr = float(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) else float(m.group(1))
        raw.target_raw = {"mode": "rr", "rr": rr}
        raw.params.setdefault("target_rr", {"value": rr, "grid": [rr], "unit": "R"})
    if not raw.target_raw:
        m = first_match([r"Take Profit Specification:\*\*\s*`?([0-9.]+)\s*pts\s*\(([0-9.]+)R"], text)
        if m:
            raw.target_raw = {"mode": "rr", "rr": float(m.group(2)),
                              "pts": float(m.group(1))}
            raw.params.setdefault("target_rr",
                                  {"value": float(m.group(2)), "grid": [float(m.group(2))], "unit": "R"})
    if not raw.target_raw:
        m = first_match([r"Fixed Target:\s*`\+?([0-9.]+)\s*index points`"], text)
        if m:
            raw.target_raw = {"mode": "fixed_pts", "pts": float(m.group(1))}
    if not raw.target_raw:
        m = first_match([r"Take Profit Architecture:\*\*\s*([^\n]+)",
                         r"Dynamic Exit:\*\*\s*([^\n]+)"], text)
        if m:
            raw.target_raw = {"mode": "time_exit", "exit_rule": clean(m.group(1))[:200]}
    # ATR period / indicator periods explicitly stated
    for name, pat, unit in [
        ("atr_period", r"ATR\((\d+)\)", "bars"),
        ("adx_period", r"ADX\((\d+)\)", "bars"),
        ("ema_fast", r"(\d+)-EMA\b", "bars"),
        ("donchian_period", r"(\d+)-day (?:high/low|channel)", "bars"),
        ("opening_range_bars", r"Opening Range Duration:\*\*\s*`?(\d+)\s*bars", "bars"),
    ]:
        m = first_match([pat], text)
        if m and name not in raw.params:
            v = int(m.group(1))
            raw.params[name] = {"value": v, "grid": [v], "unit": unit}
    # macro filter
    m = first_match([r"(SMA|EMA)\s*(\d+)", r"(\d+)-(?:day|bar)?\s*(?:SMA|EMA)"], text)
    if m and ("200" in m.group(0) or "macro" in text.lower()):
        try:
            period = int(m.group(2)) if m.lastindex >= 2 and m.group(2) else int(m.group(1))
            raw.filters["macro_trend"] = {"type": "ema" if "EMA" in m.group(0) else "sma",
                                          "tf": "D1", "period": period}
        except Exception:
            pass
    # native instrument mentions (§31.4)
    m = first_match([r"\b(NQ|ES|YM|GC|SI)\s+Futures\b", r"Futures\s+([A-Z]{2})\b"], text)
    if m:
        raw.native_instrument = m.group(1)
    # provenance: named authors / papers / channels (explicit mentions only)
    prov_pats = [
        (r"Academic Provenance:\*\*\s*([^\n]+)", "ssrn"),
        (r"Origin & Primary Source:\*\*\s*([^\n]+)", "mateo"),
        (r"Author / Channel:\*\*\s*([^\n]+)", "youtube"),
        (r"Origin\*\*:\s*([^\n]+)", "book"),
        (r"Formulated by\s+([^\n.]+)", "champion"),
        (r"adapted from\s+([^\n.,]+)", "champion"),
        (r"Source:\*\*\s*([^\n]+)", "owner_idea"),
        (r"based on\s+([A-Z][A-Za-z &']+\(\d{4}[^)]*\))", "ssrn"),
        (r"\(([^)]*(?:Staff Report|Journal|Review)[^)]*)\)", "ssrn"),
    ]
    for pat, typ in prov_pats:
        m = first_match([pat], text)
        if m:
            raw.provenance = {"type": typ, "ref": clean(m.group(1))[:300]}
            break
    # NOTE: author names embedded in strategy_id are identity, not provenance.
    # No fallback: an unlabelled "(Year)" mention is not a source reference.
    # verbatim claim: only quoted text explicitly labelled as a claim/quote
    m = first_match([r"(?:verbatim claim|quoted claim|claim):\s*\"([^\"]{20,})\""], text)
    if m:
        raw.provenance["verbatim_claim"] = clean(m.group(1))


def parse_md_file(path: Path, prior_status, rel):
    raw = Raw(prior_status, rel)
    try:
        data = path.read_bytes()
        raw.content_hash = sha256_bytes(data)
        text = data.decode("utf-8", errors="strict")
    except Exception as e:
        raw.parse_error = f"unreadable: {e}"
        return raw
    raw.body_excerpt = text
    y = parse_yaml_header(text)
    if y:
        raw.strategy_id = clean(y.get("strategy_id"))
        raw.family_id = clean(y.get("family_id"))
        raw.parent_id = clean(y.get("parent_id"))
        raw.predecessor_base_id = clean(y.get("predecessor_base_id"))
        raw.cluster_mode = clean(y.get("target_cluster_mode"))
        raw.symbol = clean(y.get("symbol"))
        raw.timeframe_raw = clean(y.get("timeframe"))
        raw.direction_raw = clean(y.get("direction"))
        raw.archetype = clean(y.get("archetype"))
        raw.source_engine = clean(y.get("engine"))
        raw.canonical_hash = clean(y.get("canonical_frozen_hash") or y.get("descriptor_hash"))
        if raw.cluster_mode:  # Sprint/Harvest variant dialect
            rr = clean(y.get("target_rr"))
            if rr:
                m = re.search(r"([0-9.]+)", rr)
                if m:
                    raw.variant_geometry["target_rr"] = float(m.group(1))
    if not raw.strategy_id:
        parse_prose_header(text, raw)
    if not raw.strategy_id:
        raw.strategy_id = path.stem
        raw.assumptions.append("strategy_id taken from filename (no header id in source)")
    # symbol/tf from dossier Stage 0 when header lacks them
    if not raw.symbol or not raw.timeframe_raw:
        m = first_match([r"Target Asset & Timeframe:\*\*\s*`([A-Z0-9]+),\s*([A-Z0-9]+)`"], text)
        if m:
            raw.symbol = raw.symbol or m.group(1)
            raw.timeframe_raw = raw.timeframe_raw or m.group(2)
    if not raw.symbol:
        m = first_match([r"Target Symbol & Asset Class:\*\*\s*`([A-Z0-9]+)`"], text)
        if m:
            raw.symbol = m.group(1)
    extract_blueprint(text, raw)
    if raw.cluster_mode:
        # variant geometry from its own calibration bullets
        m = first_match([r"Take Profit Specification:\*\*\s*`?([0-9.]+)\s*pts\s*\(([0-9.]+)R"], text)
        if m:
            raw.variant_geometry.update({"target_pts": float(m.group(1)),
                                         "target_rr": float(m.group(2))})
        m = first_match([r"Stop Loss Specification:\*\*\s*`?([0-9.]+)\s*pts"], text)
        if m:
            raw.variant_geometry["stop_pts"] = float(m.group(1))
        if raw.max_holding_bars:
            raw.variant_geometry["max_holding_bars"] = raw.max_holding_bars
        if raw.flat_raw:
            raw.variant_geometry["flat_raw"] = raw.flat_raw
    return raw


def parse_scorecard_dir(d: Path, prior_status, rel):
    raw = Raw(prior_status, rel)
    try:
        sc = json.loads((d / "scorecard.json").read_text())
    except Exception as e:
        raw.parse_error = f"scorecard.json unparseable: {e}"
        return raw
    raw.strategy_id = clean(sc.get("strategy_id")) or d.name
    raw.family_id = clean(sc.get("family_id"))
    raw.canonical_hash = clean(sc.get("descriptor_hash"))
    dossier = ""
    dp = d / "dossier.md"
    if dp.exists():
        dossier = dp.read_text(errors="ignore")
    raw.body_excerpt = dossier
    raw.content_hash = sha256_bytes((d / "scorecard.json").read_bytes())
    m = first_match([r"Target Asset & Timeframe:\*\*\s*`([A-Z0-9]+),\s*([A-Z0-9]+)`"], dossier)
    if m:
        raw.symbol, raw.timeframe_raw = m.group(1), m.group(2)
    extract_blueprint(dossier, raw)
    return raw


def parse_hyp_json(path: Path, prior_status, rel):
    raw = Raw(prior_status, rel)
    try:
        j = json.loads(path.read_text())
    except Exception as e:
        raw.parse_error = f"JSON unparseable: {e}"
        return raw
    raw.content_hash = sha256_bytes(path.read_bytes())
    raw.strategy_id = clean(j.get("hypothesis_id")) or path.stem
    raw.title = clean(j.get("title"))
    assets = j.get("target_assets") or []
    raw.symbol = clean(assets[0]) if assets else None
    raw.timeframe_raw = clean(j.get("primary_timeframe"))
    er = j.get("economic_rationale") or {}
    mech = clean(er.get("why_mispricing_exists"))
    if mech:
        raw.mechanism = mech
        if er.get("losing_counterparty"):
            raw.mechanism += f" Counterparty: {clean(er['losing_counterparty'])}"
    if j.get("source_video_id"):
        raw.provenance = {"type": "youtube",
                          "ref": f"video {j['source_video_id']} ({clean(j.get('source_url')) or ''})".strip()}
    if er.get("expected_holding_period_bars"):
        raw.max_holding_bars = int(er["expected_holding_period_bars"])
    rules = j.get("phase2_baseline_rules") or {}
    m = re.search(r"([0-9.]+)\s*\*\s*ATR\((\d+)\)", str(rules.get("stop_loss", "")))
    if m:
        raw.stop_raw = {"mode": "atr_mult", "atr_period": int(m.group(2)),
                        "mult": float(m.group(1))}
    raw.body_excerpt = json.dumps(j, indent=2)
    raw.assumptions.append("HYP_EVOL hypothesis JSON: entry_rule is prose, not a codeable trigger")
    return raw


def parse_disc_md(path: Path, prior_status, rel):
    raw = parse_md_file(path, prior_status, rel)
    text = raw.body_excerpt
    # DISC prose sections: mechanism = §2/§1 hypothesis text (first long para)
    m = first_match([r"##\s*(?:2\.|1\.)\s*(?:STRUCTURAL ECONOMIC PREMISE|ECONOMIC HYPOTHESIS[^\n]*)\n(.*?)(?=\n##\s|\Z)"], text, flags=re.I | re.S)
    if m:
        mech = clean(re.sub(r"[*#>-]", " ", m.group(1)))
        if mech and len(mech) >= 80:
            raw.mechanism = mech[:1500]
    if not raw.symbol:
        m = first_match([r"Target Asset:\*\*\s*([A-Z0-9]+)"], text)
        if m:
            raw.symbol = m.group(1)
    if not raw.timeframe_raw:
        m = first_match([r"(?:Base )?Timeframe:\*\*\s*`?([A-Z0-9]+)`?"], text)
        if m:
            raw.timeframe_raw = m.group(1)
    raw.assumptions.append("discretionary prose dossier: rules are narrative, no engine-registry evaluator")
    return raw


# --------------------------------------------------------------------------
# Timezone conversion (§31): explicit tz labels only.
# --------------------------------------------------------------------------
TZ_LABELS = {
    "EST": "America/New_York", "EDT": "America/New_York", "ET": "America/New_York",
    "NEW YORK": "America/New_York", "NY": "America/New_York",
    "CT": "America/Chicago", "CST": "America/Chicago", "CDT": "America/Chicago",
    "CHICAGO": "America/Chicago",
    "UTC": "UTC", "GMT": "UTC",
    "LONDON": "Europe/London",
    "TOKYO": "Asia/Tokyo",
    "MT5": "MT5_SERVER", "EET": "MT5_SERVER", "EEST": "MT5_SERVER",
}


def _shift_hhmm(hhmm, delta_h):
    h, m = map(int, hhmm.split(":"))
    h = (h + delta_h) % 24
    return f"{h:02d}:{m:02d}"


def parse_session_window(raw_str, assumptions):
    """Return {start,end,tz} or None. MT5 server times convert via ET+7.
    Prefers a pair of times carrying the SAME tz label (source strings often
    embed equivalents in other zones); falls back to first/last times."""
    if not raw_str:
        return None
    s = raw_str.upper()
    if "ALL SESSIONS" in s:
        assumptions.append("source declares 'All Sessions 24h'; encoded as full-day UTC window")
        return {"start": "00:00", "end": "23:59", "tz": "UTC"}
    labeled = re.findall(r"([0-9]{1,2}:[0-9]{2})\s*(MT5|EST|EDT|ET|UTC|GMT|CT|CST|CDT)\b", s)
    start = end = tz = None
    if labeled:
        # first label (in string order) that has >=2 times wins
        order = []
        for _, lab in labeled:
            if lab not in order:
                order.append(lab)
        for lab in order:
            ts = [t for t, l in labeled if l == lab]
            if len(ts) >= 2:
                start, end, tz = ts[0], ts[-1], TZ_LABELS[lab]
                break
    if start is None:
        times = re.findall(r"([0-9]{1,2}:[0-9]{2})", raw_str)
        if len(times) < 2:
            return None
        start, end = times[0], times[-1]
        for label, iana in TZ_LABELS.items():
            if re.search(rf"\b{label}\b", s):
                tz = iana
                break
        if tz is None:
            return None  # bare times: cannot assign a tz without inventing
    if tz == "MT5_SERVER":
        assumptions.append(f"session times were in MT5 server time; {BROKER_TZ_NOTE}")
        return {"start": _shift_hhmm(start, -7), "end": _shift_hhmm(end, -7),
                "tz": "America/New_York"}
    if tz == "America/New_York" and ("EST" in s or "EDT" in s):
        assumptions.append("source labelled session EST/EDT; stored as IANA America/New_York (DST-resolved per §31)")
    return {"start": start, "end": end, "tz": tz}


def parse_flat_time(raw_str, assumptions):
    if not raw_str:
        return None
    m = re.search(r"([0-9]{1,2}:[0-9]{2})", raw_str)
    if not m:
        return None
    s = raw_str.upper()
    for label, iana in TZ_LABELS.items():
        if re.search(rf"\b{label}\b", s):
            if iana == "MT5_SERVER":
                assumptions.append(f"flat time was in MT5 server time; {BROKER_TZ_NOTE}")
                return f"{_shift_hhmm(m.group(1), -7)} America/New_York"
            return f"{m.group(1)} {iana}"
    return None


def normalize_direction(d):
    if not d:
        return None
    d = d.upper().strip()
    if d in ("BUY", "LONG ONLY", "LONG"):
        return "LONG"
    if d in ("SELL", "SHORT ONLY", "SHORT"):
        return "SHORT"
    if d == "BOTH":
        return "BOTH"
    return None


def normalize_execution(e):
    if not e:
        return None
    e = e.lower()
    if "passive" in e or "limit" in e or "maker" in e:
        return "passive_limit"
    if "pending_stop" in e or "stop order" in e:
        return "pending_stop"
    if "market" in e:
        return "market_next_open"
    if "candle_close" in e or "candle close" in e:
        return "candle_close"
    return None


# --------------------------------------------------------------------------
# Candidate assembly
# --------------------------------------------------------------------------
def build_candidate(raw, merged_variants, dataset_stems, registered_at):
    """Returns (frontmatter OrderedDict, missing_fields list)."""
    assumptions = list(raw.assumptions)
    missing = []
    engine, how = map_engine(raw.strategy_id, raw.archetype, raw.source_engine)
    if engine is None:
        missing.append(f"engine: {how}")
    tf = raw.timeframe_raw.upper() if raw.timeframe_raw else None
    if tf not in TIMEFRAMES:
        missing.append(f"timeframe: source value {raw.timeframe_raw!r} is not a canonical timeframe")
        tf_out = raw.timeframe_raw
    else:
        tf_out = tf
    direction = normalize_direction(raw.direction_raw)
    if direction is None:
        missing.append("direction: not declared ex-ante in source")
    if raw.direction_raw and raw.direction_raw.upper() == "BUY":
        assumptions.append("direction BUY normalized to LONG")
    symbol = raw.symbol
    if not symbol:
        missing.append("symbol: not extractable")
    asset_class = SYMBOL_ASSET_CLASS.get(symbol or "")
    if symbol and not asset_class:
        missing.append(f"asset_class: no mapping for symbol {symbol!r}")
    if not raw.family_id:
        missing.append("family_id: absent in source")
    if not raw.mechanism:
        missing.append("edge_brief.mechanism: no economic premise text in source (templated/absent)")
    if not raw.provenance.get("ref"):
        missing.append("edge_brief.source_provenance: no source reference in source")
    if not raw.stop_raw:
        missing.append("rules.stop: no explicit stop specification in source")
    if not raw.target_raw:
        missing.append("rules.target: no explicit target specification in source")
    if not raw.max_holding_bars:
        missing.append("rules.max_holding_bars: not stated in source")
    session = parse_session_window(raw.session_raw, assumptions)
    overnight = bool(raw.session_raw and "overnight" in raw.session_raw.lower())
    if session is None:
        # §23.2 sessions block is REQUIRED for every timeframe; a daily-close
        # signal time is not a session window and is not converted into one.
        missing.append("sessions.window: no tz-labelled session window in source")
    flat = parse_flat_time(raw.flat_raw, assumptions)
    execution = normalize_execution(raw.execution_raw)
    if execution is None:
        missing.append("rules.entry_execution: not stated or not mappable in source")
    driver = map_driver(raw.strategy_id, raw.archetype, engine, raw.mechanism)
    if driver is None:
        missing.append("edge_brief.driver_class: no taxonomy evidence in source")

    # Sprint/Harvest geometry: variant files first, else base target as-is
    # is NOT copied into both tracks (that would invent a profile).
    # Per plan §40 (owner addendum 2026-11-28): a profile with no source geometry
    # gets its target_rr + risk fraction DERIVED from the Mateo geometry rules
    # (plan §29/§40: Sprint 0.50-0.70R canonical 0.533R; Harvest 2.5-3.0R midpoint
    # 2.75R) and quant_constants.yaml risk fractions (sprint 0.08 / harvest 0.05 of
    # trailing buffer). Derived values are flagged derived:true with provenance —
    # never silently invented. Edge-specific fields (stop, holding, flat time)
    # are NOT derived; they stay null and keep the file in manual review.
    DERIVED_GEOMETRY = {
        "SPRINT": {"target_rr": 0.533, "risk_pct_of_buffer": 8.0},
        "HARVEST": {"target_rr": 2.75, "risk_pct_of_buffer": 5.0},
    }
    sprint = {"target_rr": None, "stop": None, "max_holding_bars": None,
              "flat_time": None, "source": None, "derived": False}
    harvest = dict(sprint)
    for mode, prof in (("SPRINT", sprint), ("HARVEST", harvest)):
        v = merged_variants.get(mode)
        if v:
            g = v.variant_geometry
            prof["target_rr"] = g.get("target_rr")
            if g.get("stop_pts") is not None:
                prof["stop"] = {"mode": "fixed_pts", "pts": g["stop_pts"]}
            prof["max_holding_bars"] = g.get("max_holding_bars")
            prof["flat_time"] = parse_flat_time(g.get("flat_raw"), assumptions)
            prof["source"] = v.prior_paths[0]
        if prof["target_rr"] is None:
            d = DERIVED_GEOMETRY[mode]
            prof["target_rr"] = d["target_rr"]
            prof["risk_pct_of_buffer"] = d["risk_pct_of_buffer"]
            prof["derived"] = True
            prof["provenance"] = ("derived_from_constants: target_rr + risk_pct_of_buffer "
                                  "from Mateo geometry (plan §29/§40) and "
                                  "skills/_shared/quant_constants.yaml risk fractions; "
                                  "stop/holding/flat_time NOT derived (edge-specific)")
            assumptions.append(
                f"{mode.lower()} profile: no {mode.title()} geometry in source; "
                "target_rr/risk derived from Mateo constants and flagged derived:true "
                "(plan §40); stop/holding/flat_time remain null")

    # catalog id: only when a matching cleaned dataset file actually exists
    catalog_id = None
    if symbol and tf_out in TIMEFRAMES:
        for stem in sorted(dataset_stems):
            if stem.startswith(f"{symbol}_{tf_out}_"):
                catalog_id = stem
                break
    if catalog_id is None:
        assumptions.append("data.catalog_id: no matching cleaned dataset found; null until data catalog is built (plan §11)")

    native = raw.native_instrument
    lab_symbol = symbol
    if native and FUTURES_NATIVE.get(native) and symbol != FUTURES_NATIVE[native]:
        assumptions.append(f"native futures instrument {native} mapped to lab symbol {symbol} per §31.4")

    fm = OrderedDict()
    fm["schema_version"] = "6.0.0"
    fm["strategy_id"] = raw.strategy_id
    fm["family_id"] = raw.family_id
    fm["parent_id"] = raw.parent_id
    fm["status"] = "candidate"
    fm["title"] = raw.title or raw.strategy_id.replace("_", " ").title()
    fm["symbol"] = symbol
    fm["asset_class"] = asset_class
    fm["timeframe"] = tf_out
    fm["direction"] = direction
    fm["archetype"] = raw.archetype
    fm["engine"] = engine
    fm["sister_assets"] = raw.sister_assets
    fm["is_idiosyncratic"] = False
    fm["economic_premise"] = raw.mechanism
    fm["source"] = {
        "type": raw.provenance.get("type"),
        "ref": raw.provenance.get("ref"),
        "kb_id": None,
        "verbatim_claim": raw.provenance.get("verbatim_claim"),
    }
    fm["edge_brief"] = {
        "mechanism": raw.mechanism,
        "driver_class": driver,
        "driver_other_text": None,
        "source_provenance": {
            "type": raw.provenance.get("type"),
            "ref": raw.provenance.get("ref"),
            "verbatim_claim": raw.provenance.get("verbatim_claim"),
            "verbatim_claim_present": bool(raw.provenance.get("verbatim_claim")),
        },
        "expected_signature": None,
        "fixed_vs_tunable": {
            "fixed": ["anchor", "session", "direction"] if session else ["direction"],
            "tunable": sorted(raw.params.keys()),
        },
        "native_instrument": native,
        "lab_instrument": lab_symbol,
        "native_timeframe": tf_out,
    }
    if raw.mechanism and not raw.provenance.get("verbatim_claim"):
        assumptions.append("edge_brief: no verbatim source claim present in source; flagged, not paraphrased")
    assumptions.append("edge_brief.expected_signature: not stated in source; null (falsification conditions to be written at review)")
    fm["rules"] = {
        "anchor": None,
        "entry_trigger": None,
        "entry_execution": execution,
        "tif_bars": raw.tif_bars,
        "stop": raw.stop_raw,
        "target": raw.target_raw,
        "max_holding_bars": raw.max_holding_bars,
        "flat_time": flat,
        "max_trades_per_day": raw.max_trades_per_day,
        "max_losses_per_day": raw.max_losses_per_day,
    }
    if execution is None or raw.stop_raw is None:
        assumptions.append("rules.anchor/entry_trigger: not machine-extractable from prose blueprint; null")
    fm["parameters"] = {k: dict(v) for k, v in raw.params.items()}
    fm["filters"] = raw.filters
    fm["sessions"] = {
        "window": session,
        "rollover_blackout": {"start": "16:45", "end": "17:30", "tz": "America/New_York"},
        "warmup_bars": None,
        "overnight": overnight,
        "overnight_justification": None,
    }
    if overnight:
        assumptions.append("sessions.overnight=true from source wording; overnight_justification still required at review")
    fm["data"] = {
        "catalog_id": catalog_id,
        "lab_range": ["2022-01-01", "2025-12-31"],
        "holdout_epoch": "E1_2026",
    }
    assumptions.append("data.lab_range/holdout_epoch from quant_constants.yaml data_governance (vault CONSUMED; no QUALIFIED from E1 per §25)")
    fm["cost_model"] = {
        "firm_profile": "generic_cfd_v1",
        "spread": {"source": "per_bar", "percentile": 75},
        "commission_pct": 0.006,
        "swap": {"enabled": True, "triple_wednesday": True},
        "slippage": {"gap_through_stop": True, "latency_ms": 250},
    }
    assumptions.append("cost_model: canonical §23.2 defaults (per-bar P75 spread, swap on); per-strategy source friction text not machine-extractable")
    fm["mateo"] = {
        "conformant": False,
        "mode": None,
        "anchors_physical": None,
        "post_discovery_window": None,
        "orb_exception": None,
        "maker_tif": bool(raw.tif_bars) if raw.tif_bars else None,
        "mfe_target_r": None,
        "sizing_basis": None,
        "risk_pct_of_buffer": None,
        "cluster": None,
        "payout_sim": None,
    }
    assumptions.append("mateo: conformance not asserted (checklist not machine-verifiable from source); conformant=false. Prop rules do not gate per-strategy validation (§33)")
    fm["sprint"] = sprint
    fm["harvest"] = harvest
    # descriptor hash: source canonical hash if present, else hash of this spec
    desc_hash = raw.canonical_hash
    fm["trial"] = {
        "descriptor_hash": (f"sha256:{desc_hash}" if desc_hash and not str(desc_hash).startswith("sha256:")
                            else desc_hash),
        "family_k_at_registration": None,
        "k_uncertainty": "lower_bound",
        "registered_at": registered_at,
        "registered_by": "migrate_candidates.py (Phase 0 conversion)",
        "code_commit": None,
        "data_checksum": None,
        "seed": 20261027,
    }
    assumptions.append("trial.family_k_at_registration: historical K not recoverable from dossiers; null with k_uncertainty=lower_bound (§25)")
    fm["assumptions"] = assumptions
    prior_paths = list(raw.prior_paths)
    for v in merged_variants.values():
        prior_paths.extend(v.prior_paths)
    fm["legacy"] = {
        "prior_status": raw.prior_status,
        "prior_path": prior_paths[0] if prior_paths else None,
        "prior_paths": prior_paths,
        "prior_verdict_trusted": False,
        "conversion": "scripted" if not missing else "manual_review",
    }
    if missing:
        fm["missing_fields"] = missing
    # strip any accidental result keys (defense in depth)
    def scrub(obj):
        if isinstance(obj, dict):
            return {k: scrub(v) for k, v in obj.items() if k not in RESULT_KEYS}
        if isinstance(obj, list):
            return [scrub(x) for x in obj]
        return obj
    fm = scrub(fm)
    if fm["trial"]["descriptor_hash"] is None:
        canon = json.dumps(fm, sort_keys=True, default=str)
        fm["trial"]["descriptor_hash"] = "sha256:" + sha256_bytes(canon.encode())
        fm["assumptions"].append("trial.descriptor_hash computed over canonicalized frontmatter (no source hash present)")
    return fm, missing


def render_body(fm, raw):
    mech = fm.get("economic_premise") or "_Not extractable from source — see MISSING_FIELDS / manual review._"
    rules_lines = []
    r = fm.get("rules") or {}
    for k in ("entry_execution", "tif_bars", "stop", "target", "max_holding_bars",
              "flat_time", "max_trades_per_day", "max_losses_per_day"):
        rules_lines.append(f"- **{k}:** `{r.get(k)}`")
    src = fm.get("source") or {}
    verb = src.get("verbatim_claim") or "_No verbatim claim present in source._"
    assum = "\n".join(f"- {a}" for a in fm.get("assumptions", [])) or "- none"
    links = "\n".join(f"- `{p}`" for p in (fm.get("legacy") or {}).get("prior_paths", []))
    missing_block = ""
    if fm.get("missing_fields"):
        missing_block = ("\n## MISSING_FIELDS (manual review)\n\n"
                         + "\n".join(f"- {m}" for m in fm["missing_fields"]) + "\n")
    return f"""## 1. Economic hypothesis

{mech}

## 2. Rules (narrative mirror of frontmatter — frontmatter wins on conflict)

{chr(10).join(rules_lines)}

## 3. Source (verbatim)

- **Type:** {src.get('type')}
- **Ref:** {src.get('ref')}
- **Verbatim claim:** {verb}

## 4. Assumptions & open questions

{assum}
{missing_block}
## 5. Links

Prior dossier path(s) (archived evidence, verdict NOT trusted):

{links}
"""


def dump_candidate(path: Path, fm, raw):
    fm_yaml = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True, width=120)
    path.write_text(f"---\n{fm_yaml}---\n\n{render_body(fm, raw)}")


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="/home/hatch/workspace/quant-lab-import/unzipped/Quant Lab Upgraded/strategies")
    ap.add_argument("--lab-root", default="/home/hatch/workspace/quant-lab-import/unzipped/Quant Lab Upgraded")
    ap.add_argument("--out", default="/home/hatch/workspace/quant-lab-import/candidate-staging")
    args = ap.parse_args()
    src = Path(args.source)
    out = Path(args.out)
    cand_dir = out / "strategies" / "candidate"
    manual_dir = cand_dir / "_manual_review"
    quar_dir = cand_dir / "_quarantine"
    for d in (cand_dir, manual_dir, quar_dir):
        d.mkdir(parents=True, exist_ok=True)
    registered_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    dataset_stems = set()
    cleaned = Path(args.lab_root) / "data" / "cleaned"
    if cleaned.exists():
        dataset_stems = {p.stem for p in cleaned.iterdir() if p.is_file()}

    raws = []
    counts = Counter()
    # validated / prop_farm / archive: single .md dossiers
    for folder in ("validated", "prop_farm", "archive"):
        for p in sorted((src / folder).glob("*.md")):
            if p.name == "README.md":
                continue
            counts[folder] += 1
            raws.append(parse_md_file(p, folder, f"strategies/{folder}/{p.name}"))
    # retired: root .md + dossier dirs
    for p in sorted((src / "retired").glob("*.md")):
        if p.name == "README.md":
            continue
        counts["retired"] += 1
        raws.append(parse_md_file(p, "retired", f"strategies/retired/{p.name}"))
    for d in sorted((src / "retired").iterdir()):
        if d.is_dir():
            counts["retired"] += 1
            raws.append(parse_scorecard_dir(d, "retired", f"strategies/retired/{d.name}/"))
    # rejected: root .md + 158 dirs
    for p in sorted((src / "rejected").glob("*.md")):
        if p.name == "README.md":
            continue
        counts["rejected"] += 1
        raws.append(parse_md_file(p, "rejected", f"strategies/rejected/{p.name}"))
    for d in sorted((src / "rejected").iterdir()):
        if d.is_dir():
            counts["rejected"] += 1
            raws.append(parse_scorecard_dir(d, "rejected", f"strategies/rejected/{d.name}/"))
    # discretionary: DISC prose + HYP_EVOL JSON
    for p in sorted((src / "discretionary").glob("*.md")):
        counts["discretionary"] += 1
        raws.append(parse_disc_md(p, "discretionary", f"strategies/discretionary/{p.name}"))
    for p in sorted((src / "discretionary").glob("*.json")):
        counts["discretionary"] += 1
        raws.append(parse_hyp_json(p, "discretionary", f"strategies/discretionary/{p.name}"))

    quarantine = []
    ok = []
    for r in raws:
        if r.parse_error:
            quarantine.append({"id": r.strategy_id or "UNKNOWN", "path": r.prior_paths[0],
                               "reason": r.parse_error})
        else:
            ok.append(r)

    # --- dedupe ---
    collapses = []
    # 1) Sprint/Harvest variants -> base
    variants_by_base = {}
    bases = []
    by_id = {r.strategy_id: r for r in ok}
    for r in ok:
        if r.cluster_mode in ("SPRINT", "HARVEST") and r.predecessor_base_id:
            variants_by_base.setdefault(r.predecessor_base_id, {})[r.cluster_mode] = r
            collapses.append({"type": "variant_to_base", "variant": r.strategy_id,
                              "base": r.predecessor_base_id, "mode": r.cluster_mode})
        else:
            bases.append(r)
    # orphan variants whose base is missing become standalone bases
    for base_id, vmap in list(variants_by_base.items()):
        if base_id not in by_id:
            for r in vmap.values():
                bases.append(r)
                collapses.append({"type": "orphan_variant_standalone", "variant": r.strategy_id,
                                  "base": base_id})
            del variants_by_base[base_id]
    # 2) canonical-hash / byte-identical / param-vector twins
    seen = {}
    unique = []
    for r in bases:
        keys = []
        if r.canonical_hash:
            keys.append(("hash", r.canonical_hash))
        if r.content_hash:
            keys.append(("bytes", r.content_hash))
        eng, _ = map_engine(r.strategy_id, r.archetype, r.source_engine)
        pv = tuple(sorted((k, v["value"]) for k, v in r.params.items()))
        if r.symbol and r.timeframe_raw and eng and pv:
            keys.append(("paramvec", (r.symbol, r.timeframe_raw.upper(), eng, pv)))
        hit = None
        for k in keys:
            if k in seen:
                hit = seen[k]
                break
        if hit is not None:
            hit.prior_paths.extend(r.prior_paths)
            collapses.append({"type": "twin_merge", "kept": hit.strategy_id,
                              "merged": r.strategy_id, "paths": r.prior_paths})
            # variants pointing at the merged twin follow it
            if r.strategy_id in variants_by_base:
                variants_by_base.setdefault(hit.strategy_id, {}).update(
                    variants_by_base.pop(r.strategy_id))
        else:
            unique.append(r)
            for k in keys:
                seen[k] = r

    converted, manual = [], []
    for r in unique:
        fm, missing = build_candidate(r, variants_by_base.get(r.strategy_id, {}),
                                      dataset_stems, registered_at)
        sid = r.strategy_id
        if missing:
            dump_candidate(manual_dir / f"{sid}.md", fm, r)
            manual.append({"id": sid, "prior_status": r.prior_status,
                           "missing": missing, "paths": fm["legacy"]["prior_paths"]})
        else:
            dump_candidate(cand_dir / f"{sid}.md", fm, r)
            converted.append({"id": sid, "prior_status": r.prior_status,
                              "paths": fm["legacy"]["prior_paths"]})
    for q in quarantine:
        (quar_dir / f"{q['id']}.md").write_text(
            f"# Quarantined during Phase 0 conversion\n\n- Source: `{q['path']}`\n- Reason: {q['reason']}\n")

    missing_counter = Counter()
    for m in manual:
        for f in m["missing"]:
            missing_counter[f.split(":")[0]] += 1
    report = {
        "generated_at": registered_at,
        "source": str(src),
        "source_counts_by_folder": dict(counts),
        "source_strategy_records": sum(counts.values()),
        "unique_strategies": len(unique),
        "converted_scripted": len(converted),
        "manual_review": len(manual),
        "quarantine": len(quarantine),
        "scripted_pct_of_unique": round(100.0 * len(converted) / max(len(unique), 1), 1),
        "dedupe_collapses": collapses,
        "converted": converted,
        "manual_review_list": manual,
        "quarantine_list": quarantine,
        "top_missing_fields": missing_counter.most_common(),
    }
    (out / "conversion_report.json").write_text(json.dumps(report, indent=2))
    md = [f"# Phase 0 conversion report — {registered_at}", "",
          f"- Source records by folder: {dict(counts)} (total {sum(counts.values())})",
          f"- Unique strategies after dedupe: **{len(unique)}**",
          f"- Scripted conversion: **{len(converted)}** ({report['scripted_pct_of_unique']}%)",
          f"- Manual review: **{len(manual)}**",
          f"- Quarantine: **{len(quarantine)}**",
          f"- Dedupe collapses: {len(collapses)}", "",
          "## Top missing-field reasons", ""]
    md += [f"- `{k}`: {v}" for k, v in missing_counter.most_common()]
    md += ["", "## Dedupe collapses", ""]
    md += [f"- {c['type']}: {c.get('variant') or c.get('merged')} -> {c.get('base') or c.get('kept')}"
           for c in collapses]
    md += ["", "## Manual-review queue (id — missing)", ""]
    md += [f"- `{m['id']}` ({m['prior_status']}): {'; '.join(m['missing'])}" for m in manual]
    md += ["", "## Converted (scripted)", ""]
    md += [f"- `{c['id']}` ({c['prior_status']})" for c in converted]
    if quarantine:
        md += ["", "## Quarantine", ""] + [f"- `{q['id']}`: {q['reason']}" for q in quarantine]
    (out / "conversion_report.md").write_text("\n".join(md) + "\n")
    print(json.dumps({k: report[k] for k in
                      ("source_counts_by_folder", "unique_strategies", "converted_scripted",
                       "manual_review", "quarantine", "scripted_pct_of_unique")}, indent=2))
    print("top missing:", missing_counter.most_common(8))
    return 0


if __name__ == "__main__":
    sys.exit(main())
