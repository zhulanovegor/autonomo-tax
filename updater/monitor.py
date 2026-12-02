#!/usr/bin/env python3
"""Auto-update monitor for the autonomo-tax rules.

It NEVER edits data/rules. It polls BOE (consolidated legislation + daily journal)
and PETETE (DGT), compares with a local state file and writes a Russian report
(+ JSON sidecar) for a human to review.

Exit codes: 0 = nothing new, 10 = changes found, 20 = no changes but some
requests failed (coverage incomplete, do not trust the "nothing new").
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import html
import json
import re
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

import httpx
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BOE_API = "https://www.boe.es/datosabiertos/api"
BOE_XML = "https://www.boe.es/diario_boe/xml.php?id="
BOE_TXT = "https://www.boe.es/diario_boe/txt.php?id="
BOE_ACT = "https://www.boe.es/buscar/act.php?id="
PETETE = "https://petete.tributos.hacienda.gob.es/consultas"
DOGV_API = "https://dogv.gva.es/dogv-portal"  # REST backend of the official DOGV portal (Angular front end)
DOGV_LINK = "https://dogv.gva.es/es/resultat-dogv?L=1&signatura="
HOLIDAYS_FILE = HERE / "holidays.yaml"
UA = "autonomo-tax-rules-monitor/1.0 (personal tax-rules watcher; read-only)"
RDL_CODE = "1320"
CONVALIDATION_BUSINESS_DAYS = 30
RDL_TRACK_CALENDAR_DAYS = 60  # track RDLs promulgated at most this long before `until`
DGT_LOOKBACK_DAYS = 45  # PETETE is updated with a lag of weeks

EXIT_OK, EXIT_CHANGES, EXIT_INCOMPLETE = 0, 10, 20


# --------------------------------------------------------------------------- dates
def parse_d(s: str) -> dt.date:
    s = s.strip()
    if re.fullmatch(r"\d{8}", s):
        return dt.date(int(s[:4]), int(s[4:6]), int(s[6:]))
    return dt.date.fromisoformat(s)


def ymd(d: dt.date) -> str:
    return d.strftime("%Y%m%d")


def load_holidays(path: Path = HOLIDAYS_FILE) -> tuple[set[dt.date], set[int]]:
    """National holidays (updater/holidays.yaml, from the yearly BOE resolution of the Direccion General de
    Trabajo) -> (dates, years covered)."""
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    days: set[dt.date] = set()
    for year, rows in (doc.get("holidays") or {}).items():
        for r in rows:
            d = r["date"]
            days.add(d if isinstance(d, dt.date) else dt.date.fromisoformat(str(d)))
    return days, {int(y) for y in (doc.get("holidays") or {})}


_HOL_CACHE: dict = {}


def national_holidays() -> tuple[set[dt.date], set[int]]:
    if "h" not in _HOL_CACHE:
        _HOL_CACHE["h"] = load_holidays()
    return _HOL_CACHE["h"]


def add_business_days(d: dt.date, n: int, holidays=None) -> dt.date:
    """Mon-Fri business days, counting from the day AFTER `d`. With `holidays` (a set of dates) those days are
    skipped too; without it holidays are ignored (legacy behaviour)."""
    holidays = holidays or ()
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() < 5 and d not in holidays:
            n -= 1
    return d


def convalidation_deadline(prom: dt.date) -> dt.date:
    """Art. 86.2 CE (30 days after promulgation), counted as business days = Mon-Fri minus national holidays."""
    return add_business_days(prom, CONVALIDATION_BUSINESS_DAYS, national_holidays()[0])


def rdl_deadline(r: dict) -> str:
    """Holiday-aware deadline of a tracked RDL (computed on the fly for states written by older versions)."""
    return r.get("deadline_holidays") or convalidation_deadline(parse_d(r["promulgacion"])).isoformat()


def daterange(a: dt.date, b: dt.date):
    d = a
    while d <= b:
        yield d
        d += dt.timedelta(days=1)


def as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.casefold()) if unicodedata.category(c) != "Mn")


# --------------------------------------------------------------------------- HTTP
class FetchError(Exception):
    pass


@dataclass
class Resp:
    status_code: int
    text: str
    url: str


def fixture_path(directory: Path, method: str, url: str, data: dict | None) -> Path:
    canon = f"{method} {httpx.URL(url)} {urlencode(sorted((data or {}).items()))}"
    key = hashlib.sha1(canon.encode()).hexdigest()[:16]
    slug = re.sub(r"[^A-Za-z0-9]+", "_", httpx.URL(url).path.strip("/") + "_" + (httpx.URL(url).query.decode() or ""))[-60:]
    return Path(directory) / f"{method.lower()}_{slug}_{key}.json.gz"


class FixtureTransport(httpx.MockTransport):
    """Offline replay of recorded responses. Unknown requests -> 404 and are listed in .misses."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.misses: list[str] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        data = dict(parse_qsl(request.content.decode())) if request.method == "POST" else None
        p = fixture_path(self.directory, request.method, str(request.url), data)
        if not p.exists():
            self.misses.append(f"{request.method} {request.url} {data or ''}")
            return httpx.Response(404, text="fixture missing")
        rec = json.loads(gzip.decompress(p.read_bytes()))
        return httpx.Response(rec["status"], text=rec["text"], headers={"content-type": rec.get("content_type", "text/plain")})


class Http:
    """Polite HTTP client: <= 1/min_interval req/s, retries with backoff, optional fixture recording."""

    def __init__(self, transport=None, min_interval: float = 0.5, retries: int = 3, backoff: float = 2.0,
                 sleep=time.sleep, timeout: float = 30.0, record_dir: Path | None = None):
        self.client = httpx.Client(transport=transport, timeout=timeout, follow_redirects=True,
                                   headers={"User-Agent": UA})
        self.min_interval, self.retries, self.backoff, self.sleep = min_interval, retries, backoff, sleep
        self.record_dir = Path(record_dir) if record_dir else None
        self._last = 0.0
        self.requests = 0

    def _throttle(self):
        if self.min_interval:
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                self.sleep(wait)
            self._last = time.monotonic()

    def _do(self, method: str, url: str, headers=None, data=None) -> Resp:
        err = None
        for attempt in range(self.retries + 1):
            self._throttle()
            self.requests += 1
            try:
                r = self.client.request(method, url, headers=headers, data=data)
            except httpx.TransportError as e:  # timeouts, resets, DNS
                err = repr(e)
            else:
                if r.status_code == 429 or r.status_code >= 500:
                    err = f"HTTP {r.status_code}"
                else:
                    resp = Resp(r.status_code, r.text, url)
                    if self.record_dir:
                        self._record(method, url, data, r)
                    return resp
            if attempt < self.retries:
                self.sleep(self.backoff * (2 ** attempt))
        raise FetchError(f"{method} {url}: {err}")

    def _record(self, method, url, data, r: httpx.Response):
        self.record_dir.mkdir(parents=True, exist_ok=True)
        rec = {"method": method, "url": url, "data": data, "status": r.status_code,
               "content_type": r.headers.get("content-type", ""), "text": r.text}
        fixture_path(self.record_dir, method, url, data).write_bytes(gzip.compress(json.dumps(rec, ensure_ascii=False).encode(), 9))

    def get(self, url: str, accept: str | None = None) -> Resp:
        return self._do("GET", url, headers={"Accept": accept} if accept else None)

    def post_form(self, url: str, data: dict) -> Resp:
        return self._do("POST", url, data=data)


# --------------------------------------------------------------------------- BOE access
def boe_json(http: Http, path: str) -> dict | None:
    """GET a BOE open-data endpoint. None on 404 (no such resource / no BOE that day)."""
    r = http.get(f"{BOE_API}/{path}", accept="application/json")
    if r.status_code == 404:
        return None
    if r.status_code != 200:
        raise FetchError(f"{path}: HTTP {r.status_code}")
    try:
        return json.loads(r.text)
    except ValueError as e:
        raise FetchError(f"{path}: bad JSON ({e})") from e


