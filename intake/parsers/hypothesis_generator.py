"""
Evolution Module - Candidate Hypothesis Generator
Part of Master Quant Lab Protocol v3.0 Autonomous Evolution Engine.

Transforms extracted trading notes into Protocol v3.0 compliant candidate hypothesis 
cards formatted for immediate ingestion into Phase 2 baseline testing.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional


class HypothesisGenerator:
    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = output_dir or Path(__file__).parent.parent / "knowledge_base" / "candidate_hypotheses"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_hypothesis(self, video_metadata: Dict[str, Any], analysis: Dict[str, Any]) -> Optional[Path]:
        """Create a candidate hypothesis card if the transcript contains actionable quant edges."""
        mechs = analysis.get("detected_mechanisms", [])
        if not mechs and not analysis.get("detected_sessions", []):
            # Not enough structural information to formulate a testable hypothesis
            return None
            
        video_id = video_metadata.get("video_id", "unknown")
        title = video_metadata.get("title", f"Hypothesis_{video_id}")
        assets = analysis.get("detected_assets", []) or ["XAUUSD", "US30", "NAS100"]
        timeframes = analysis.get("detected_timeframes", []) or ["H1"]
        sessions = analysis.get("detected_sessions", []) or ["London / NY"]
        
        primary_asset = assets[0]
        primary_tf = timeframes[0]
        primary_mech = mechs[0] if mechs else "STRUCTURAL_ANOMALY"
        mech_tag = primary_mech.split("/")[0].strip().replace(" ", "_").upper()
        
        hypothesis_id = f"HYP_EVOL_{primary_asset}_{primary_tf}_{mech_tag}_{video_id[:6]}"
        
        card = {
            "hypothesis_id": hypothesis_id,
            "title": f"{primary_asset} {primary_tf} {primary_mech} - Derived from {title}",
            "source_video_id": video_id,
            "source_url": video_metadata.get("url", ""),
            "author_channel": video_metadata.get("channel", "Unknown"),
            "target_assets": assets,
            "primary_timeframe": primary_tf,
            "target_sessions": sessions,
            "economic_rationale": {
                "why_mispricing_exists": f"Exploits {primary_mech} occurring around {', '.join(sessions)} driven by retail stop clusters and institutional liquidity replenishment.",
                "losing_counterparty": "Breakout chasers trapped before session trend continuation or mean reversion.",
                "expected_holding_period_bars": 12
            },
            "phase2_baseline_rules": {
                "entry_rule": f"Trigger trade when price sweeps session extreme or expands during {sessions[0]} with 0 indicators.",
                "stop_loss": "1.5 * ATR(14)",
                "take_profit": "2.0 * ATR(14)",
                "time_stop_bars": 16
            },
            "phase4_regime_filters": {
                "efficiency_ratio_min": 0.10,
                "atr_expansion_multiplier": 1.05
            },
            "protocol_v3_status": "READY_FOR_PHASE2_BASELINE_TESTING"
        }
        
        output_path = self.output_dir / f"{hypothesis_id}.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(card, f, indent=2)
            
        return output_path
