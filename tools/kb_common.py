#!/usr/bin/env python3
"""Canonical knowledgebase frontmatter schema + shared helpers (Workstream E).

This module is the single source of truth for KB frontmatter. Every KB tool
(kb_capture, kb_normalize, and Workstream D's kb_query) must read/write
frontmatter through here so all agents see one dialect.

Canonical schema (written form; field order is stable):

    id                    stable slug+hash (legacy ids preserved verbatim)
    title                 str
    source_type           owner_idea|owner_discussion|video_transcript|
                          academic_paper|article|hypothesis|note
    source_id             str (video_id / DOI / SSRN id / "")
    source_url            str (canonical URL or "")
    author                str (channel, paper authors, "owner", ...)
    captured_at           ISO-8601 UTC
    status                captured|normalized|enriched|linked|validated
    domain                KB domain folder (e.g. 01_research_intake_and_sources)
    tags                  [str]
    strategy_ids          [str]
    hypothesis_ids        [str]
    possible_duplicate_of str (KB id or "")
    supersedes            [str] (KB ids)
    superseded_by         str (KB id or "")
    content_hash          "sha256:<hex>" of the normalized body
    captures              [{captured_at, source, note}]   (dedupe events)
    validations           [{candidate_id, sprint, harvest, date}]
    legacy                {original non-canonical frontmatter, lossless}

The parser tolerates the three legacy dialects found in the KB (curated
domain docs, KnowledgeIndexer IDEA stubs, video_notes) plus body-table
metadata (academic papers / video notes without frontmatter). The
serializer always writes the canonical form. Stdlib only.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

SOURCE_TYPES = (
    "owner_idea",
    "owner_discussion",
    "video_transcript",
    "academic_paper",
    "article",
    "hypothesis",
    "note",
)

STATUSES = ("captured", "normalized", "enriched", "linked", "validated")

# Canonical field order for serialization.
CANONICAL_FIELDS = (
    "id",
    "title",
    "source_type",
    "source_id",
    "source_url",
    "author",
    "captured_at",
    "status",
    "domain",
    "tags",
    "strategy_ids",
    "hypothesis_ids",
    "possible_duplicate_of",
    "supersedes",
    "superseded_by",
    "content_hash",
    "captures",
    "validations",
    "legacy",
)

# Raw frontmatter keys whose names are already canonical.
_CANONICAL_KEYS = set(CANONICAL_FIELDS)

# Legacy source_type values -> canonical.
_SOURCE_TYPE_MAP = {
    "raw_idea": "owner_idea",
    "idea": "owner_idea",
    "owner_idea": "owner_idea",
    "owner_discussion": "owner_discussion",
    "discussion": "owner_discussion",
    "long_video": "video_transcript",
    "short_video": "video_transcript",
    "video": "video_transcript",
    "youtube_video": "video_transcript",
    "youtube_short": "video_transcript",
    "video_transcript": "video_transcript",
    "transcript": "video_transcript",
    "ssrn_paper": "academic_paper",
    "arxiv_paper": "academic_paper",
    "academic_paper": "academic_paper",
    "paper": "academic_paper",
    "pdf_upload": "academic_paper",
    "web_article": "article",
    "article": "article",
    "hypothesis": "hypothesis",
    "note": "note",
    "book": "note",
    "champion_system": "note",
    "lab_finding": "note",
}

# Legacy status values (case-insensitive) -> canonical.
_STATUS_MAP = {
    "captured": "captured",
    "normalized": "normalized",
    "enriched": "enriched",
    "linked": "linked",
    "validated": "validated",
    "hypothesis_registered": "enriched",
    "draft": "captured",
    "active": "normalized",
    "rejected": "validated",
    "superseded": "validated",
}

SOURCE_HEADING = "## Source (verbatim)"
SYNTHESIS_HEADING = "## Synthesis"
LINKS_HEADING = "## Links"


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify(text: str, max_len: int = 60) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return (slug or "untitled")[:max_len].rstrip("_") or "untitled"


def normalize_body(body: str) -> str:
    """Whitespace-normalized body used for hashing (CRLF->LF, no trailing
    spaces, no leading/trailing blank lines)."""
    text = (body or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def content_hash(body: str) -> str:
    """sha256 of the normalized body, in 'sha256:<hex>' form."""
    digest = hashlib.sha256(normalize_body(body).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def hash_hex(value: str) -> str:
    """Bare hex digest from a 'sha256:<hex>' or plain-hex hash string."""
    v = (value or "").strip()
    return v.split(":", 1)[1] if v.startswith("sha256:") else v


def hashes_match(a: str, b: str) -> bool:
    ha, hb = hash_hex(a), hash_hex(b)
    return bool(ha) and ha == hb


def make_id(title: str, body: str) -> str:
    """Stable slug+hash id: kb-<slug>-<hash8>."""
    return f"kb-{slugify(title, 40)}-{hash_hex(content_hash(body))[:8]}"


# --------------------------------------------------------------------------
# Frontmatter split / parse (YAML subset, tolerant of legacy dialects)
# --------------------------------------------------------------------------

_FM_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n?", re.DOTALL)


def split_document(text: str) -> tuple[str | None, str]:
    """Return (frontmatter_text or None, body). Body is byte-exact remainder."""
    m = _FM_RE.match(text or "")
    if not m:
        return None, text or ""
    return m.group(1), text[m.end():]


def _parse_flow_list(value: str) -> list:
    inner = value.strip()[1:-1].strip()
    if not inner:
        return []
    items, cur, quote = [], "", None
    for ch in inner:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur += ch
        elif ch == ",":
            items.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        items.append(cur)
    return [_unquote(i.strip()) for i in items if i.strip() != ""]


def _unquote(value: str) -> str:
    v = value.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        inner = v[1:-1]
        if v[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    return v


def _parse_scalar(value: str):
    v = value.strip()
    if v.startswith("[") and v.endswith("]"):
        return _parse_flow_list(v)
    if v.startswith("{") and v.endswith("}"):
        return {} if v == "{}" else v
    return _unquote(v)


def parse_frontmatter_text(fm_text: str) -> dict:
    """Parse the YAML subset used in this KB (scalars, flow/block lists,
    one level of nested mapping, lists of mappings, block scalars)."""
    lines = (fm_text or "").split("\n")
    root: dict = {}
    i, n = 0, len(lines)

    def indent_of(line: str) -> int:
        return len(line) - len(line.lstrip(" "))

    while i < n:
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if indent_of(line) > 0:  # stray indent at top level: skip defensively
            i += 1
            continue
        if ":" not in line:
            i += 1
            continue
        key, _, rest = line.partition(":")
        key, rest = key.strip(), rest.strip()
        i += 1

        # Block scalar (>, >-, |, |-)
        if rest in (">", ">-", ">+", "|", "|-", "|+"):
            block = []
            while i < n and (not lines[i].strip() or indent_of(lines[i]) > 0):
                block.append(lines[i].strip())
                i += 1
            sep = " " if rest.startswith(">") else "\n"
            root[key] = sep.join(b for b in block if b) if rest.startswith(">") \
                else "\n".join(block).strip()
            continue

        if rest:
            root[key] = _parse_scalar(rest)
            continue

        # Empty value: block list, nested mapping, or empty string.
        block_items, block_map = [], {}
        mode = None
        while i < n:
            nxt = lines[i]
            if not nxt.strip():
                i += 1
                continue
            ind = indent_of(nxt)
            stripped = nxt.strip()
            if ind == 0:
                break
            if stripped.startswith("- "):
                mode = "list"
                item_text = stripped[2:].strip()
                if ":" in item_text and not item_text.startswith(('"', "'")):
                    k2, _, v2 = item_text.partition(":")
                    entry = {k2.strip(): _parse_scalar(v2.strip())}
                    i += 1
                    while i < n and lines[i].strip() and indent_of(lines[i]) > ind + 1:
                        sub = lines[i].strip()
                        if ":" in sub:
                            k3, _, v3 = sub.partition(":")
                            entry[k3.strip()] = _parse_scalar(v3.strip())
                        i += 1
                    block_items.append(entry)
                else:
                    block_items.append(_parse_scalar(item_text))
                    i += 1
                continue
            if ":" in stripped:
                mode = "map"
                k2, _, v2 = stripped.partition(":")
                block_map[k2.strip()] = _parse_scalar(v2.strip())
                i += 1
                continue
            break
        if mode == "list":
            root[key] = block_items
        elif mode == "map":
            root[key] = block_map
        else:
            root[key] = ""
    return root


def parse_document(text: str) -> tuple[dict, str]:
    """(frontmatter dict, body). Missing frontmatter -> ({}, whole text)."""
    fm_text, body = split_document(text)
    if fm_text is None:
        return {}, body
    return parse_frontmatter_text(fm_text), body


# --------------------------------------------------------------------------
# Serialization (canonical form only)
# --------------------------------------------------------------------------

def _quote(value: str) -> str:
    v = str(value)
    if v == "":
        return '""'
    if re.search(r'[:#\[\]{},"\'\n]|^\s|\s$|^-', v):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return v


def _flow_list(items) -> str:
    return "[" + ", ".join(_quote(str(x)) for x in (items or [])) + "]"


def serialize_frontmatter(fm: dict) -> str:
    """Serialize a canonical frontmatter dict (without the --- fences)."""
    out = []
    for field in CANONICAL_FIELDS:
        value = fm.get(field)
        if field in ("tags", "strategy_ids", "hypothesis_ids", "supersedes"):
            out.append(f"{field}: {_flow_list(value or [])}")
        elif field in ("captures", "validations"):
            entries = value or []
            if not entries:
                out.append(f"{field}: []")
            else:
                out.append(f"{field}:")
                for entry in entries:
                    if isinstance(entry, dict):
                        items = list(entry.items())
                        if not items:
                            out.append("  - {}")
                            continue
                        k0, v0 = items[0]
                        out.append(f"  - {k0}: {_quote(v0)}")
                        for k, v in items[1:]:
                            out.append(f"    {k}: {_quote(v)}")
                    else:
                        out.append(f"  - {_quote(entry)}")
        elif field == "legacy":
            legacy = value or {}
            if not legacy:
                out.append("legacy: {}")
            else:
                out.append("legacy:")
                for k in sorted(legacy):
                    v = legacy[k]
                    if isinstance(v, list):
                        out.append(f"  {k}: {_flow_list(v)}")
                    elif isinstance(v, dict):
                        out.append(f"  {k}: {_quote(str(v))}")
                    else:
                        out.append(f"  {k}: {_quote(v)}")
        else:
            out.append(f"{field}: {_quote(value if value is not None else '')}")
    return "\n".join(out)


def join_document(fm: dict, body: str) -> str:
    """Canonical frontmatter block + body (body preserved byte-exact)."""
    return f"---\n{serialize_frontmatter(fm)}\n---\n{body}"


# --------------------------------------------------------------------------
# Body sections
# --------------------------------------------------------------------------

def get_section(body: str, heading: str) -> str | None:
    """Content under a '## Heading' up to the next '## ' heading (or None)."""
    pattern = re.compile(
        r"^" + re.escape(heading) + r"[ \t]*\n(.*?)(?=^## |\Z)",
        re.MULTILINE | re.DOTALL,
    )
    m = pattern.search(body or "")
    return m.group(1) if m else None


def replace_section(body: str, heading: str, new_content: str) -> str:
    """Replace the content under `heading`; append the section if missing."""
    content = new_content.strip("\n")
    block = f"{heading}\n\n{content}\n" if content else f"{heading}\n"
    pattern = re.compile(
        r"^" + re.escape(heading) + r"[ \t]*\n.*?(?=^## |\Z)",
        re.MULTILINE | re.DOTALL,
    )
    if pattern.search(body or ""):
        return pattern.sub(lambda _m: block + "\n", body, count=1)
    sep = "" if (body or "").endswith("\n\n") else ("\n" if (body or "").endswith("\n") else "\n\n")
    return f"{body}{sep}{block}"


def append_to_section(body: str, heading: str, line: str) -> str:
    existing = get_section(body, heading)
    if existing is None:
        return replace_section(body, heading, line)
    new_content = (existing.rstrip("\n") + "\n" + line) if existing.strip() else line
    return replace_section(body, heading, new_content)


def verbatim_section_hash(body: str) -> str:
    section = get_section(body, SOURCE_HEADING)
    return content_hash(section if section is not None else "")


# --------------------------------------------------------------------------
# Canonicalization (legacy dialects -> canonical schema)
# --------------------------------------------------------------------------

def _body_table_value(body: str, *labels: str) -> str:
    """Read a value from body metadata tables / bullet lists:
    '| **Video ID** | `x` |', '- **Author:** y', '**Title:** z'."""
    for label in labels:
        m = re.search(
            r"\*\*" + re.escape(label) + r":?\*\*\s*\|?\s*`?([^|`\n]+)`?",
            body or "",
        )
        if m:
            return m.group(1).strip().strip("*").strip()
    return ""


def _first_h1(body: str) -> str:
    for line in (body or "").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def _infer_source_type(relpath: str) -> str:
    p = (relpath or "").replace("\\", "/")
    if "/academic_papers/" in p:
        return "academic_paper"
    if "/hypotheses/" in p:
        return "hypothesis"
    if "/video_transcripts/" in p or "/video_notes/" in p:
        return "video_transcript"
    if "/owner_ideas/" in p:
        return "owner_idea"
    if "/owner_discussions/" in p:
        return "owner_discussion"
    return "note"


def _as_list(value) -> list:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(x) for x in value]
    return [str(value)]


def canonicalize(raw: dict, body: str, relpath: str = "",
                 file_mtime_iso: str = "") -> dict:
    """Map any legacy frontmatter dialect onto the canonical schema.

    Lossless: every raw key that is not itself a canonical field name is
    preserved under `legacy:` with its original value (in addition to any
    mapped canonical value). Existing ids are preserved verbatim.
    """
    raw = dict(raw or {})
    legacy: dict = {}
    if isinstance(raw.get("legacy"), dict):
        legacy.update(raw["legacy"])
    for key, value in raw.items():
        if key not in _CANONICAL_KEYS:
            legacy.setdefault(key, value)

    def pick(*keys):
        for k in keys:
            v = raw.get(k)
            if v not in (None, "", [], {}):
                return v
        return ""

    title = str(pick("title") or _body_table_value(body, "Title")
                or _first_h1(body) or Path(relpath).stem or "Untitled")
    chash = content_hash(body)
    entry_id = str(pick("id") or make_id(title, body))

    raw_type = str(pick("source_type") or "").strip().lower()
    source_type = _SOURCE_TYPE_MAP.get(raw_type) or _infer_source_type(relpath)

    source_id = str(pick("source_id", "video_id")
                    or _body_table_value(body, "Video ID") or "")
    source_url = str(pick("source_url", "url", "video_url") or "")
    author = str(pick("author", "channel_or_author")
                 or _body_table_value(body, "Author", "Creator") or "")
    captured_at = str(pick("captured_at", "ingested_at", "last_updated",
                           "date", "publish_date") or file_mtime_iso
                      or utc_now_iso())

    raw_status = str(pick("status") or "").strip().lower()
    status = _STATUS_MAP.get(raw_status)
    if status is None:
        status = "normalized" if normalize_body(body) else "captured"
    if status == "captured" and normalize_body(body):
        status = "normalized"

    domain = str(pick("domain") or "")
    if not domain:
        parts = Path(relpath).parts if relpath else ()
        domain = parts[0] if len(parts) > 1 else "root"

    strategy_ids = _as_list(raw.get("strategy_ids"))
    if raw.get("strategy_id") and str(raw["strategy_id"]) not in strategy_ids:
        strategy_ids.append(str(raw["strategy_id"]))
    hypothesis_ids = _as_list(raw.get("hypothesis_ids"))
    if source_type == "hypothesis" and entry_id.upper().startswith("HYP") \
            and entry_id not in hypothesis_ids:
        hypothesis_ids.append(entry_id)

    return {
        "id": entry_id,
        "title": title,
        "source_type": source_type,
        "source_id": source_id,
        "source_url": source_url,
        "author": author,
        "captured_at": captured_at,
        "status": status,
        "domain": domain,
        "tags": _as_list(raw.get("tags")),
        "strategy_ids": strategy_ids,
        "hypothesis_ids": hypothesis_ids,
        "possible_duplicate_of": str(pick("possible_duplicate_of") or ""),
        "supersedes": _as_list(raw.get("supersedes")),
        "superseded_by": str(pick("superseded_by") or ""),
        "content_hash": chash,
        "captures": raw.get("captures") if isinstance(raw.get("captures"), list) else [],
        "validations": raw.get("validations") if isinstance(raw.get("validations"), list) else [],
        "legacy": legacy,
    }


def needs_backfill(raw: dict, canonical: dict) -> bool:
    """True when writing `canonical` would change the frontmatter block."""
    if not raw:
        return True
    for field in CANONICAL_FIELDS:
        if field == "legacy":
            continue
        if raw.get(field) != canonical.get(field):
            return True
    return set(raw) - _CANONICAL_KEYS != set() and not isinstance(raw.get("legacy"), dict)


# --------------------------------------------------------------------------
# KB traversal / lookup (shared by capture, normalize, kb_query)
# --------------------------------------------------------------------------

def iter_kb_files(kb_root: Path):
    """All KB .md files except generated graphify output."""
    for path in sorted(Path(kb_root).rglob("*.md")):
        if "graphify-out" in path.parts:
            continue
        yield path


def load_entry(path: Path) -> tuple[dict, str]:
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    return parse_document(text)


def find_entry(kb_root: Path, id_or_path: str) -> Path | None:
    """Resolve a KB id or a path (absolute / KB-relative) to a file."""
    candidate = Path(id_or_path)
    if candidate.is_file():
        return candidate
    kb_candidate = Path(kb_root) / id_or_path
    if kb_candidate.is_file():
        return kb_candidate
    for path in iter_kb_files(Path(kb_root)):
        try:
            fm, _ = load_entry(path)
        except OSError:
            continue
        if str(fm.get("id", "")) == id_or_path:
            return path
    return None


def build_index(kb_root: Path) -> dict:
    """Simple JSON index over canonical frontmatter (kb_index.json)."""
    kb_root = Path(kb_root)
    entries = []
    for path in iter_kb_files(kb_root):
        try:
            fm, body = load_entry(path)
        except OSError:
            continue
        canon = canonicalize(fm, body, str(path.relative_to(kb_root)))
        entries.append({
            "id": canon["id"],
            "title": canon["title"],
            "path": str(path.relative_to(kb_root)).replace("\\", "/"),
            "status": canon["status"],
            "source_type": canon["source_type"],
            "domain": canon["domain"],
            "tags": canon["tags"],
            "strategy_ids": canon["strategy_ids"],
            "hypothesis_ids": canon["hypothesis_ids"],
            "content_hash": canon["content_hash"],
            "validations": canon["validations"],
        })
    return {
        "index_version": "1.0.0",
        "generated_at": utc_now_iso(),
        "count": len(entries),
        "entries": entries,
    }