def fetch_norm_meta(http: Http, boe_id: str) -> dict | None:
    """Metadata of any BOE disposition (also non-consolidated ones) from the xml endpoint."""
    r = http.get(BOE_XML + boe_id)
    if r.status_code == 404:
        return None
    if r.status_code != 200:
        raise FetchError(f"xml {boe_id}: HTTP {r.status_code}")
    root = ET.fromstring(r.text.encode())
    m = root.find("metadatos")
    if m is None:
        return None
    g = lambda k: (m.findtext(k) or "").strip()
    rango = m.find("rango")
    return {
        "id": boe_id, "rango_code": rango.get("codigo") if rango is not None else "",
        "rango": (rango.text or "").strip() if rango is not None else "",
        "numero": g("numero_oficial"), "fecha_disposicion": g("fecha_disposicion"),
        "fecha_publicacion": g("fecha_publicacion"), "titulo": re.sub(r"\s+", " ", g("titulo")),
        "estatus_derogacion": g("estatus_derogacion"), "fecha_derogacion": g("fecha_derogacion"),
        "url": BOE_TXT + boe_id,
    }


def fetch_posteriores(http: Http, boe_id: str) -> list[dict]:
    d = boe_json(http, f"legislacion-consolidada/id/{boe_id}/analisis")
    if not d:
        return []
    out = []
    for item in as_list(d.get("data")):
        for post in as_list((item.get("referencias") or {}).get("posteriores")):
            out.extend(as_list(post.get("posterior")))
    return [{"id": p.get("id_norma", ""), "relacion": (p.get("relacion") or {}).get("texto", ""),
             "texto": re.sub(r"\s+", " ", p.get("texto") or "").strip()} for p in out]


# --------------------------------------------------------------------------- article parsing
SUFFIX = ("bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies|undecies|duodecies|terdecies|quaterdecies|"
          "quindecies|sexdecies|septdecies|octodecies|novodecies|vicies|unvicies|duovicies|tervicies|quatervicies|"
          "quinvicies|sexvicies|septvicies|octovicies|novovicies|tricies")
_NUM = re.compile(rf"(?<![\w.])(\d+)(?:\.[\w\)ºª\.]+)*(?:\s+({SUFFIX})\b)?", re.I)
_MARK = re.compile(
    rf"\b(?P<art>arts?\.|art[ií]culos?)|"
    rf"\b(?P<disp>adicional(?:es)?|transitoria(?:s)?|final(?:es)?|derogatoria(?:s)?)\b", re.I)
_CUT = re.compile(r"\b(?:por|con|en|SE|SU)\s|;|\bdisposici[oó]n(?:es)?\b")
_KIND = {"adicional": "da", "transitoria": "dt", "final": "df", "derogatoria": "dd"}


def article_keys(texto: str) -> set[str]:
    """Extract 'art:101', 'da:67', 'art:163novovicies' ... keys from a BOE 'texto de la modificacion'."""
    keys: set[str] = set()
    marks = list(_MARK.finditer(texto))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(texto)
        seg = texto[m.end():end]
        cut = _CUT.search(seg)
        if cut:
            seg = seg[:cut.start()]
        if m.group("art"):
            kind = "art"
        else:
            kind = _KIND.get(re.sub(r"(es|s)$", "", m.group("disp").lower()))
            if kind is None:
                continue
        # ranges "7 a 9"
        for a, b in re.findall(r"(\d+)\s+a\s+(\d+)\b", seg):
            if 0 < int(b) - int(a) < 30:
                keys.update(f"{kind}:{n}" for n in range(int(a), int(b) + 1))
        for n in _NUM.finditer(seg):
            keys.add(f"{kind}:{n.group(1)}{(n.group(2) or '').lower()}")
    return keys


def ref_key(ref: str, norms: set[str]) -> tuple[str, str | None]:
    """'LIRPF art. 163 novovicies' -> ('LIRPF', 'art:163novovicies'); 'RIVA' -> ('RIVA', None)."""
    parts = ref.split(None, 1)
    norm = parts[0]
    if norm not in norms:
        raise ValueError(f"unknown norm in param_map ref: {ref}")
    if len(parts) == 1:
        return norm, None
    rest = parts[1]
    m = re.match(rf"(?i)(art\.?|da|dt|df|dd)\s*(\d+)\s*({SUFFIX})?", rest)
    if not m:
        raise ValueError(f"cannot parse ref: {ref}")
    kind = "art" if m.group(1).lower().startswith("art") else m.group(1).lower()
    return norm, f"{kind}:{m.group(2)}{(m.group(3) or '').lower()}"


def effects_from_text(texto: str) -> str:
    m = re.search(r"efectos\s+(?:desde|de|a partir d[eel]+)\s+(?:el\s+)?(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})", texto, re.I)
    if m:
        return "с " + m.group(1)
    if re.search(r"con los efectos indicados|con los efectos y en la forma indicada", texto, re.I):
        return "см. текст нормы (разные даты)"
    return ""


# --------------------------------------------------------------------------- config / state
def load_tracked(path: Path) -> dict:
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    names = set(cfg["norms"])
    cfg["_refs"] = []  # (param, norm, key|None, origin)
    for pm in cfg["param_map"]:
        for r in pm["refs"]:
            n, k = ref_key(r, names)
            cfg["_refs"].append((pm["param"], n, k, "tracked.yaml"))
    load_regional(cfg)
    return cfg


def load_regional(cfg: dict):
    """`regional_norms` stays separate from `norms`: state key REG_<CODE> (REG_<CODE>_2 for a second norm of the same
    region), every one mapped to irpf.<code>.<suffix> params ("any change" refs). A region norm whose BOE id is already
    in `norms` (vc -> VC_L13_1997) is not watched twice, only tagged with its region."""
    suffixes = cfg.get("regional_param_suffixes") or []
    by_id = {v["id"]: k for k, v in cfg["norms"].items()}
    cfg["_regional"], cfg["_norm_region"], cfg["_regions"] = {}, {}, {}
    for r in cfg.get("regional_norms") or []:
        code = r["region"]
        cfg["_regions"].setdefault(code, {"name": r.get("region_name") or r["name"], "keys": []})
        if r["id"] in by_id:
            key = by_id[r["id"]]
            cfg["_norm_region"][key] = code
        else:
            key = f"REG_{code.upper()}"
            i = 2
            while key in cfg["_regional"]:
                key, i = f"REG_{code.upper()}_{i}", i + 1
            cfg["_regional"][key] = {"id": r["id"], "name": r["name"], "region": code}
            cfg["_norm_region"][key] = code
        cfg["_regions"][code]["keys"].append(key)
        for suf in suffixes:
            cfg["_refs"].append((f"irpf.{code}.{suf}", key, None, "tracked.yaml:regional_norms"))


