"""
Evolution Module - Quantitative Notes Builder
Part of Master Quant Lab Protocol v3.0 Autonomous Evolution Engine.

Transforms extracted trading insights, concepts, and video transcripts into 
structured, actionable quantitative research notes and formula cheat-sheets.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime


class NotesBuilder:
    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = output_dir or Path(__file__).parent.parent / "knowledge_base" / "notes"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_markdown_note(self, video_metadata: Dict[str, Any], analysis: Dict[str, Any]) -> Path:
        """Create a structured, high-value Markdown note from extracted video data."""
        video_id = video_metadata.get("video_id", "unknown")
        title = video_metadata.get("title", f"Video_{video_id}")
        channel = video_metadata.get("channel", "Quantitative Research")
        url = video_metadata.get("url", f"https://www.youtube.com/watch?v={video_id}")
        is_short = video_metadata.get("is_short", False)
        
        assets_str = ", ".join(analysis.get("detected_assets", [])) or "Multi-Asset General"
        timeframes_str = ", ".join(analysis.get("detected_timeframes", [])) or "H1 / Intraday"
        sessions_str = ", ".join(analysis.get("detected_sessions", [])) or "Unspecified Session"
        mechanisms_str = ", ".join(analysis.get("detected_mechanisms", [])) or "Structural Edge"
        
        safe_title = "".join([c if c.isalnum() or c in (" ", "_", "-") else "" for c in title]).strip()
        safe_title = safe_title.replace(" ", "_")[:50]
        file_name = f"{video_id}_{safe_title}.md"
        output_file = self.output_dir / file_name

        md_content = f"""# Quant Knowledge Dossier: {title}

| Metric | Value |
| :--- | :--- |
| **Source Type** | {"YouTube Short / Reel" if is_short else "YouTube Full Video / Lecture"} |
| **Channel / Creator** | `{channel}` |
| **Video URL** | [Watch Video]({url}) |
| **Analyzed Date** | `{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}` |
| **Primary Assets** | `{assets_str}` |
| **Timeframes** | `{timeframes_str}` |
| **Key Sessions** | `{sessions_str}` |
| **Core Mechanisms** | `{mechanisms_str}` |

---

## 1. Executive Summary & Core Insight
> **Key Takeaway:** {self._summarize_core_points(analysis)}

---

## 2. Structural Market Mechanics Identified

### A. Economic Hypothesis & Market Imbalance
* **Anomaly Type:** {mechanisms_str}
* **Market Session Alignment:** {sessions_str}
* **Theoretical Driver:** Institutional order routing, session liquidity hand-offs, or structural mean-reversion at session extremes.

### B. Identified Parameters & Numerical Clues
* **Extracted R:R Ratios:** {', '.join(analysis.get('extracted_rr_ratios', [])) or 'None explicitly stated (Default 1:1.5)'}
* **Extracted Percentages / Win Rates:** {', '.join(analysis.get('extracted_percentages', [])) or 'None explicitly stated'}
* **Applicable Timeframes:** {timeframes_str}

---

## 3. Protocol v3.0 Quantitative Implementation Roadmap

### Phase 2: Raw 0-Indicator Baseline Test Formulation
* **Baseline Trigger:** Test raw price action during **{sessions_str}** without indicators.
* **Stop Loss / Target:** Initial ATR multiple SL 1.5x / TP 2.0x.
* **Filter Law:** Reject immediately if 0-indicator baseline has negative expectancy.

### Phase 4: Regime Gating Requirement
* Filter trades using **Kaufman Efficiency Ratio (ER)** and **ATR Volatility Expansion** to eliminate dead volume chop.

---

## 4. Full Extracted & Cleaned Transcript
```text
{analysis.get('cleaned_text', '')[:4000]}
{"...(Content truncated for brevity)..." if len(analysis.get('cleaned_text', '')) > 4000 else ""}
```

---
*Generated autonomously by Master Quant Lab Protocol v3.0 Evolution Engine.*
"""
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(md_content)
            
        return output_file

    def _summarize_core_points(self, analysis: Dict[str, Any]) -> str:
        """Create a quick 1-2 sentence core takeaway based on extracted entities."""
        mechs = analysis.get("detected_mechanisms", [])
        assets = analysis.get("detected_assets", [])
        sessions = analysis.get("detected_sessions", [])
        
        mech_text = mechs[0] if mechs else "a structural anomaly"
        asset_text = "/".join(assets) if assets else "cross-asset markets"
        sess_text = " during " + sessions[0] if sessions else ""
        
        return f"Exploits {mech_text} on {asset_text}{sess_text}. Focuses on execution timing, volatility gating, and disciplined risk-reward ratio."
