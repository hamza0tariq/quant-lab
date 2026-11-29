# Contributing to Quant Lab

Thanks for your interest. Quant Lab is a **validation-only** research
framework: it exists to test trading-strategy hypotheses rigorously and
reject most of them. There is no live-trading code here and contributions
that add order execution will not be accepted.

## Ground rules

- **Numbers come from tools, never from prose.** Every metric in a PR
  description, dossier, or doc must be reproducible from a committed test,
  script, or run artifact. No hand-computed performance claims.
- **Fail closed.** Missing data, malformed specs, or ambiguous timezones
  must error out, not silently default.
- **No secrets, no market data.** Never commit credentials, `.env` files,
  candle payloads, or ledger databases. CI scans for these and will fail.
- **Deterministic by default.** Anything stochastic takes an explicit seed
  and records it.

## Development setup

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests/ -q
```

## Pull requests

1. Fork, branch from `main`, keep the change focused.
2. Add or update tests for behavior changes — the suite is hermetic and
   must pass without network access or private data.
3. Run the secret scan locally if you touched config or docs:
   `python skills/audit-static-code-scan/scripts/scan_code.py --root . --out /tmp/scan.csv`
4. Describe *what* changed and *why*; link issues where relevant.

## What lives elsewhere

Strategy candidates, the research knowledgebase, and the populated data
catalog are maintained in a separate private repository and are not part
of this project. The framework here is fully usable with your own
candidates and data — see `docs/CANDIDATE_STRATEGY_TEMPLATE.md` and
`data/README.md`.

## License

By contributing you agree your contributions are licensed under the
[MIT License](LICENSE).
