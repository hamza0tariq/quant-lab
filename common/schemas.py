"""
common.schemas
Strict Contract-First Pydantic Schemas for Upgraded Quant Lab.
Defines all inter-module payloads to guarantee zero-hallucination,
decoupled data flow between Intake, AI Engine, Quant Core, MT5, and Agent.
"""

from typing import List, Dict, Optional, Any, Literal
from datetime import datetime
from pydantic import BaseModel, Field


# =====================================================================
# 1. Intake Module Schemas
# =====================================================================

class RawMediaItem(BaseModel):
    """Raw media item ingested from YouTube, SSRN, or PDF."""
    source_type: Literal["youtube_video", "youtube_short", "ssrn_paper", "pdf_upload", "raw_idea"]
    item_id: str = Field(description="Unique identifier (Video ID, DOI, or hash)")
    title: str
    channel_or_author: Optional[str] = None
    url: Optional[str] = None
    raw_text: str = Field(description="Full extracted transcript or text content")
    ingested_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ResearchDossier(BaseModel):
    """Structured research dossier stored in knowledgebase/."""
    dossier_id: str
    source_item: RawMediaItem
    executive_summary: str
    economic_rationale: str
    identified_market_mechanics: List[str]
    target_assets: List[str]
    target_timeframes: List[str]
    created_at: datetime = Field(default_factory=datetime.utcnow)


# =====================================================================
# 2. AI Engine Schemas (Protocol v4.0 Parsimonious Rule System)
# =====================================================================

class StrategyRules(BaseModel):
    """Protocol v4.0 Rule Parsimony: Structured rules (typically 3-5 rules, no indicator soup)."""
    macro_regime_gate: Optional[str] = Field(default=None, description="Macro binary filter (e.g. Session window, 200 EMA)")
    structural_level: Optional[str] = Field(default=None, description="Structural anchor (e.g. Session High/Low, VWAP discount band, Donchian level)")
    execution_trigger: str = Field(description="Microstructural trigger (e.g. Range sweep rejection, Volume surge close)")
    optional_filter: Optional[str] = Field(default=None, description="Secondary filter if regime dictates (e.g. ADX > 20, ATR ratio > 1.2)")
    exit_architecture: str = Field(description="Disciplined exit (e.g. 1.5x ATR target, time stop, trailing stop)")
    custom_rules: List[str] = Field(default_factory=list, description="Any additional structural conditions (max 1-2)")


class StrategyDescriptor(BaseModel):
    """Standardized Strategy Descriptor contract flowing between AI Engine and Quant Core."""
    strategy_id: str = Field(description="Unique ID e.g. STRAT-42")
    strategy_name: str
    archetype: Literal["breakout_range", "session_sweep", "trend_following", "mean_reversion", "macro_carry", "squeeze_breakout", "calendar_anomaly"]
    primary_asset: str
    timeframe: Literal["M5", "M15", "M30", "H1", "H4", "D1"]
    lookback_years: Optional[int] = Field(default=4, description="Historical horizon (10, 15, 20 for D1)")
    sister_assets: List[str] = Field(default_factory=list)
    rules: StrategyRules
    source_reference: Optional[str] = None
    parameter_grid: Dict[str, List[Any]] = Field(default_factory=dict)
    extracted_at: datetime = Field(default_factory=datetime.utcnow)


# =====================================================================
# 3. Quant Core & Validation Schemas
# =====================================================================

class BaselineResult(BaseModel):
    """Phase 2: Raw 0-Indicator Baseline test result."""
    strategy_id: str
    passed_baseline: bool
    expected_value_per_trade: float
    total_trades: int
    win_rate: float
    profit_factor: float
    rejection_reason: Optional[str] = None
    evaluated_at: datetime = Field(default_factory=datetime.utcnow)


class FoldResult(BaseModel):
    """Metrics for an individual Walk-Forward fold."""
    fold_index: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    in_sample_sharpe: float
    out_of_sample_sharpe: float
    out_of_sample_profit_factor: float
    out_of_sample_trades: int
    is_profitable: bool


class ValidationResult(BaseModel):
    """Phase 3: Adaptive Tier-1 Walk-Forward & Robustness result."""
    strategy_id: str
    topology_used: Literal["rolling_wfo", "expanding_wfo", "d1_multi_decade", "universe_basket"]
    passed_tier1: bool
    walk_forward_efficiency: float = Field(description="WFE = OOS Return / IS Return (Hurdle >= 0.50)")
    profitable_folds_pct: float = Field(description="Percentage of profitable folds (Hurdle >= 75%)")
    student_t_statistic: float = Field(description="t-stat of mean trade (Hurdle >= 2.0)")
    total_out_of_sample_trades: int
    out_of_sample_profit_factor: float
    average_trade_net: float
    friction_margin_ratio: float = Field(description="Avg Trade / Friction (Hurdle >= 2.0x)")
    plateau_stability_score: float = Field(description="Score between 0.0 and 1.0 indicating broad plateau")
    fold_details: List[FoldResult] = Field(default_factory=list)
    autopsy_summary: Optional[str] = None
    certified_at: datetime = Field(default_factory=datetime.utcnow)


# =====================================================================
# 4. Headless MT5 Parity Schemas
# =====================================================================

class MT5ParityResult(BaseModel):
    """Phase 9: Headless MT5 real-tick Strategy Tester parity audit."""
    strategy_id: str
    expert_name: str
    tested_symbol: str
    timeframe: str
    real_tick_model: bool
    python_total_trades: int
    mt5_total_trades: int
    trade_count_difference: int
    python_profit_factor: float
    mt5_profit_factor: float
    correlation_coefficient: float = Field(description="Daily equity curve correlation (Hurdle >= 0.98)")
    passed_parity: bool
    rejection_details: Optional[str] = None
    tested_at: datetime = Field(default_factory=datetime.utcnow)


# =====================================================================
# 5. Telegram & Notification Schemas
# =====================================================================

class TelegramNotification(BaseModel):
    """Payload dispatched to Telegram Bot."""
    event_type: Literal["tier1_qualified", "incident_error", "daily_heartbeat", "intake_notice"]
    title: str
    message_text: str
    strategy_id: Optional[str] = None
    metrics_summary: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
