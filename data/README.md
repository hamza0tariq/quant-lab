# Candle data — where it lives and how it is ingested

**Candle data does NOT live in Git.** This repository holds code, skills, docs,
candidate specs and this catalog only. All candle payloads (parquet/CSV) and large
outputs live in **Google Drive** under `Quant Lab/data/` (e.g.
`Quant Lab/data/cleaned/`, `Quant Lab/data/binance_futures/`). Workers sync the
slices a job needs from Drive at run time; the VPS holds working slices only.
See `IMPLEMENTATION_PLAN.md` §2, §11 and §17.

The payload directories in this repo (`data/cleaned/`, `data/binance_futures/`,
`data/raw/`, `data/features/`, `data/metadata/`, `data/ledger/`,
`data/prop_farm_export/`, `data/mt5_configs/`) are empty scaffolding (`.gitkeep`
only) so code paths resolve on a fresh clone. Their contents are gitignored.
Do not commit candle files, ledger databases, or generated outputs here.

## Catalog

`data/catalog.json` is the single registry of datasets (plan §11): one entry per
dataset with symbol, timeframe, source, measured start/end, rows, columns,
checksum (sha256) and Drive path. Adding a pair/timeframe is a data operation,
never a code change:

1. Drop the file in Drive `Quant Lab/data/cleaned/` (parquet preferred; CSV stays supported).
2. Run the intake validator (schema check:
   `time,open,high,low,close,tick_volume,spread,real_volume`; gap/dup report).
3. Create the catalog entry from **measured facts** — never trust filename date
   ranges (audit P16: several `*_2014_2026` files were byte-identical to their
   `*_2022_2026` twins).
4. Every agent/worker then sees the dataset via the catalog / `GET /data/symbols`.

Datasets are immutable once registered; corrections create a new dated file +
catalog entry so old runs stay reproducible. The catalog in this Phase 0 commit
is a placeholder with zero registered datasets; Phase 1 populates it.

## Timezone mechanism (plan §34 — mandatory, fail-closed)

Every dataset, existing or new, goes through the same ingest mechanism:

1. **Declared `source_tz` per dataset (mandatory).** Each catalog entry must carry:
   - `source_tz` — IANA name (e.g. `Europe/London`) or an explicitly declared
     broker schedule. MT5 server time follows its own DST schedule and must be
     declared explicitly, never assumed.
   - `timestamp_kind` — bar open time.
   - `bar_alignment` — e.g. M15 bars start `:00/:15/:30/:45` in source tz.
   Ingest **fails closed** if `source_tz` is missing or ambiguous. No guessing,
   no default UTC.
2. **Conversion to UTC at ingest.** The raw file is preserved untouched in Drive;
   the registered dataset is UTC-normalized (parquet), with `source_tz` +
   conversion version recorded in the catalog. Canonical storage is UTC;
   strategies and the engine only ever see UTC + IANA session definitions
   (plan §31). Broker/server time is a display layer only.
3. **Automated sanity checks on every ingest:**
   - Monotonic, unique timestamps after conversion (DST fall-back duplicates in
     local time must resolve to distinct UTC instants; spring-forward gaps must
     appear as gaps, not shifted bars).
   - Session bar-count checks (expected bars per trading day per timeframe;
     US/EU DST mismatch weeks flagged against the exchange calendar).
   - Alignment check: bar boundaries in UTC match the declared alignment;
     misaligned feeds are rejected or explicitly re-aligned with a catalog note.
   - Gap report vs exchange calendar (weekends/holidays expected; unexplained
     gaps block registration).
4. **Mixed-timezone future data:** new pairs/timeframes from any broker/exchange
   (CME futures, Binance, other MT5 brokers) each declare their own `source_tz`;
   the catalog is the single place that knows it. Adding a differently-zoned
   dataset requires zero strategy or code changes.
5. **Regression tests:** DST transition fixtures (US, EU, broker-server
   schedules) in `tests/` assert conversions and session windows; a dataset that
   fails checks cannot enter the catalog.

### Existing MT5 CSVs — verified source timezone (2026-11-28)

Verified from the data (plan §36): existing MT5-style CSVs are **broker server
time UTC+2 in winter / UTC+3 in summer (ET+7, daily close 17:00 ET)** — NOT UTC
(M15 volume peak 16:30 in both seasons, midnight break). Catalog `source_tz` for
these files is that schedule (declared as a fixed-per-season offset resolved via
the America/New_York+7h rule at ingest, §34). Parquet timezone was pending
verification at Phase 0 (pyarrow unavailable in the audit VM) and must be
confirmed per symbol/source before conversion — do not assume.

## Ledger database

The canonical ledger DB (`data/ledger/quant_ledger.db`, ~2.1 MB at Phase 0) is
runtime state/evidence and is **not in Git**. It lives on the VPS (SQLite, single
writer via the API) with nightly exports to Drive/Git (plan §13). The two
zero-byte decoy DBs from the source lab (repo root and `quant_core/data/`) were
removed in Phase 0; never open a ledger at those paths.
