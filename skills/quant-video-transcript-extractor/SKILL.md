---
name: quant-video-transcript-extractor
description: Converts trading videos, webinars and mentor commentary into structured strategy blueprints while separating what the author said from what the analyst added. Use when a transcript or discretionary review is the source of an idea.
---

# Transcript Extractor

## Rules
1. Preserve the author's statements verbatim in a quoted field. Put the analyst's interpretation in a separate field. Never present an interpretation as the author's rule.
2. When the author is vague ("momentum", "when it slows down"), record the vague phrase and propose a SET of candidate operational definitions (at most three). Every definition is a registry trial; do not pick the one with the best backtest.
3. Low prior: videos are the weakest source category. Hypotheses require the same raw baseline and validation as every other idea.
4. Reject rules that require discretion at the time of entry; route those to the hybrid protocol only if the owner wants a manual or semi-automated path.
5. Check the data fit (instrument, timeframe, session in exchange-local time, news dependence, volume use) before writing the blueprint.

## Blueprint schema
Identity and source (channel, video ID, timestamp ranges), author's claim and mechanism (quoted), session and time window in exchange-local time, entry (author wording and operational definitions), stop anchor, target and exit, invalidation, data requirements, researcher-chosen parameters list, prior rating, status `CANDIDATE`.

## Output
Blueprint file in `strategies/candidate/`, registry and ledger entries linking source to hypothesis.
