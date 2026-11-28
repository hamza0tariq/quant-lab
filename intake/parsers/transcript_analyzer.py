"""
Evolution Module - Transcript Analyzer & Entity Extractor
Part of Master Quant Lab Protocol v3.0 Autonomous Evolution Engine.

Analyzes raw text transcripts to detect quantitative trading concepts, market anomalies,
asset classes, execution rules, and risk mechanics.
"""

import re
import json
from typing import Dict, List, Any, Set


class TranscriptAnalyzer:
    def __init__(self):
        # Known Quant Entities Dictionary
        self.asset_patterns = {
            "XAUUSD": [r"\bgold\b", r"\bxauusd\b", r"\bxau\b"],
            "US30": [r"\bus30\b", r"\bdow\b", r"\bdow jones\b", r"\bdji\b"],
            "NAS100": [r"\bnas100\b", r"\bnasdaq\b", r"\bqqq\b", r"\bus100\b", r"\btech\b"],
            "SPX500": [r"\bspx\b", r"\bs&p\b", r"\bspy\b", r"\bus500\b"],
            "USDJPY": [r"\busdjpy\b", r"\byen\b", r"\buj\b"],
            "GBPJPY": [r"\bgbpjpy\b", r"\bguppy\b", r"\bgj\b"],
            "EURUSD": [r"\beurusd\b", r"\beuro\b", r"\beu\b"],
            "USDCAD": [r"\busdcad\b", r"\bloonie\b", r"\buc\b"],
            "BTCUSD": [r"\bbtc\b", r"\bbitcoin\b", r"\bbtcusd\b"],
            "OIL": [r"\bcrude\b", r"\boil\b", r"\bwti\b", r"\bbrent\b"]
        }
        
        self.timeframe_patterns = {
            "M1": [r"\b1\s*min\b", r"\b1\s*minute\b", r"\bm1\b"],
            "M5": [r"\b5\s*min\b", r"\b5\s*minute\b", r"\bm5\b"],
            "M15": [r"\b15\s*min\b", r"\b15\s*minute\b", r"\bm15\b"],
            "H1": [r"\b1\s*hour\b", r"\b60\s*min\b", r"\bh1\b", r"\bhourly\b"],
            "H4": [r"\b4\s*hour\b", r"\bh4\b"],
            "D1": [r"\bdaily\b", r"\b1\s*day\b", r"\bd1\b"]
        }
        
        self.session_patterns = {
            "Asian / Tokyo": [r"\basian\b", r"\btokyo\b", r"\basia session\b", r"\btokyo fix\b"],
            "Frankfurt / European Pre-Market": [r"\bfrankfurt\b", r"\beuropean open\b", r"\beu open\b"],
            "London Open": [r"\blondon\b", r"\blondon open\b", r"\blondon breakout\b"],
            "New York Open / US Session": [r"\bnew york\b", r"\bny open\b", r"\bus open\b", r"\bwall street\b", r"\b9:30\b"],
            "Turn of Month / Macro Fix": [r"\bturn of month\b", r"\btom\b", r"\bmonth end\b", r"\brebalancing\b", r"\b4pm fix\b"]
        }
        
        self.mechanism_patterns = {
            "Liquidity Sweep / Judas Swing": [r"\bsweep\b", r"\bliquidity sweep\b", r"\bjudas\b", r"\bstop hunt\b", r"\bfakeout\b", r"\btrapped\b"],
            "Momentum Expansion": [r"\bmomentum\b", r"\bexpansion\b", r"\bbreakout\b", r"\bimpulse\b", r"\btrend following\b", r"\bdisplacement\b"],
            "Mean Reversion / Extreme Fade": [r"\bmean reversion\b", r"\bfade\b", r"\boverbought\b", r"\boversold\b", r"\bextreme\b", r"\bpullback\b"],
            "Order Flow / Imbalance": [r"\border flow\b", r"\bfootprint\b", r"\bimbalance\b", r"\bfvg\b", r"\bfair value gap\b", r"\bvolume profile\b", r"\bvwap\b"],
            "Volatility Squeeze / Regime Gating": [r"\bsqueeze\b", r"\bcompression\b", r"\batr\b", r"\bvolatility filter\b", r"\befficiency ratio\b", r"\bregime\b"]
        }

    def clean_text(self, text: str) -> str:
        """Sanitize and clean raw transcript text."""
        if not text:
            return ""
        # Remove timestamps like [00:12] or (04:15)
        cleaned = re.sub(r"\[\d+:\d+(?::\d+)?\]|\(\d+:\d+(?::\d+)?\)", " ", text)
        # Remove music tags like [Music] or [Applause]
        cleaned = re.sub(r"\[.*?\]|\(.*?\)", " ", cleaned)
        # Remove excessive whitespace
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def analyze(self, raw_text: str) -> Dict[str, Any]:
        """Perform comprehensive quantitative entity extraction on transcript."""
        cleaned = self.clean_text(raw_text)
        lower_text = cleaned.lower()
        
        detected_assets = set()
        for asset, patterns in self.asset_patterns.items():
            for p in patterns:
                if re.search(p, lower_text):
                    detected_assets.add(asset)
                    break
                    
        detected_timeframes = set()
        for tf, patterns in self.timeframe_patterns.items():
            for p in patterns:
                if re.search(p, lower_text):
                    detected_timeframes.add(tf)
                    break
                    
        detected_sessions = set()
        for sess, patterns in self.session_patterns.items():
            for p in patterns:
                if re.search(p, lower_text):
                    detected_sessions.add(sess)
                    break
                    
        detected_mechanisms = set()
        for mech, patterns in self.mechanism_patterns.items():
            for p in patterns:
                if re.search(p, lower_text):
                    detected_mechanisms.add(mech)
                    break

        # Extract numerical mentions (R:R ratios, win rates, stop loss pips/ATR)
        rr_matches = re.findall(r"\b(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)\b", lower_text)
        pct_matches = re.findall(r"\b(\d+(?:\.\d+)?)\s*%", lower_text)
        
        return {
            "cleaned_text": cleaned,
            "detected_assets": sorted(list(detected_assets)),
            "detected_timeframes": sorted(list(detected_timeframes)),
            "detected_sessions": sorted(list(detected_sessions)),
            "detected_mechanisms": sorted(list(detected_mechanisms)),
            "extracted_rr_ratios": [f"{m[0]}:{m[1]}" for m in rr_matches[:5]],
            "extracted_percentages": [f"{p}%" for p in pct_matches[:8]],
            "raw_word_count": len(cleaned.split()),
        }
