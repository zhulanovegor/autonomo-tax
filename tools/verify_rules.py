#!/usr/bin/env python3
"""Deterministic verifier for data/rules (the "verify" step of propose -> verify -> accept).

For every parameter it checks:
  (a) every quote (source.quote, quote_more, quote_full, also_sources[*], quotes embedded in value)
      is present in the source text (whitespace-normalised, NBSP / em-space included);
      the text is the BOE version in force at the end of the param's year;
  (b) every number in `value` (and fallback_value) appears in the quotes or in the source text
      (Spanish formats 12.450,00 / 9,50 and percentage <-> decimal 9,5 <-> 0.095);
  (c) status pending_convalidation has fallback_value where the contract expects it;
  (d) required fields exist; value null <=> status unknown + todo.

Online it re-fetches the BOE (consolidated block API or daily item XML); with --offline it uses the
saved snapshots under sources/boe/. Exit 0 = all ok, 1 = any failure, 2 = usage / internal error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import html
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

API_BLOCK = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{id}/texto/bloque/{block}"
DAILY_ITEM = "https://www.boe.es/diario_boe/xml.php?id={id}"
USER_AGENT = "rules-verifier/1.0 (local tax-rules checker)"
STATUSES = {"in_force", "pending_convalidation", "unknown", "announced"}
# params whose pending_convalidation status MUST carry a fallback_value (see data/rules/README.md)
FALLBACK_REQUIRED = {"activity.eds.difficult_expenses_pct", "activity.eds.difficult_expenses_cap"}
# numeric keys inside `value` that are indices / flags, not sourced numbers
SKIP_NUMERIC_KEYS = {"tramo"}
QUOTE_KEYS = ("quote", "quote_more", "quote_full")
MIN_INTERVAL = 0.5  # seconds between network requests (<= 2 req/s)


# --------------------------------------------------------------------------- text helpers
def norm(text: str) -> str:
    """Whitespace normalisation (covers NBSP, em-space, thin space, ...)."""
    text = text.replace("​", "").replace("­", "")
    return re.sub(r"\s+", " ", text).strip()


def loose(text: str) -> str:
    """Second-chance form: table pipes dropped, dash variants unified (snapshots differ in how tables/dashes were flattened)."""
    text = text.replace("|", " ")
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    return norm(text)


def contains(text: str, quote: str) -> bool:
    return quote in text or loose(quote) in loose(text)


def as_list(x: Any) -> list[str]:
    if x is None:
        return []
    if isinstance(x, str):
        return [x]
    return [s for s in x if isinstance(s, str)]


NUM_RE = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?|\d+\.\d{1,3})(?![\d])")


WORDS = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
         "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciséis": 16, "veinte": 20,
         "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
         "noventa": 90, "cien": 100, "ciento": 100, "mil": 1000}
WORD_RE = re.compile(r"\b(" + "|".join(WORDS) + r")\b", re.I)


def numbers_in(text: str) -> set[float]:
    """All numbers in a Spanish text, parsed from 12.450,00 / 9,5 / 1.100 (and 0.095) plus number words."""
    out: set[float] = {float(WORDS[m.group(1).lower()]) for m in WORD_RE.finditer(text)}
    for m in NUM_RE.finditer(text):
        tok = m.group(1)
        try:
            out.add(float(tok.replace(".", "").replace(",", ".")))
        except ValueError:
            pass
        if "," not in tok and re.fullmatch(r"\d+\.\d{1,3}", tok):
            out.add(float(tok))  # English-style decimal
    return out


def number_matches(x: float, pool: set[float]) -> bool:
    cands = [x, round(x * 100, 9)]  # decimal rate <-> percentage text
    return any(math.isclose(c, t, rel_tol=1e-9, abs_tol=1e-9) for c in cands for t in pool)


def numeric_leaves(value: Any, skip_keys: set[str], path: str = "value") -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    if isinstance(value, bool):
        return out
    if isinstance(value, (int, float)):
        out.append((path, float(value)))
    elif isinstance(value, dict):
        for k, v in value.items():
            if k in skip_keys or k in QUOTE_KEYS or k in ("id", "name", "note", "source"):
                continue
            out += numeric_leaves(v, skip_keys, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            out += numeric_leaves(v, skip_keys, f"{path}[{i}]")
    return out


def embedded_quotes(value: Any) -> list[str]:
    """Quotes carried inside value items (e.g. irpf.vc.deductions[*].quote)."""
    out: list[str] = []
    if isinstance(value, dict):
        for k, v in value.items():
            if k == "source":
                continue
            if k in QUOTE_KEYS:
                out += as_list(v)
            else:
                out += embedded_quotes(v)
    elif isinstance(value, list):
        for v in value:
            out += embedded_quotes(v)
    return out


def sub_sources(value: Any, path: str = "value") -> list[tuple[str, dict]]:
    """Items inside value that carry their own `source` mapping (e.g. calendar.deadlines[*])."""
    out: list[tuple[str, dict]] = []
    if isinstance(value, dict):
        if isinstance(value.get("source"), dict):
            out.append((path, value))
        else:
            for k, v in value.items():
                out += sub_sources(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            out += sub_sources(v, f"{path}[{i}]")
    return out


def prefix_diag(quote: str, text: str) -> str:
    """Longest prefix of the quote found in text, and what the text says after it."""
    lo, hi = 0, len(quote)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if quote[:mid] in text:
            lo = mid
        else:
            hi = mid - 1
    if lo == 0:
        return "no part of the quote's start is in the source"
    i = text.find(quote[:lo])
    want = quote[lo:lo + 30]
    got = text[i + lo:i + lo + 30]
    return f"matches {lo}/{len(quote)} chars, then quote says {want!r} but source says {got!r}"


# --------------------------------------------------------------------------- source texts
class SourceError(Exception):
    pass


@dataclass
class Version:
    date: dt.date | None
    text: str  # normalised


@dataclass
class SourceText:
    versions: list[Version]  # one entry (date None) for non-versioned items
    label: str

    def full(self) -> str:
        return " ".join(v.text for v in self.versions)


def parse_snapshot(path: Path) -> dict[str | None, list[Version]]:
    """Snapshot file -> {block_id: [versions]}; non-block files -> {None: [Version]}."""
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    blocks: dict[str | None, list[tuple[dt.date | None, list[str]]]] = {}
    cur_block: str | None = None
    cur: list[str] | None = None
    seen_block = False
    for line in lines:
        if line.startswith("=== BLOCK "):
            seen_block = True
            cur_block = line[len("=== BLOCK "):].split(" :: ")[0].strip()
            blocks.setdefault(cur_block, [])
            cur = None
            continue
        m = re.match(r"--- VERSION fecha_vigencia=(\d{4}-\d{2}-\d{2})", line)
        if m and seen_block:
            cur = []
            blocks[cur_block].append((dt.date.fromisoformat(m.group(1)), cur))
            continue
        if not seen_block:
            if line.startswith("#"):
                continue
            blocks.setdefault(None, [(None, [])])
            blocks[None][0][1].append(line)
        elif cur is not None:
            cur.append(line)
    return {b: [Version(d, norm("\n".join(ls))) for d, ls in vs] for b, vs in blocks.items()}


def render_xml(el: ET.Element) -> str:
    """BOE XML element -> plain text, mimicking the saved snapshots (<br/> dropped, rows 'a | b')."""
    tag = el.tag
    if tag == "table":
        rows = []
        for tr in el.iter("tr"):
            cells = [norm(render_xml(c)) for c in tr if c.tag in ("td", "th")]
            rows.append(" | ".join(cells))
        return "\n" + "\n".join(rows) + "\n"
    if tag == "br":
        return ""
    s = el.text or ""
    for child in el:
        s += render_xml(child) + (child.tail or "")
    if tag in ("p", "tr", "div", "li", "blockquote", "h1", "h2", "h3", "h4"):
        s = "\n" + s + "\n"
    return s


class Fetcher:
    def __init__(self, cache_dir: Path, ttl_hours: float):
        import httpx

        self.httpx = httpx
        self.cache_dir = cache_dir
        self.ttl = ttl_hours * 3600
        self.last = 0.0
        self.client = httpx.Client(timeout=60, headers={"User-Agent": USER_AGENT, "Accept": "application/xml"},
                                   follow_redirects=True)
        cache_dir.mkdir(parents=True, exist_ok=True)

    def get(self, url: str) -> str:
        key = self.cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".xml")
        if key.exists() and time.time() - key.stat().st_mtime < self.ttl:
            return key.read_text(encoding="utf-8")
        last_err = ""
        for attempt in range(3):
            wait = MIN_INTERVAL - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            try:
                r = self.client.get(url)
            except self.httpx.HTTPError as e:
                last_err = f"{type(e).__name__}: {e}"
                time.sleep(1 + attempt)
                continue
            if r.status_code == 200:
                key.write_text(r.text, encoding="utf-8")
                return r.text
            last_err = f"HTTP {r.status_code}"
            if r.status_code < 500 and r.status_code != 429:
                break
            time.sleep(1 + attempt * 2)
        raise SourceError(f"fetch failed for {url}: {last_err}")


class Sources:
    def __init__(self, root: Path, offline: bool, fetcher: Fetcher | None):
        self.root, self.offline, self.fetcher = root, offline, fetcher
        self._files: dict[Path, dict] = {}
        self._online: dict[tuple, SourceText] = {}

    def _offline(self, src: dict) -> SourceText:
        f = src.get("file")
        if not f:
            raise SourceError("no source.file to check against offline")
        path = self.root / f
        if not path.exists():
            raise SourceError(f"source.file missing: {f}")
        if path not in self._files:
            self._files[path] = parse_snapshot(path)
        parsed = self._files[path]
        block = src.get("block")
        if block:
            if block not in parsed:
                raise SourceError(f"block {block!r} not in {f}")
            return SourceText(parsed[block], f"{f}#{block}")
        if None not in parsed:
            raise SourceError(f"{f} has only blocks but param names none")
        return SourceText(parsed[None], f)

    def _online_fetch(self, src: dict) -> SourceText:
        bid, block = src.get("boe_id"), src.get("block")
        if not block and src.get("file"):
            # the quoted text may live in an amending norm (e.g. RDL 43/2026) rather than in boe_id's own item:
            # the snapshot file name starts with the id of the item it was saved from
            m = re.match(r"(BOE-[A-Z]-\d{4}-\d+)_", Path(src["file"]).name)
            if m:
                bid = m.group(1)
        if not bid or not str(bid).startswith("BOE-"):
            raise SourceError("no BOE id for online fetch (non-BOE source)")
        key = (bid, block)
        if key in self._online:
            return self._online[key]
        assert self.fetcher
        if block:
            url = API_BLOCK.format(id=bid, block=block)
            root = ET.fromstring(self.fetcher.get(url))
            versions = []
            for v in root.iter("version"):
                d = v.get("fecha_vigencia")
                date = dt.datetime.strptime(d, "%Y%m%d").date() if d else None
                versions.append(Version(date, norm(render_xml(v))))
            if not versions:
                raise SourceError(f"no <version> in {url}")
            versions.sort(key=lambda v: v.date or dt.date.min)
            st = SourceText(versions, url)
        else:
            url = DAILY_ITEM.format(id=bid)
            root = ET.fromstring(self.fetcher.get(url))
            texto = root.find("texto")
            if texto is None:
                raise SourceError(f"no <texto> in {url}")
            st = SourceText([Version(None, norm(render_xml(texto)))], url)
        self._online[key] = st
        return st

    def get(self, src: dict) -> SourceText:
        if self.offline:
            return self._offline(src)
        try:
            return self._online_fetch(src)
        except SourceError as e:
            if "non-BOE" in str(e) and src.get("file"):
                return self._offline(src)
            raise


def pick_version(st: SourceText, year_end: dt.date) -> tuple[Version, list[Version]]:
    """Version in force at year_end (latest fecha_vigencia <= year_end)."""
    if len(st.versions) == 1 and st.versions[0].date is None:
        return st.versions[0], st.versions
    cands = [v for v in st.versions if v.date and v.date <= year_end]
    if not cands:
        raise SourceError(f"no version in force by {year_end} (earliest {st.versions[0].date})")
    # latest date wins; on equal dates the later entry in the source wins (BOE order)
    return max(enumerate(cands), key=lambda iv: (iv[1].date, iv[0]))[1], st.versions


# --------------------------------------------------------------------------- checks
@dataclass
class Finding:
    level: str  # FAIL | WARN
    check: str
    message: str


@dataclass
class ParamResult:
    year: int
    area: str
    pid: str
    file: str
    status: str | None = None
    findings: list[Finding] = field(default_factory=list)
    number_pool: str = ""

    @property
    def failed(self) -> bool:
        return any(f.level == "FAIL" for f in self.findings)


def fail(r: ParamResult, check: str, msg: str):
    r.findings.append(Finding("FAIL", check, msg))


def warn(r: ParamResult, check: str, msg: str):
    r.findings.append(Finding("WARN", check, msg))


def to_date(x: Any) -> dt.date | None:
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    if isinstance(x, str):
        try:
            return dt.date.fromisoformat(x[:10])
        except ValueError:
            return None
    return None


def check_fields(r: ParamResult, p: dict):
    for k in ("value", "unit", "source", "effective_from", "effective_to", "status", "verified"):
        if k not in p:
            fail(r, "fields", f"missing field {k!r}")
    st = p.get("status")
    if st not in STATUSES:
        fail(r, "fields", f"status {st!r} not in {sorted(STATUSES)}")
    if st == "announced":
        warn(r, "fields", "status announced: engine must not use it by default")
    src = p.get("source")
    if not isinstance(src, dict):
        fail(r, "fields", "source is not a mapping")
        return
    if not (src.get("boe_id") or src.get("doc")):
        fail(r, "fields", "source needs boe_id or doc")
    for k in ("article", "url"):
        if not src.get(k):
            fail(r, "fields", f"source.{k} missing")
    ver = p.get("verified")
    if isinstance(ver, dict):
        if not ver.get("by") or not (ver.get("on") or ver.get(True)):
            fail(r, "fields", "verified needs by + on")
    elif "verified" in p:
        fail(r, "fields", "verified must be {by, on}")
    v2 = p.get("verified2")
    if not isinstance(v2, dict) or not v2.get("by"):
        warn(r, "fields", "verified2 (independent verification) missing")
    null_value = p.get("value") is None
    if null_value:
        if st != "unknown":
            fail(r, "null", f"value is null but status is {st!r} (must be unknown)")
        if not p.get("todo"):
            fail(r, "null", "value is null but todo is missing")
    elif st == "unknown" and not p.get("todo"):
        fail(r, "null", "status unknown (partial value) without todo")
    if not null_value and st != "unknown":
        if not as_list(src.get("quote")):
            fail(r, "fields", "source.quote missing")
        if not src.get("file"):
            fail(r, "fields", "source.file missing")


def check_pending(r: ParamResult, p: dict, year: int):
    st = p.get("status")
    has_fb = "fallback_value" in p
    if st == "pending_convalidation":
        if r.pid in FALLBACK_REQUIRED and year == 2026 and not has_fb:
            fail(r, "pending", "pending_convalidation without fallback_value (required by contract/README)")
        if not p.get("note"):
            fail(r, "pending", "pending_convalidation without explanatory note")
    elif has_fb:
        warn(r, "pending", f"fallback_value on a param with status {st!r}")
    if has_fb and not isinstance(p["fallback_value"], (int, float, dict, list)):
        fail(r, "pending", "fallback_value must be a number or structure")



def retro_block(p: dict) -> dict | None:
    """`retroactive` at param level, or the first one found inside value items."""
    if isinstance(p.get("retroactive"), dict):
        return p["retroactive"]
    v = p.get("value")
    for it in (v if isinstance(v, list) else [v] if isinstance(v, dict) else []):
        if isinstance(it, dict) and isinstance(it.get("retroactive"), dict):
            return it["retroactive"]
    return None



RETRO_ID = re.compile(r"\b[A-Z]{2,5}-[A-Za-z]-\d{4}-\d+\b")


def check_retro_quote(sources: "Sources", retro: dict) -> tuple[bool, str]:
    """The effects-clause quote must be verbatim in the amending norm named in retro.by (BOE-style id).
    Offline: any saved snapshot under sources/ whose file name contains the id. Online: also the BOE daily item."""
    m = RETRO_ID.search(str(retro.get("by") or "")) or RETRO_ID.search(str(retro.get("boe_id") or ""))
    if not m:
        return False, "retroactive.by must contain the amending norm's BOE id (e.g. BOE-A-2026-7560)"
    nid, q = m.group(0), norm(str(retro.get("quote") or ""))
    texts = [p.read_text(errors="ignore") for p in (sources.root / "sources").rglob(f"*{nid}*.txt")]
    if not texts and not sources.offline and sources.fetcher is not None:
        try:
            raw = sources.fetcher.get(DAILY_ITEM.format(id=nid))
            texts = [html.unescape(re.sub(r"<[^>]+>", " ", raw))]
        except Exception as e:  # noqa: BLE001
            return False, f"retroactive: cannot fetch {nid}: {e}"
    if not texts:
        return False, f"retroactive: no saved snapshot of amending norm {nid} under sources/ (offline)"
    if any(contains(norm(x), q) for x in texts):
        return True, ""
    return False, f"retroactive.quote not found verbatim in amending norm {nid}"


def check_quotes(r: ParamResult, p: dict, year: int, sources: Sources) -> tuple[list[list[str]], str | None]:
    """Returns (quote groups: primary first, then one per also_source / sub-source; text of the source(s))."""
    src = p["source"]
    year_end = to_date(p.get("effective_to")) or dt.date(year, 12, 31)
    primary = as_list(src.get("quote")) + as_list(src.get("quote_more")) + as_list(src.get("quote_full")) \
        + embedded_quotes(p.get("value"))
    groups: list[list[str]] = [list(primary)]
    primary_text: str | None = None
    extra_texts: list[str] = []

    def verify_against(spec: dict, quotes: list[str], tag: str, is_primary: bool):
        nonlocal primary_text
        if not quotes:
            return
        try:
            st = sources.get(spec)
            expected, _ = pick_version(st, year_end)
            # Retroactivity (CONTRACT: never edit snapshots; pin source.version + `retroactive` block).
            # A later version may be used for an earlier tax year only with a complete `retroactive`
            # block whose `from` covers the start of the tax year.
            pinned = to_date(spec.get("version"))
            pinned_v = [v for v in st.versions if pinned and v.date == pinned]
            if pinned_v and expected.date and pinned > expected.date:
                retro = retro_block(p)
                if retro is None:
                    fail(r, "quote", f"{tag}: source.version {pinned} is later than the version in force at "
                                     f"{year_end} ({expected.date}) and no `retroactive` block justifies it")
                    return
                missing = [k for k in ("from", "by", "clause", "quote") if not retro.get(k)]
                rfrom = to_date(retro.get("from"))
                if missing:
                    fail(r, "retroactive", f"{tag}: retroactive block missing {missing}")
                    return
                if rfrom is None or rfrom > dt.date(year, 1, 1):
                    fail(r, "retroactive", f"{tag}: retroactive.from {retro.get('from')} does not cover tax year {year}")
                    return
                ok_retro, why = check_retro_quote(sources, retro)
                if not ok_retro:
                    fail(r, "retroactive", f"{tag}: {why}")
                    return
                expected = pinned_v[0]
        except SourceError as e:
            if "non-BOE" in str(e):
                warn(r, "quote", f"{tag}: quote not checked ({e})")
            else:
                fail(r, "quote", f"{tag}: {e}")
            return
        if is_primary:
            primary_text = expected.text
        else:
            extra_texts.append(expected.text)
        declared = to_date(spec.get("version"))
        for q in quotes:
            nq = norm(q)
            if contains(expected.text, nq):
                continue
            others = [v for v in st.versions if v is not expected and contains(v.text, nq)]
            if others:
                dates = ", ".join(str(v.date) for v in others)
                fail(r, "quote", f"{tag}: quote only in other version(s) [{dates}], not in the version in force "
                                 f"at {year_end} ({expected.date}): source text changed. {nq[:60]!r}")
            else:
                fail(r, "quote", f"{tag}: quote not in source ({st.label}, version {expected.date}); "
                                 f"{prefix_diag(nq, expected.text)}; quote={nq[:70]!r}")
        if declared and expected.date and declared != expected.date and spec is src:
            warn(r, "version", f"source.version {declared} != version in force at {year_end} ({expected.date})")

    verify_against(src, primary, "source", True)
    for i, a in enumerate(p.get("also_sources") or []):
        if not isinstance(a, dict):
            continue
        aq = as_list(a.get("quote")) + as_list(a.get("quote_more")) + as_list(a.get("quote_full"))
        groups.append(aq)
        verify_against(a, aq, f"also_sources[{i}] {a.get('boe_id', '')}", False)
    for path, item in sub_sources(p.get("value")):
        spec = item["source"]
        iq = as_list(spec.get("quote")) + as_list(spec.get("quote_more")) + as_list(spec.get("quote_full"))
        groups.append(iq)
        if not iq:
            warn(r, "quote", f"{path}.source has no quote")
        verify_against(spec, iq, f"{path}.source", False)
    if extra_texts:
        primary_text = (primary_text or "") + " " + " ".join(extra_texts)
    for q in primary:
        if len(norm(q)) > 400 and "quote_full" not in src:
            warn(r, "quote", f"quote longer than 400 chars ({len(norm(q))}): use quote_full")
            break
    return groups, primary_text


def check_numbers(r: ParamResult, p: dict, groups: list[list[str]], primary_text: str | None, strict: bool):
    """Every number of value / fallback_value must be printed in a quote (12.450,00 / 9,5 / 0.095 <-> 9,5 %).

    Fallbacks, in order: (1) sum of two numbers printed in quotes of DIFFERENT sources (derived, e.g. 5 % + 5 pp):
    accepted with a warning; (2) number found only somewhere in the source text: accepted with a warning,
    a failure with --strict-numbers (small numbers such as 0.05 occur by chance in long articles).
    """
    if p.get("value") is None and "fallback_value" not in p:
        return
    derived = set(as_list(p.get("derived_fields")))
    skip = SKIP_NUMERIC_KEYS | derived
    leaves = numeric_leaves(p.get("value"), skip)
    if "fallback_value" in p:
        leaves += numeric_leaves(p["fallback_value"], skip, "fallback_value")
    if not leaves:
        return
    gsets = [set().union(*[numbers_in(norm(q)) for q in g]) if g else set() for g in groups]
    qpool: set[float] = set().union(*gsets) if gsets else set()
    tpool = numbers_in(primary_text or "")
    missing, weak = [], 0
    for path, x in leaves:
        if x == 0 or number_matches(x, qpool):
            continue
        pair = next(((a, b) for i, ga in enumerate(gsets) for gb in gsets[i + 1:] for a in ga for b in gb
                     if number_matches(x, {round(a + b, 9)})), None)
        if pair:
            warn(r, "number", f"{path}={x:g} is not printed in the source; accepted as sum {pair[0]:g}+{pair[1]:g} "
                              f"of numbers in different sources")
            continue
        if number_matches(x, tpool):
            weak += 1
            if strict:
                missing.append((path, x))
            else:
                warn(r, "number", f"{path}={x:g} found only in the source text, not in any quote")
            continue
        missing.append((path, x))
    r.number_pool = f"{len(leaves)} numbers, {weak} only via source text"
    if missing:
        shown = "; ".join(f"{pa}={x:g}" for pa, x in missing[:6])
        more = f" (+{len(missing) - 6} more)" if len(missing) > 6 else ""
        fail(r, "number", f"{len(missing)} value number(s) not in any quote{'' if strict else ' or source text'}: {shown}{more}")


def verify_param(year: int, area: str, pid: str, p: dict, file: str, sources: Sources, strict: bool = False) -> ParamResult:
    r = ParamResult(year, area, pid, file, p.get("status") if isinstance(p, dict) else None)
    if not isinstance(p, dict):
        fail(r, "fields", "param is not a mapping")
        return r
    check_fields(r, p)
    check_pending(r, p, year)
    if isinstance(p.get("source"), dict):
        null_unknown = p.get("value") is None and p.get("status") == "unknown"
        has_quote = bool(as_list(p["source"].get("quote")) or embedded_quotes(p.get("value")))
        if not (null_unknown and not has_quote):
            groups, text = check_quotes(r, p, year, sources)
            check_numbers(r, p, groups, text, strict)
    return r


# --------------------------------------------------------------------------- loading / git
def load_params(rules_dir: Path) -> list[tuple[int, str, str, dict, Path]]:
    out = []
    for f in sorted(rules_dir.glob("*/*.yaml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        year = int(d.get("year") or f.parent.name)
        area = d.get("area") or f.stem
        for pid, p in (d.get("params") or {}).items():
            out.append((year, area, pid, p, f))
    return out


def git(root: Path, *args: str, check=True) -> str:
    cp = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if check and cp.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {cp.stderr.strip()}")
    return cp.stdout


def changed_param_keys(root: Path, rules_dir: Path, ref: str) -> set[tuple[int, str]]:
    """(year, param id) whose YAML differs from <ref> (new or modified; working tree vs ref)."""
    top = Path(git(root, "rev-parse", "--show-toplevel").strip()).resolve()
    rel = rules_dir.resolve().relative_to(top)
    files = set(git(root, "diff", "--name-only", ref, "--", str(rel)).split())
    files |= set(git(root, "ls-files", "--others", "--exclude-standard", "--", str(rel)).split())
    changed: set[tuple[int, str]] = set()
    for f in sorted(files):
        if not f.endswith(".yaml"):
            continue
        new_path = top / f
        if not new_path.exists():
            continue
        new = yaml.safe_load(new_path.read_text(encoding="utf-8")) or {}
        cp = subprocess.run(["git", "-C", str(top), "show", f"{ref}:{f}"], capture_output=True, text=True)
        old = (yaml.safe_load(cp.stdout) or {}) if cp.returncode == 0 else {}
        old_params = old.get("params") or {}
        year = int(new.get("year") or Path(f).parent.name)
        for pid, p in (new.get("params") or {}).items():
            if pid not in old_params or old_params[pid] != p or (old.get("year") != new.get("year")):
                changed.add((year, pid))
    return changed


def find_root(rules_dir: Path) -> Path:
    for cand in [rules_dir.resolve(), *rules_dir.resolve().parents]:
        if (cand / "sources").is_dir():
            return cand
    return Path.cwd()


# --------------------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--rules", default="data/rules", help="rules directory (default data/rules)")
    ap.add_argument("--root", help="repo root holding sources/ (default: nearest parent of --rules with sources/)")
    ap.add_argument("--offline", action="store_true", help="check against saved snapshots in sources/boe/")
    ap.add_argument("--only-changed-vs", metavar="REF", help="only params whose YAML changed vs this git ref")
    ap.add_argument("--list-changed", action="store_true", help="with --only-changed-vs: print 'year:param' ids and exit")
    ap.add_argument("--strict-numbers", action="store_true",
                    help="a number printed only somewhere in the source text (not in a quote) is a failure")
    ap.add_argument("--json", metavar="OUT", help="write full results as JSON")
    ap.add_argument("--cache-dir", default=str(Path.home() / ".cache" / "autonomo-tax" / "verify_rules"))
    ap.add_argument("--cache-ttl-hours", type=float, default=12.0)
    ap.add_argument("--quiet", "-q", action="store_true", help="only print failures")
    a = ap.parse_args(argv)

    rules_dir = Path(a.rules)
    if not rules_dir.is_dir():
        print(f"error: rules dir not found: {rules_dir}", file=sys.stderr)
        return 2
    root = Path(a.root).resolve() if a.root else find_root(rules_dir)

    params = load_params(rules_dir)
    if a.only_changed_vs:
        try:
            keys = changed_param_keys(root, rules_dir, a.only_changed_vs)
        except RuntimeError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        params = [t for t in params if (t[0], t[2]) in keys]
        if a.list_changed:
            for y, _, pid, _, _ in params:
                print(f"{y}:{pid}")
            return 0
        print(f"[verify_rules] --only-changed-vs {a.only_changed_vs}: {len(params)} changed param(s)")
    elif a.list_changed:
        print("error: --list-changed needs --only-changed-vs", file=sys.stderr)
        return 2

    fetcher = None if a.offline else Fetcher(Path(a.cache_dir), a.cache_ttl_hours)
    sources = Sources(root, a.offline, fetcher)
    mode = "offline" if a.offline else "online"
    results: list[ParamResult] = []
    for year, area, pid, p, f in params:
        try:
            rel = str(f.resolve().relative_to(root))
        except ValueError:
            rel = str(f)
        results.append(verify_param(year, area, pid, p, rel, sources, a.strict_numbers))

    n_fail = sum(r.failed for r in results)
    n_warn = sum(any(x.level == "WARN" for x in r.findings) for r in results)
    rows = [(r.year, r.pid, x.check, x.message) for r in results for x in r.findings if x.level == "FAIL"]
    if rows:
        print(f"\nFAILURES ({len(rows)}):")
        w = max(len(r[1]) for r in rows)
        for y, pid, chk, msg in rows:
            print(f"  FAIL {y} {pid:<{w}}  [{chk}] {msg}")
    if not a.quiet:
        wr = [(r.year, r.pid, x.check, x.message) for r in results for x in r.findings if x.level == "WARN"]
        if wr:
            print(f"\nWarnings ({len(wr)}):")
            for y, pid, chk, msg in wr:
                print(f"  warn {y} {pid}  [{chk}] {msg}")
    print(f"\n[verify_rules] {mode}: {len(results)} params checked, {n_fail} failed, {n_warn} with warnings "
          f"-> {'FAIL' if n_fail else 'OK'}")

    if a.json:
        doc = {
            "mode": mode, "checked": len(results), "failed": n_fail, "warned": n_warn, "ok": n_fail == 0,
            "results": [
                {"year": r.year, "area": r.area, "param": r.pid, "file": r.file, "status": r.status,
                 "ok": not r.failed, "numbers": r.number_pool,
                 "findings": [{"level": x.level, "check": x.check, "message": x.message} for x in r.findings]}
                for r in results
            ],
        }
        Path(a.json).write_text(json.dumps(doc, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return 1 if n_fail else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)