def add_rules_refs(cfg: dict, rules_dir: Path) -> int:
    """Augment the param map with real source.boe_id/article found in data/rules/** (read-only)."""
    id2norm = {v["id"]: k for k, v in cfg["norms"].items()}
    id2norm.update({v["id"]: k for k, v in cfg.get("_regional", {}).items()})
    added = 0
    for f in sorted(Path(rules_dir).glob("*/*.yaml")) if Path(rules_dir).exists() else []:
        try:
            doc = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        for pid, p in (doc.get("params") or {}).items():
            src = (p or {}).get("source") or {}
            norm = id2norm.get(src.get("boe_id"))
            mreg = re.match(r"irpf\.([a-z]{2})\.", str(pid))
            if mreg and not norm:  # a regional param without (or with an unknown) boe_id: tie it to its region's norm(s)
                for rk in (cfg.get("_regions", {}).get(mreg.group(1)) or {}).get("keys", []):
                    if not any(r[0] == pid and r[1] == rk for r in cfg["_refs"]):
                        cfg["_refs"].append((pid, rk, None, str(f.relative_to(rules_dir.parent.parent)) if rules_dir.parent.parent in f.parents else str(f)))
                        added += 1
                continue
            if not norm:
                continue
            art = str(src.get("article") or "")
            m = re.search(rf"(?i)\b(art\.?|da|dt|df|dd)\s*(\d+)\s*({SUFFIX})?", art)
            key = None
            if m:
                kind = "art" if m.group(1).lower().startswith("art") else m.group(1).lower()
                key = f"{kind}:{m.group(2)}{(m.group(3) or '').lower()}"
            cfg["_refs"].append((pid, norm, key, str(f.relative_to(rules_dir.parent.parent)) if rules_dir.parent.parent in f.parents else str(f)))
            added += 1
    return added


def empty_state() -> dict:
    return {"version": 1, "last_run": None, "last_until": None, "norms": {}, "norm_meta": {},
            "rdls": {}, "convalidations": {}, "reported_conv": [], "journal": {"done_dates": [], "convalidation_scanned": [], "flagged_ids": []},
            "dgt": {"seen": []}, "dogv": {"done_dates": [], "flagged_ids": []}}


def load_state(path: Path) -> dict:
    if path.exists():
        st = json.loads(path.read_text(encoding="utf-8"))
        base = empty_state()
        base.update(st)
        for k, v in empty_state()["journal"].items():
            base["journal"].setdefault(k, v)
        for k, v in empty_state()["dogv"].items():
            base["dogv"].setdefault(k, v)
        return base
    return empty_state()


# --------------------------------------------------------------------------- run context
@dataclass
class Ctx:
    http: Http
    cfg: dict
    state: dict
    since: dt.date
    until: dt.date
    today: dt.date
    use_dgt: bool = True
    use_dogv: bool = True
    regions: set | None = None  # regional norms to watch (region codes); None = all of tracked.yaml `regional_norms`
    region_status: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    # outputs
    norm_updates: list = field(default_factory=list)
    amendments: list = field(default_factory=list)
    journal_hits: list = field(default_factory=list)
    rdl_events: list = field(default_factory=list)
    other_convalidations: list = field(default_factory=list)
    dgt_new: list = field(default_factory=list)
    dgt_note: str = ""
    dogv_hits: list = field(default_factory=list)
    days_dogv: list = field(default_factory=list)
    days_no_dogv: list = field(default_factory=list)
    days_scanned: list = field(default_factory=list)
    days_no_boe: list = field(default_factory=list)

    def err(self, where: str, e: Exception | str):
        self.errors.append(f"{where}: {e}")


def get_meta(ctx: Ctx, boe_id: str) -> dict | None:
    cache = ctx.state["norm_meta"]
    if boe_id in cache:
        return cache[boe_id]
    try:
        m = fetch_norm_meta(ctx.http, boe_id)
    except (FetchError, ET.ParseError) as e:
        ctx.err(f"meta {boe_id}", e)
        return None
    if m:
        cache[boe_id] = m
    return m


# --------------------------------------------------------------------------- stage 1: tracked norms
def check_norms(ctx: Ctx):
    for key, n in ctx.cfg["norms"].items():
        check_norm(ctx, key, n)
    for key, n in watched_regional(ctx).items():
        check_norm(ctx, key, n, baseline_if_new=True)


def watched_regional(ctx: Ctx) -> dict:
    """Regional norms (tracked.yaml `regional_norms`) selected by --regions, as {state key: norm}."""
    sel = ctx.regions
    return {k: n for k, n in ctx.cfg.get("_regional", {}).items() if sel is None or n["region"] in sel}


def _region_note(ctx: Ctx, key: str, n: dict, status: str, ns: dict | None = None):
    code = n.get("region") or ctx.cfg.get("_norm_region", {}).get(key)
    if code:
        ctx.region_status.setdefault(code, []).append(
            {"region": code, "norm": key, "boe_id": n["id"], "name": n["name"], "status": status,
             "fecha_actualizacion": (ns or {}).get("fecha_actualizacion")})


def check_norm(ctx: Ctx, key: str, n: dict, baseline_if_new: bool = False):
    """Watch one consolidated norm: metadatos fecha_actualizacion + analisis amendments.
    baseline_if_new (regional norms): with no state entry for the norm, only record the current
    fecha_actualizacion and the already known amending ids, report nothing."""
    st = ctx.state
    nid = n["id"]
    region = ctx.cfg.get("_norm_region", {}).get(key)
    ns = st["norms"].get(key)
    fresh = ns is None or ns.get("id") != nid
    baseline = baseline_if_new and fresh
    if fresh:
        ns = {"id": nid, "fecha_actualizacion": None, "known": [], "titulo": ""}
    n_am0, n_up0, ok = len(ctx.amendments), len(ctx.norm_updates), True
    # ---- metadata
    try:
        d = boe_json(ctx.http, f"legislacion-consolidada/id/{nid}/metadatos")
        meta = as_list((d or {}).get("data"))[0] if d else None
    except FetchError as e:
        ctx.err(f"metadatos {key}", e)
        meta, ok = None, False
    if meta:
        ns["titulo"] = meta.get("titulo", "")
        upd = meta.get("fecha_actualizacion", "")
        upd_d = parse_d(upd[:8]) if upd else None
        old = ns.get("fecha_actualizacion")
        if baseline:
            ns["fecha_actualizacion"] = upd or None
        elif upd_d and upd_d <= ctx.until and upd != old:
            if old is not None or ctx.since <= upd_d:
                ctx.norm_updates.append({"norm": key, "id": nid, "name": n["name"], "old": old, "new": upd,
                                         "estatus_derogacion": meta.get("estatus_derogacion"),
                                         "url": BOE_ACT + nid, "region": region})
            ns["fecha_actualizacion"] = upd
    elif ok and (baseline or region):  # 404: a tracked regional id that does not resolve is an error, not "no change"
        ctx.err(f"metadatos {key}", "norm not found in the consolidated legislation API (HTTP 404)")
        ok = False
    # ---- amending norms
    try:
        posts = fetch_posteriores(ctx.http, nid)
    except FetchError as e:
        ctx.err(f"analisis {key}", e)
        ok = False
        if not baseline:
            st["norms"][key] = ns
        _region_note(ctx, key, n, "error", ns)
        return
    if baseline:
        if not ok:  # keep the norm "new" so that the next run baselines it again
            _region_note(ctx, key, n, "error", ns)
            return
        ns["known"] = sorted({p["id"] for p in posts if p["id"]})
        st["norms"][key] = ns
        _region_note(ctx, key, n, "baseline", ns)
        return
    known0 = set(ns["known"])
    known = set(known0)
    min_year = min(ctx.since.year, ctx.until.year)
    for p in posts:
        pid = p["id"]
        if pid in known0:
            continue
        m = None
        # unseen id: fresh state skips old-year ids silently (baseline); otherwise resolve its date
        idy = re.search(r"-(\d{4})-", pid)
        if fresh and idy and int(idy.group(1)) < min_year:
            known.add(pid)
            continue
        if pid.startswith("BOE-"):
            m = get_meta(ctx, pid)
        elif fresh:
            known.add(pid)  # e.g. DOGV decrees: no date source, cannot tell if new -> baseline only
            continue
        pub = parse_d(m["fecha_publicacion"]) if m and m.get("fecha_publicacion") else None
        if pub and pub > ctx.until:
            continue  # newer than the replay window: stays unknown, reported by a later run
        # RDL pending tracker registration (even for RDLs published before `since`)
        if m and m["rango_code"] == RDL_CODE:
            register_rdl(ctx, m, key, p)
        if pub and fresh and pub < ctx.since:
            known.add(pid)
            continue
        known.add(pid)
        keys = article_keys(p["texto"])
        if m and m["rango_code"] == RDL_CODE and m["numero"] in st["rdls"]:
            rp = st["rdls"][m["numero"]]
            rp["params"] = sorted(set(rp.get("params", [])) | {x["param"] for x in params_for(ctx, key, keys)})
        ctx.amendments.append({
            "norm": key, "norm_id": nid, "norm_name": n["name"], "id": pid, "relacion": p["relacion"],
            "texto": p["texto"], "efectos": effects_from_text(p["texto"]), "keys": sorted(keys),
            "titulo": (m or {}).get("titulo", ""), "rango": (m or {}).get("rango", ""),
            "numero": (m or {}).get("numero", ""),
            "fecha_publicacion": pub.isoformat() if pub else None,
            "fecha_disposicion": parse_d(m["fecha_disposicion"]).isoformat() if m and m.get("fecha_disposicion") else None,
            "url": BOE_TXT + pid, "url_norm": BOE_ACT + nid,
            "rdl_key": (m["numero"] if m and m["rango_code"] == RDL_CODE else None),
            "region": region,
        })
    ns["known"] = sorted(known)
    st["norms"][key] = ns
    status = "amended" if len(ctx.amendments) > n_am0 else "updated" if len(ctx.norm_updates) > n_up0 else ("error" if not ok else "unchanged")
    _region_note(ctx, key, n, status, ns)


