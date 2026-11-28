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
2. Run the ingest tool (fail-closed, §34):
   `python tools/ingest_catalog.py --scan cleaned=<path> --scan binance_futures=<path>`
   It measures every file from its **data** (rows, actual start/end, sha256,
   columns, alignment, gaps, duplicates) — never trust filename date ranges
   (audit P16: several `*_2014_2026` files are byte-identical to their
   `*_2022_2026` twins; 83 of 185 registered files have lying filename years).
3. Review `data/ingest_report.md`; rejected files land in `catalog.json`
   `rejects[]` with reasons and never enter `datasets[]`.
4. Every agent/worker then sees the dataset via the catalog / `GET /data/symbols`.
   `quant_core.data.loader` resolves files through the catalog first
   (parquet preferred over CSV twins), then filename candidates. Point it at
   synced payloads with `QUANT_LAB_DATA_DIR` (a `cleaned/` dir) or
   `QUANT_LAB_DRIVE_ROOT` (the `Quant Lab/` Drive folder); `QUANT_LAB_ROOT`
   overrides repo-root detection (F-3 — no machine-specific paths in code).

Datasets are immutable once registered; corrections create a new dated file +
catalog entry so old runs stay reproducible. Catalog populated 2026-11-28
(Phase 1 workstream C): **185 registered / 11 rejected / 196 files scanned**
(176 MT5 candle files + 19 Binance + 1 non-candle JSON). See
`data/ingest_report.md` for rejects, duplicate-content groups and gap warnings.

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

### Existing MT5 data — verified source timezone (2026-11-28)

Verified from the data (plan §36 + Phase 1 workstream C): **all** existing MT5
cleaned files — CSV and parquet, in every storage form (int64 epoch-seconds,
`timestamp[ms/ns]` naive, and files whose parquet `datetime` index is labeled
UTC) — are **broker server wall clock, UTC+2 winter / UTC+3 summer following
US DST (America/New_York + 7h, daily close 17:00 ET)** — NOT true UTC. Parquet
int64 values encode broker wall clock as if it were epoch seconds.

Evidence (measured, see `data/ingest_report.md`): parquet↔CSV twins match at 0h
offset with identical closes (±2h/±3h match ~0 bars); all 27 D1 parquet files
open at 00:00 broker (true UTC would be 21:00/22:00); M15 volume peak 16:30–17:00
broker in January and July; weekend gaps Fri 23:xx → Mon 00:00 broker; EURUSD
Friday close 23:45 / Monday open 00:00 broker in US/EU mismatch weeks too
(US-DST discriminator — an EU-schedule broker would differ). Catalog
`source_tz` is `America/New_York+7h`; conversion `et-plus-7-v1`:
`utc = (broker_naive − 7h)` localized in America/New_York. Ambiguous fall-back
bars (24/7 crypto only) resolve to the first (EDT) occurrence; nonexistent
spring-forward bars become gaps in the UTC view, never shifted bars (§34).

Binance futures parquet is **true UTC** (`timestamp[ms, tz=UTC]`, D1 at 00:00
UTC, 24/7) — catalog `source_tz: UTC`, identity conversion.

Known loader gap (flagged, out of F-3 scope): `quant_core.data.loader` still
converts intraday bars with `ambiguous="NaT"` + bfill/ffill and
`nonexistent="shift_forward"`, which duplicates UTC timestamps on the few
DST-transition bars in BTCUSD/ETHUSD files. Catalog conversion above is the
correct rule; loader tz logic needs a follow-up fix.

## Ledger database

The canonical ledger DB (`data/ledger/quant_ledger.db`, ~2.1 MB at Phase 0) is
runtime state/evidence and is **not in Git**. It lives on the VPS (SQLite, single
writer via the API) with nightly exports to Drive/Git (plan §13). The two
zero-byte decoy DBs from the source lab (repo root and `quant_core/data/`) were
removed in Phase 0; never open a ledger at those paths.