# --------------------------------------------------------------------------- stage 2: RDL tracker
def register_rdl(ctx: Ctx, meta: dict, norm_key: str, post: dict):
    prom = parse_d(meta["fecha_disposicion"])
    if (ctx.until - prom).days > RDL_TRACK_CALENDAR_DAYS:
        return
    rdls = ctx.state["rdls"]
    k = meta["numero"]  # e.g. 43/2026
    r = rdls.get(k)
    if r is None:
        deadline = add_business_days(prom, CONVALIDATION_BUSINESS_DAYS)  # legacy: holidays ignored
        r = {"key": k, "id": meta["id"], "titulo": meta["titulo"], "promulgacion": prom.isoformat(),
             "publicacion": meta["fecha_publicacion"] and parse_d(meta["fecha_publicacion"]).isoformat(),
             "deadline": deadline.isoformat(), "deadline_holidays": convalidation_deadline(prom).isoformat(),
             "status": "pending", "norms": [], "params": [], "resolution_id": None,
             "resolved_on": None, "boe_derogacion": meta.get("estatus_derogacion"), "url": BOE_TXT + meta["id"]}
        rdls[k] = r
    if norm_key not in r["norms"]:
        r["norms"].append(norm_key)
    r.setdefault("deadline_holidays", convalidation_deadline(prom).isoformat())
    r.setdefault("params", [])


def apply_convalidation(ctx: Ctx, rkey: str, conv: dict):
    r = ctx.state["rdls"].get(rkey)
    if r and r["status"] in ("pending", "overdue", "unverified"):
        old = r["status"]
        r["status"] = conv["status"]
        r["resolution_id"] = conv["resolution_id"]
        r["resolved_on"] = conv["published"]
        ctx.rdl_events.append({"rdl": rkey, "event": conv["status"], "from": old, "resolution_id": conv["resolution_id"],
                               "published": conv["published"], "titulo": r["titulo"], "url": r["url"],
                               "resolution_url": BOE_TXT + conv["resolution_id"]})


def evaluate_rdl_windows(ctx: Ctx, coverage_start: dt.date | None):
    for k, r in ctx.state["rdls"].items():
        if r["status"] not in ("pending", "unverified") or ctx.today <= parse_d(rdl_deadline(r)):
            continue
        pub = parse_d(r["publicacion"] or r["promulgacion"])
        if coverage_start is not None and coverage_start <= pub:
            if r["status"] != "overdue":
                r["status"] = "overdue"
                ctx.rdl_events.append({"rdl": k, "event": "overdue", "from": "pending", "deadline": rdl_deadline(r),
                                       "titulo": r["titulo"], "url": r["url"]})
        else:
            r["status"] = "unverified"  # the whole window was not covered by the journal scan: cannot tell


# --------------------------------------------------------------------------- stage 3: BOE journal
_CONV = re.compile(r"acuerdo de (convalidaci[oó]n|derogaci[oó]n)", re.I)
_RDL = re.compile(r"Real Decreto-ley\s+(\d+)/(\d{4})")


def iter_items(node, sec):
    if isinstance(node, dict):
        if "identificador" in node and "titulo" in node:
            yield node
            return
        for v in node.values():
            yield from iter_items(v, sec)
    elif isinstance(node, list):
        for v in node:
            yield from iter_items(v, sec)


def sumario_items(d: dict):
    sm = (d.get("data") or {}).get("sumario") or {}
    for diario in as_list(sm.get("diario")):
        for sec in as_list(diario.get("seccion")):
            code, name = str(sec.get("codigo")), sec.get("nombre", "")
            for dep in as_list(sec.get("departamento")):
                dname = dep.get("nombre", "") if isinstance(dep, dict) else ""
                for it in iter_items(dep, code):
                    yield code, name, dname, it


def compile_keywords(cfg):
    return [(k["label"], re.compile(fold(k["pattern"])), bool(k.get("strong"))) for k in cfg["journal_keywords"]]


def scan_day(ctx: Ctx, day: dt.date, kw, flag: bool):
    """Returns False when the request failed. Flags keyword hits (if `flag`) and collects convalidations."""
    try:
        d = boe_json(ctx.http, f"boe/sumario/{ymd(day)}")
    except FetchError as e:
        ctx.err(f"sumario {day}", e)
        return False
    if d is None:
        ctx.days_no_boe.append(day.isoformat())
        return True
    ctx.days_scanned.append(day.isoformat())
    flagged = set(ctx.state["journal"]["flagged_ids"])
    sections = set(ctx.cfg["journal_sections"])
    for code, sname, dname, it in sumario_items(d):
        title = re.sub(r"\s+", " ", it["titulo"]).strip()
        if _CONV.search(title) and "congreso" in fold(title):
            status = "convalidated" if "convalid" in fold(title) else "derogated"
            for num, year in _RDL.findall(title):
                ctx.state["convalidations"][f"{num}/{year}"] = {
                    "status": status, "resolution_id": it["identificador"], "published": day.isoformat()}
            continue
        if not flag or code not in sections or it["identificador"] in flagged:
            continue
        f = fold(title)
        hits = [(lab, strong) for lab, rx, strong in kw if rx.search(f)]
        if not hits:
            continue
        in_i = code == "1"
        counts = in_i or any(s for _, s in hits)
        ctx.journal_hits.append({
            "id": it["identificador"], "date": day.isoformat(), "section": sname, "dept": dname, "title": title,
            "matches": [h for h, _ in hits], "priority": "высокий" if in_i else ("средний" if counts else "низкий"),
            "counts": counts, "url": BOE_TXT + it["identificador"]})
        flagged.add(it["identificador"])
    ctx.state["journal"]["flagged_ids"] = sorted(flagged)
    return True


def scan_journal(ctx: Ctx):
    kw = compile_keywords(ctx.cfg)
    j = ctx.state["journal"]
    done, conv_done = set(j["done_dates"]), set(j["convalidation_scanned"])
    last = min(ctx.until, ctx.today)
    for day in daterange(ctx.since, last):
        if ymd(day) in done:
            continue
        ok = scan_day(ctx, day, kw, flag=True)
        if ok and day < ctx.today:  # today's journal may still be incomplete
            done.add(ymd(day))
            conv_done.add(ymd(day))
    # back-fill: pending RDLs published before `since` may have been convalidated before `since`
    for r in ctx.state["rdls"].values():
        if r["status"] != "pending" or parse_d(rdl_deadline(r)) < ctx.since:
            continue  # window already closed before `since`: cannot be verified, see evaluate_rdl_windows
        pub = parse_d(r["publicacion"] or r["promulgacion"])
        if pub >= ctx.since:
            continue
        for day in daterange(pub, ctx.since - dt.timedelta(days=1)):
            if ymd(day) in done or ymd(day) in conv_done or day >= ctx.today:
                continue
            if scan_day(ctx, day, kw, flag=False):
                conv_done.add(ymd(day))
    j["done_dates"], j["convalidation_scanned"] = sorted(done), sorted(conv_done)
    covered = sorted(done | conv_done)
    return parse_d(covered[0]) if covered else None


def apply_convalidations(ctx: Ctx):
    for k, conv in ctx.state["convalidations"].items():
        if k in ctx.state["rdls"]:
            apply_convalidation(ctx, k, conv)
        elif conv["resolution_id"] not in ctx.state["reported_conv"]:
            ctx.state["reported_conv"].append(conv["resolution_id"])
            if ctx.since.isoformat() <= conv["published"] <= ctx.until.isoformat():
                ctx.other_convalidations.append({"rdl": k, **conv})


# --------------------------------------------------------------------------- stage 4: DGT (PETETE)
def parse_petete(html_text: str) -> tuple[int | None, list[dict]]:
    total = re.search(r'updateNumResults\("\d",\s*"(\d+)"\)', html_text)
    rows = []
    for m in re.finditer(r'<td id="doc_(\d+)".*?</td>', html_text, re.S):
        block = m.group(0)
        num = re.search(r'NUM-CONSULTA"><strong>\s*([^<]+?)\s*</strong>', block)
        hechos = re.search(r'class="DESCRIPCION-HECHOS">(.*?)</span>', block, re.S)
        cuest = re.search(r'class="CUESTION-PLANTEADA"><i>(.*?)</i>', block, re.S)
        clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
        if num:
            rows.append({"id": num.group(1), "hechos": clean(hechos.group(1) if hechos else "")[:300],
                         "cuestion": clean(cuest.group(1) if cuest else "")[:300]})
    return (int(total.group(1)) if total else None), rows


def check_dgt(ctx: Ctx, pages: int = 3):
    """Best-effort: PETETE has a form POST endpoint (/do/search) that is not a documented API."""
    seen = set(ctx.state["dgt"]["seen"])
    start = ctx.since - dt.timedelta(days=DGT_LOOKBACK_DAYS)
    rng = f"{start:%d/%m/%Y}..{ctx.until:%d/%m/%Y}"
    ok_any = False
    for kwd in ctx.cfg["dgt_keywords"]:
        for page in range(1, pages + 1):
            data = {"type2": "on", "NMCMP_6": "FreeText", "VLCMP_6": kwd, "OPCMP_6": ".Y",
                    "NMCMP_2": "FECHA-SALIDA", "VLCMP_2": rng, "OPCMP_2": ".Y", "tab": "2", "page": str(page)}
            try:
                r = ctx.http.post_form(f"{PETETE}/do/search", data)
            except FetchError as e:
                ctx.err(f"PETETE '{kwd}'", e)
                break
            if r.status_code != 200:
                ctx.err(f"PETETE '{kwd}'", f"HTTP {r.status_code}")
                break
            total, rows = parse_petete(r.text)
            ok_any = ok_any or total is not None or "no devuelve resultados" in r.text
            for row in rows:
                if row["id"] not in seen:
                    seen.add(row["id"])
                    ctx.dgt_new.append({**row, "keyword": kwd, "url": f"{PETETE}/?num_consulta={row['id']}"})
            if not rows or page * 20 >= (total or 0):
                break
    ctx.state["dgt"]["seen"] = sorted(seen)
    ctx.dgt_note = (f"Запрос к PETETE (POST /consultas/do/search, только вопросы-vinculantes), даты {rng}. "
                    "Это не документированный API, а форма сайта; база PETETE обновляется с лагом в недели.") if ok_any else \
        "PETETE недоступен или формат ответа изменился: проверка DGT пропущена."


# --------------------------------------------------------------------------- stage 5: DOGV (Comunitat Valenciana)
def compile_dogv_keywords(cfg):
    return [(k["label"], re.compile(fold(k["pattern"])), list(k.get("params") or [])) for k in cfg.get("dogv_keywords", [])]


def scan_dogv_day(ctx: Ctx, day: dt.date, kw) -> bool:
    """One request per day: GET dogv-portal/dogv?lang=es&date=YYYY-MM-DD returns every edition (ordinary + bis).
    Days without a DOGV answer 200 with null fields. Returns False on a failed request."""
    try:
        r = ctx.http.get(f"{DOGV_API}/dogv?lang=es&date={day.isoformat()}", accept="application/json")
        if r.status_code != 200:
            raise FetchError(f"HTTP {r.status_code}")
        d = json.loads(r.text)
    except (FetchError, ValueError) as e:
        ctx.err(f"DOGV {day}", e)
        return False
    items = d.get("disposiciones")
    if not items:
        ctx.days_no_dogv.append(day.isoformat())
        return True
    ctx.days_dogv.append(day.isoformat())
    flagged = set(ctx.state["dogv"]["flagged_ids"])
    for it in items:
        sig = it.get("codigoInsercion") or str(it.get("id"))
        if sig in flagged or it.get("borrador"):
            continue
        title = re.sub(r"\s+", " ", it.get("titulo") or "").strip()
        f = fold(title)
        hits = [(lab, ps) for lab, rx, ps in kw if rx.search(f)]
        if not hits:
            continue
        sec = (it.get("seccion") or {}).get("descripcion", "")
        ctx.dogv_hits.append({
            "id": sig, "dogv_id": it.get("id"), "dogv_num": (d.get("cabecera") or {}).get("numeroDogv"),
            "date": day.isoformat(), "section": sec, "dept": it.get("organismo", ""), "title": title,
            "matches": [h for h, _ in hits], "params": sorted({p for _, ps in hits for p in ps}),
            "priority": "высокий" if sec.startswith("I.") else "средний",
            "url": DOGV_LINK + sig, "url_pdf": ("https://dogv.gva.es" + it["urlPdf"]) if it.get("urlPdf") else None})
        flagged.add(sig)
    ctx.state["dogv"]["flagged_ids"] = sorted(flagged)
    return True


def scan_dogv(ctx: Ctx):
    kw = compile_dogv_keywords(ctx.cfg)
    done = set(ctx.state["dogv"]["done_dates"])
    for day in daterange(ctx.since, min(ctx.until, ctx.today)):
        if ymd(day) in done:
            continue
        if scan_dogv_day(ctx, day, kw) and day < ctx.today:  # today's DOGV may still get a bis edition
            done.add(ymd(day))
    ctx.state["dogv"]["done_dates"] = sorted(done)


# --------------------------------------------------------------------------- param mapping
def params_for(ctx: Ctx, norm: str, keys: set[str]) -> list[dict]:
    """Params linked to a change. keys parsed but none tracked -> []; no keys parsed -> every param of the norm."""
    out: dict[str, dict] = {}
    refs = [r for r in ctx.cfg["_refs"] if r[1] == norm]
    for pid, n, k, origin in refs:
        if k is None or k in keys:
            out.setdefault(pid, {"param": pid, "why": "точное совпадение статьи" if k else "изменена норма целиком", "origins": set()})["origins"].add(origin)
    if not keys:
        for pid, n, k, origin in refs:
            out.setdefault(pid, {"param": pid, "why": "статьи не распознаны в тексте: проверить вручную", "origins": set()})["origins"].add(origin)
    return [{**v, "origins": sorted(v["origins"])} for v in out.values()]


def review_items(ctx: Ctx) -> list[dict]:
    items = []
    for a in ctx.amendments:
        ps = params_for(ctx, a["norm"], set(a["keys"]))
        a["params"] = [p["param"] for p in ps]
        for p in ps:
            items.append({**p, "norm": a["norm"], "change_id": a["id"], "change": f"{a['rango']} {a['numero']}".strip() or a["id"],
                          "texto": a["texto"]})
    for u in ctx.norm_updates:
        u["params_all"] = sorted({p for p, n, k, o in ctx.cfg["_refs"] if n == u["norm"]})
    return items


# --------------------------------------------------------------------------- report
STATUS_RU = {"pending": "ожидает конвалидации", "convalidated": "конвалидирован", "derogated": "НЕ конвалидирован (отменён Конгрессом)",
             "overdue": "ПРОСРОЧЕНО: 30 рабочих дней прошли, акта о конвалидации не найдено",
             "unverified": "не проверено (окно закрылось до начала мониторинга)"}


def md_escape(s: str) -> str:
    return s.replace("|", "\\|")


def render_amendments(ctx: Ctx, L: list, amendments: list):
    ap = L.append
    by_id: dict[str, list] = {}
    for a in amendments:
        by_id.setdefault(a["id"], []).append(a)
    for pid, group in sorted(by_id.items(), key=lambda kv: (kv[1][0]["fecha_publicacion"] or "", kv[0])):
        a0 = group[0]
        ap(f"#### [{pid}]({a0['url']}) — {a0['rango']} {a0['numero']}".rstrip())
        ap("")
        if a0["titulo"]:
            ap(f"> {a0['titulo']}")
            ap("")
        ap(f"Опубликовано: {a0['fecha_publicacion'] or 'н/д'}; принято: {a0['fecha_disposicion'] or 'н/д'}.")
        if a0["rdl_key"]:
            r = ctx.state["rdls"].get(a0["rdl_key"])
            if r:
                ap(f"Статус RDL: {STATUS_RU.get(r['status'], r['status'])} (срок конвалидации: до {rdl_deadline(r)}).")
        ap("")
        for a in group:
            ap(f"- **{a['norm']}** ([{a['norm_name']}]({a['url_norm']})): {a['relacion']} {a['texto']}")
            if a["efectos"]:
                ap(f"  - Эффекты: {a['efectos']}")
            ap(f"  - Распознанные статьи: {', '.join(a['keys']) or 'не распознаны'}; затронутые param id: "
               f"{', '.join(a.get('params', [])) or '—'}")
        ap("")


REGION_STATUS_RU = {"baseline": "базовая линия записана (первый запуск, без отчёта об истории)", "unchanged": "без изменений",
                    "amended": "НОВЫЕ изменяющие нормы", "updated": "обновлён консолидированный текст", "error": "ОШИБКА запроса",
                    "not_checked": "не проверялся (--regions)"}
_REGION_RANK = ["error", "amended", "updated", "baseline", "unchanged", "not_checked"]


def region_rows(ctx: Ctx) -> list[dict]:
    """One row per region of tracked.yaml `regional_norms` (a region with several norms: the most important status)."""
    rows = []
    for code, info in (ctx.cfg.get("_regions") or {}).items():
        notes = ctx.region_status.get(code, [])
        status = min((x["status"] for x in notes), key=_REGION_RANK.index) if notes else "not_checked"
        keys = info["keys"]
        norms = [{"norm": k, "boe_id": (ctx.cfg["norms"].get(k) or ctx.cfg["_regional"].get(k))["id"]} for k in keys]
        fechas = [x["fecha_actualizacion"] for x in notes if x["fecha_actualizacion"]]
        rows.append({"region": code, "name": info["name"], "norms": norms, "status": status,
                     "fecha_actualizacion": max(fechas) if fechas else None,
                     "amendments": [a["id"] for a in ctx.amendments if a.get("region") == code],
                     "params": sorted({p for p, n, k, o in ctx.cfg["_refs"] if n in keys})})
    return rows


def render_regions(ctx: Ctx, L: list):
    ap = L.append
    ap("## Регионы")
    ap("")
    rows = region_rows(ctx)
    if not rows:
        ap("Региональные нормы не заданы (`regional_norms` в `tracked.yaml`).")
        ap("")
        return
    ap("Консолидированные налоговые законы автономных сообществ (тот же механизм, что у государственных норм: "
       "`fecha_actualizacion` + раздел «Análisis»). Изменения привязаны к `irpf.<код>.*`. "
       "Если у региона ещё не было записи в state, первый запуск только фиксирует текущую `fecha_actualizacion` и известные акты (без отчёта об истории).")
    ap("")
    ap("| Регион | Норма (BOE id) | fecha_actualizacion | Статус |")
    ap("|---|---|---|---|")
    for r in rows:
        ids = ", ".join(f"[{n['boe_id']}]({BOE_ACT + n['boe_id']})" for n in r["norms"])
        f = r["fecha_actualizacion"] or "—"
        ap(f"| {r['region']} {r['name']} | {ids} | {f[:8] if f != '—' else f} | {REGION_STATUS_RU[r['status']]} |")
    ap("")
    reg_am = [a for a in ctx.amendments if a.get("region")]
    reg_up = [u for u in ctx.norm_updates if u.get("region")]
    if reg_am:
        ap("### Новые изменяющие нормы по регионам")
        ap("")
        render_amendments(ctx, L, reg_am)
    if reg_up:
        ap("### Обновлены консолидированные тексты (регионы)")
        ap("")
        for u in reg_up:
            ap(f"- {u['region']}: [{u['norm']}]({u['url']}) {u['name']}: fecha_actualizacion {u['old'] or '(первый запуск)'} → {u['new']}")
        ap("")
    if not reg_am and not reg_up:
        ap("Новых изменений по регионам нет.")
        ap("")


def build_report(ctx: Ctx, review: list[dict], exit_code: int) -> str:
    L: list[str] = []
    ap = L.append
    n_counted = sum(1 for h in ctx.journal_hits if h["counts"])
    ap(f"# Монитор правил autonomo-tax: отчёт {ctx.today.isoformat()}")
    ap("")
    ap(f"Период: {ctx.since.isoformat()} .. {ctx.until.isoformat()}. Код выхода: {exit_code} "
       f"({'ничего нового' if exit_code == 0 else 'найдены изменения' if exit_code == 10 else 'изменений нет, но были ошибки запросов'}).")
    ap("")
    ap(f"- Новых изменяющих норм по отслеживаемым законам: **{len(ctx.amendments)}**")
    ap(f"- Обновлений консолидированных текстов: **{len(ctx.norm_updates)}**")
    ap(f"- Из них по региональным законам (раздел «Регионы»): новых изменяющих норм **{sum(1 for a in ctx.amendments if a.get('region'))}**, "
       f"обновлений текстов **{sum(1 for u in ctx.norm_updates if u.get('region'))}**")
    ap(f"- Публикаций в BOE по ключевым словам: **{len(ctx.journal_hits)}** (из них учитываемых: {n_counted})")
    ap(f"- Публикаций в DOGV по ключевым словам: **{len(ctx.dogv_hits)}**")
    ap(f"- События по RDL: **{len(ctx.rdl_events)}**; новых по DGT (справочно): **{len(ctx.dgt_new)}**")
    ap(f"- Ошибок запросов: **{len(ctx.errors)}**")
    ap("")
    ap("Монитор ничего не меняет в `data/rules`: это список для ручной проверки. Порядок применения: см. `updater/README.md`.")
    ap("")
    ap("## Что изменилось")
    ap("")
    ap("### Новые изменяющие нормы (BOE, раздел «Análisis» консолидированного текста)")
    ap("")
    state_am = [a for a in ctx.amendments if not a.get("region")]
    if not state_am:
        ap("Нет новых.")
    render_amendments(ctx, L, state_am)
    state_up = [u for u in ctx.norm_updates if not u.get("region")]
    if state_up:
        ap("### Обновлены консолидированные тексты")
        ap("")
        for u in state_up:
            ap(f"- [{u['norm']}]({u['url']}) {u['name']}: fecha_actualizacion {u['old'] or '(первый запуск)'} → {u['new']}")
        ap("")
    ap("### BOE: публикации по ключевым словам")
    ap("")
    if not ctx.journal_hits:
        ap("Нет новых.")
    else:
        ap("| Дата | Приоритет | Раздел | Заголовок | Совпадения |")
        ap("|---|---|---|---|---|")
        for h in sorted(ctx.journal_hits, key=lambda h: (h["date"], h["id"])):
            ap(f"| {h['date']} | {h['priority']} | {md_escape(h['section'][:30])} | [{h['id']}]({h['url']}) {md_escape(h['title'][:200])} | {', '.join(h['matches'])} |")
    ap("")
    if ctx.other_convalidations:
        ap("Прочие акты Конгресса о конвалидации RDL (не затрагивают отслеживаемые нормы): " +
           ", ".join(f"RDL {c['rdl']} ({'конвалидирован' if c['status'] == 'convalidated' else 'отменён'})" for c in ctx.other_convalidations))
        ap("")
    ap("### DOGV (Comunitat Valenciana)")
    ap("")
    if not ctx.use_dogv:
        ap("Проверка DOGV отключена.")
    elif not ctx.dogv_hits:
        ap("Нет новых.")
    else:
        ap("| Дата | Приоритет | Раздел | Заголовок | Совпадения | param ids |")
        ap("|---|---|---|---|---|---|")
        for h in sorted(ctx.dogv_hits, key=lambda h: (h["date"], h["id"])):
            ap(f"| {h['date']} | {h['priority']} | {md_escape(h['section'][:30])} | [{h['id']}]({h['url']}) {md_escape(h['title'][:200])} | "
               f"{', '.join(h['matches'])} | {', '.join('`' + p + '`' for p in h['params'])} |")
    ap("")
    ap("### DGT (PETETE), справочно, на код выхода не влияет")
    ap("")
    ap(ctx.dgt_note or "Проверка DGT отключена.")
    ap("")
    if ctx.dgt_new:
        for d in ctx.dgt_new[:25]:
            ap(f"- [{d['id']}]({d['url']}) (ключ «{d['keyword']}»): {(d['cuestion'] or d['hechos'])[:220]}")
        if len(ctx.dgt_new) > 25:
            ap(f"- ... и ещё {len(ctx.dgt_new) - 25} (полный список в JSON-файле отчёта)")
        ap("")
    render_regions(ctx, L)
    ap("## Что проверить в data/rules (param ids)")
    ap("")
    if not review:
        ap("Нет param id, связанных с новыми изменениями.")
    else:
        ap("| param id | Изменения (норма: акт) | Причина | Откуда связь |")
        ap("|---|---|---|---|")
        grouped: dict[str, dict] = {}
        for r in review:
            g = grouped.setdefault(r["param"], {"chg": [], "why": set(), "origins": set()})
            c = f"{r['norm']}: [{r['change']}]({BOE_TXT + r['change_id']})"
            if c not in g["chg"]:
                g["chg"].append(c)
            g["why"].add(r["why"])
            g["origins"].update(r["origins"])
        for pid, g in sorted(grouped.items()):
            ap(f"| `{pid}` | {'; '.join(g['chg'])} | {'; '.join(sorted(g['why']))} | {', '.join(sorted(g['origins']))} |")
        ap("")
        ap("Для каждого param: открыть первоисточник, обновить `value`, `source.quote`, `effective_from/to`, `status` "
           "(для непроголосованного RDL — `pending_convalidation`), прогнать тесты.")
    unmapped = [a for a in ctx.amendments if not a.get("params")]
    if unmapped:
        ap("")
        ap("Изменения без связанных param id (статьи не отслеживаются; прочитать текст и решить, нужен ли новый param или запись в kb/): " +
           "; ".join(f"{a['norm']} {a['rango']} {a['numero']} ({a['id']}): {', '.join(a['keys']) or 'без статей'}".replace("  ", " ") for a in unmapped))
    for u in ctx.norm_updates:
        if not any(a["norm"] == u["norm"] for a in ctx.amendments):
            note = ctx.cfg.get("norm_notes", {}).get(u["norm"])
            ap("")
            ap(f"- {u['norm']}: текст обновлён без нового изменяющего акта в разборе. Param ids для беглой проверки: "
               f"{', '.join(f'`{p}`' for p in u.get('params_all', [])) or 'нет'}{('; ' + note) if note else ''}")
    ap("")
    ap("## Статус RDL")
    ap("")
    rd = sorted(ctx.state["rdls"].values(), key=lambda r: r["promulgacion"], reverse=True)
    active = [r for r in rd if r["status"] in ("pending", "overdue", "derogated") or any(e["rdl"] == r["key"] for e in ctx.rdl_events)]
    if not active:
        ap("Нет RDL, ожидающих конвалидации.")
    else:
        ap("| RDL | Принят | Крайний срок (30 раб. дней, с праздниками) | Статус | Затрагивает | Акт Конгресса |")
        ap("|---|---|---|---|---|---|")
        for r in active:
            res = f"[{r['resolution_id']}]({BOE_TXT + r['resolution_id']}) ({r['resolved_on']})" if r["resolution_id"] else "—"
            ap(f"| [{r['key']}]({r['url']}) | {r['promulgacion']} | {rdl_deadline(r)} | {STATUS_RU.get(r['status'], r['status'])} | {', '.join(r['norms'])} | {res} |")
    unv = [r["key"] for r in rd if r["status"] == "unverified"]
    if unv:
        ap("")
        ap("Не проверено (30 рабочих дней истекли до начала покрытия журнала; сверьте вручную в консолидированном тексте): " + ", ".join(unv))
    ap("")
    ap("Срок = 30 рабочих дней после promulgación (пн-пт, без национальных праздников из `updater/holidays.yaml`, "
       "источник: ежегодная Resolución de la Dirección General de Trabajo в BOE; праздники автономных сообществ не учитываются). "
       "Допущение: Congreso считает 30 дней art. 86 CE рабочими днями (art. 90 Reglamento del Congreso: «días hábiles»); "
       "если считать календарными днями, срок наступит раньше. "
       "Акт о конвалидации/отмене ищется в разделе III BOE («Resolución ... del Congreso de los Diputados ... Acuerdo de convalidación/derogación»).")
    ap("")
    ap("## Покрытие и ошибки")
    ap("")
    ap(f"- Просмотрено номеров BOE: {len(ctx.days_scanned)}; дней без выпуска (404): {len(ctx.days_no_boe)}.")
    if ctx.use_dogv:
        ap(f"- Просмотрено дней DOGV: {len(ctx.days_dogv)}; дней без выпуска: {len(ctx.days_no_dogv)}.")
    if ctx.errors:
        for e in ctx.errors:
            ap(f"- ОШИБКА: {e}")
    else:
        ap("- Ошибок нет.")
    ap("")
    return "\n".join(L)


def unique_path(directory: Path, stem: str, ext: str) -> Path:
    p = directory / f"{stem}{ext}"
    i = 2
    while p.exists():
        p = directory / f"{stem}_{i}{ext}"
        i += 1
    return p


# --------------------------------------------------------------------------- orchestration
def run(ctx: Ctx) -> tuple[int, str, dict]:
    check_norms(ctx)
    cov = scan_journal(ctx)
    apply_convalidations(ctx)
    evaluate_rdl_windows(ctx, cov)
    if ctx.use_dogv:
        scan_dogv(ctx)
    if ctx.use_dgt:
        check_dgt(ctx)
    review = review_items(ctx)
    counted_hits = [h for h in ctx.journal_hits if h["counts"]]
    changes = bool(ctx.amendments or ctx.norm_updates or counted_hits or ctx.rdl_events or ctx.dogv_hits)
    code = EXIT_CHANGES if changes else (EXIT_INCOMPLETE if ctx.errors else EXIT_OK)
    ctx.state["last_run"] = ctx.today.isoformat()
    ctx.state["last_until"] = ctx.until.isoformat()
    report = build_report(ctx, review, code)
    sidecar = {
        "generated": ctx.today.isoformat(), "since": ctx.since.isoformat(), "until": ctx.until.isoformat(),
        "exit_code": code, "amendments": ctx.amendments, "norm_updates": ctx.norm_updates,
        "journal_hits": ctx.journal_hits, "rdl_events": ctx.rdl_events,
        "rdl_status": list(ctx.state["rdls"].values()), "review_params": review,
        "dgt_new": ctx.dgt_new, "errors": ctx.errors, "days_scanned": ctx.days_scanned, "days_no_boe": ctx.days_no_boe,
        "dogv_hits_raw": ctx.dogv_hits, "days_dogv": ctx.days_dogv, "days_no_dogv": ctx.days_no_dogv,
        **downstream(ctx),
    }
    return code, report, sidecar


SIDECAR_SCHEMA_VERSION = 2


def rdl_affected_params(ctx: Ctx, rkey: str) -> list[str]:
    r = ctx.state["rdls"].get(rkey) or {}
    ps = set(r.get("params") or [])
    for a in ctx.amendments:
        if a.get("rdl_key") == rkey:
            ps.update(a.get("params", []))
    if not ps:  # state written before params were stored: every param of the amended norms
        ps = {p for p, n, k, o in ctx.cfg["_refs"] if n in (r.get("norms") or [])}
    return sorted(ps)


def downstream(ctx: Ctx) -> dict:
    """Stable block for the downstream "proposal" step (see updater/README.md, «JSON sidecar»)."""
    changed = [{"boe_id": a["norm_id"], "amending_id": a["id"], "text": a["texto"], "params": list(a.get("params", [])),
                "norm": a["norm"], "date": a["fecha_publicacion"], "rdl": a["rdl_key"], "articles": list(a["keys"]),
                "url": a["url"], "region": a.get("region")} for a in ctx.amendments]
    amended = {a["norm"] for a in ctx.amendments}
    for u in ctx.norm_updates:  # consolidated text changed without a new amending act in the analysis
        if u["norm"] not in amended:
            changed.append({"boe_id": u["id"], "amending_id": None, "text": "", "params": list(u.get("params_all", [])),
                            "norm": u["norm"], "date": parse_d(u["new"][:8]).isoformat() if u.get("new") else None,
                            "rdl": None, "articles": [], "url": u["url"], "region": u.get("region")})
    boe_hits = [{"id": h["id"], "date": h["date"], "title": h["title"], "section": h["section"], "priority": h["priority"],
                 "matches": h["matches"], "counted": h["counts"], "params": [], "url": h["url"]} for h in ctx.journal_hits]
    dogv_hits = [{k: h[k] for k in ("id", "date", "title", "section", "priority", "matches", "params", "url")}
                 for h in ctx.dogv_hits]
    rdl_changes = [{"rdl": e["rdl"], "old": e["from"], "new": e["event"], "affected_params": rdl_affected_params(ctx, e["rdl"]),
                    "deadline": rdl_deadline(ctx.state["rdls"][e["rdl"]]) if e["rdl"] in ctx.state["rdls"] else None,
                    "resolution_id": e.get("resolution_id"), "published": e.get("published"), "url": e.get("url")}
                   for e in ctx.rdl_events]
    new_dgt = [{"id": d["id"], "date": None, "title": (d["cuestion"] or d["hechos"])[:300], "url": d["url"]}
               for d in ctx.dgt_new]  # PETETE result lists carry no date
    affected = sorted({p for grp in (changed, dogv_hits, boe_hits) for x in grp for p in x["params"]} |
                      {p for c in rdl_changes for p in c["affected_params"]})
    return {"schema_version": SIDECAR_SCHEMA_VERSION, "changed_norms": changed, "boe_hits": boe_hits, "dogv_hits": dogv_hits,
            "rdl_status_changes": rdl_changes, "new_dgt": new_dgt, "affected_params": affected,
            "regions": region_rows(ctx)}


def build_parser():
    p = argparse.ArgumentParser(description="BOE/DGT monitor for the autonomo-tax rules (read-only: writes only reports + state).")
    p.add_argument("--since", help="YYYY-MM-DD (default: last run's --until minus 7 days, or today minus 14 days)")
    p.add_argument("--until", help="YYYY-MM-DD (default: today)")
    p.add_argument("--state", default=str(HERE / "state" / "state.json"))
    p.add_argument("--out", default=str(HERE / "reports"))
    p.add_argument("--tracked", default=str(HERE / "tracked.yaml"))
    p.add_argument("--rules-dir", default=str(ROOT / "data" / "rules"), help="read-only; used to link norms to real param sources")
    p.add_argument("--no-dgt", action="store_true", help="skip the PETETE check")
    p.add_argument("--no-dogv", action="store_true", help="skip the DOGV (Comunitat Valenciana) check")
    p.add_argument("--regions", default="all", help="regional norms of tracked.yaml `regional_norms` to watch: 'all' (default), "
                   "'none' or comma-separated region codes (an,ar,...); tests use it to stay on recorded fixtures")
    p.add_argument("--dry-run", action="store_true", help="do not write state (report is still written)")
    p.add_argument("--today", help="override today's date (tests/replays)")
    p.add_argument("--replay-fixtures", help="serve all HTTP from this fixture directory (offline)")
    p.add_argument("--record-fixtures", help="save every HTTP response into this directory")
    return p


def main(argv=None, http: Http | None = None) -> int:
    a = build_parser().parse_args(argv)
    today = parse_d(a.today) if a.today else dt.date.today()
    state_path = Path(a.state)
    state = load_state(state_path)
    until = parse_d(a.until) if a.until else today
    if a.since:
        since = parse_d(a.since)
    elif state.get("last_until"):
        since = parse_d(state["last_until"]) - dt.timedelta(days=7)
    else:
        since = today - dt.timedelta(days=14)
    if since > until:
        print("error: --since is after --until", file=sys.stderr)
        return 2
    if http is None:
        if a.replay_fixtures:
            http = Http(transport=FixtureTransport(Path(a.replay_fixtures)), min_interval=0, sleep=lambda s: None)
        else:
            http = Http(record_dir=Path(a.record_fixtures) if a.record_fixtures else None)
    cfg = load_tracked(Path(a.tracked))
    add_rules_refs(cfg, Path(a.rules_dir))
    regions = None if a.regions.strip().lower() == "all" else {c.strip() for c in a.regions.split(",") if c.strip() and c.strip().lower() != "none"}
    unknown = (regions or set()) - set(cfg.get("_regions", {}))
    if unknown:
        print(f"error: unknown region code(s) in --regions: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    ctx = Ctx(http=http, cfg=cfg, state=state, since=since, until=until, today=today, use_dgt=not a.no_dgt, use_dogv=not a.no_dogv,
              regions=regions)
    code, report, sidecar = run(ctx)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    md = unique_path(out, today.isoformat(), ".md")
    md.write_text(report, encoding="utf-8")
    md.with_suffix(".json").write_text(json.dumps(sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
    if not a.dry_run:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"report: {md}  exit={code}  amendments={len(ctx.amendments)} updates={len(ctx.norm_updates)} "
          f"journal={len(ctx.journal_hits)} dogv={len(ctx.dogv_hits)} rdl_events={len(ctx.rdl_events)} dgt={len(ctx.dgt_new)} errors={len(ctx.errors)}")
    return code


if __name__ == "__main__":
    sys.exit(main())
