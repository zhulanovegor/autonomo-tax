"""Knowledge base: kb/deductions.yaml + kb/topics/*.md. Accent-insensitive keyword search with ES/RU/EN synonyms.

Absent files are fine: everything degrades to empty results.

Personal overlay (docs/CONTRACT.md section 9): <personal dir>/kb/{deductions.yaml,topics/*.md} is loaded on top of the public kb/.
Personal dir = env AUTONOMO_TAX_PERSONAL_DIR, else `personal/` next to the profile file (default ~/.config/autonomo-tax/personal).
A personal deduction/topic with the same id replaces the public one; new ids are added; results from it carry source="personal".
"""
from __future__ import annotations

import math
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .profile import profile_path
from .rules import REPO_ROOT


def kb_dir() -> Path:
    env = os.environ.get("AUTONOMO_TAX_KB_DIR")
    return Path(env).expanduser() if env else REPO_ROOT / "kb"


def personal_dir() -> Path:
    env = os.environ.get("AUTONOMO_TAX_PERSONAL_DIR")
    return Path(env).expanduser() if env else profile_path().parent / "personal"


def personal_kb_dir() -> Path:
    return personal_dir() / "kb"


# ------------------------------------------------------------------ text normalisation
def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s).lower().replace("ё", "е"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^\w\s]", " ", s)


_RU_END = ("иями", "ями", "ами", "ого", "его", "ому", "ему", "ыми", "ими", "ых", "их", "ой", "ей", "ом", "ем", "ам", "ям",
           "ах", "ях", "ую", "юю", "ая", "яя", "ое", "ее", "ие", "ые", "ов", "ев", "ы", "и", "а", "я", "у", "ю", "е", "о", "ь")


def stem(w: str) -> str:
    if re.search(r"[а-я]", w):
        for e in _RU_END:
            if w.endswith(e) and len(w) - len(e) >= 3:
                return w[: -len(e)]
        return w
    if len(w) > 5 and w.endswith("es"):
        return w[:-2]
    if len(w) > 4 and w.endswith("s"):
        return w[:-1]
    return w


def tokens(s: str) -> list[str]:
    return [stem(t) for t in norm(s).split() if len(t) > 1]


# Synonym groups (all terms accent-normalised on load). Extend freely.
_SYN_RAW = [
    ["coche", "vehiculo", "automovil", "auto", "car", "vehicle", "автомобиль", "машина", "авто", "транспорт"],
    ["gasolina", "combustible", "carburante", "fuel", "petrol", "бензин", "топливо"],
    ["telefono", "movil", "celular", "phone", "mobile", "телефон", "мобильный", "связь", "сотовый"],
    ["internet", "wifi", "fibra", "интернет", "вайфай"],
    ["luz", "electricidad", "agua", "gas", "suministros", "electricity", "utilities", "свет", "электричество", "вода", "коммуналка", "коммунальные"],
    ["alquiler", "arrendamiento", "rent", "аренда", "съем", "наем"],
    ["oficina", "despacho", "office", "офис"],
    ["coworking", "cowork", "коворкинг"],
    ["hogar", "vivienda", "casa", "home", "домашний", "дом", "жилье", "квартира", "teletrabajo", "удаленка", "удаленная"],
    ["ordenador", "portatil", "computadora", "laptop", "computer", "компьютер", "ноутбук"],
    ["software", "suscripcion", "licencia", "saas", "subscription", "подписка", "лицензия", "программа", "софт"],
    ["formacion", "curso", "cursos", "capacitacion", "training", "course", "обучение", "курс", "курсы", "тренинг"],
    ["gestor", "gestoria", "asesor", "contable", "contador", "accountant", "бухгалтер", "бухгалтерия", "консультант"],
    ["seguro", "insurance", "страховка", "страхование", "полис"],
    ["seguro salud", "seguro medico", "health insurance", "медицинская страховка", "медстраховка", "дмс"],
    ["comida", "restaurante", "dietas", "manutencion", "meal", "lunch", "еда", "ресторан", "питание", "обед", "суточные", "кафе"],
    ["viaje", "viajes", "desplazamiento", "travel", "trip", "поездка", "командировка", "путешествие", "перелет", "билет"],
    ["hotel", "alojamiento", "hospedaje", "отель", "гостиница", "проживание"],
    ["regalo", "obsequio", "gift", "подарок", "подарки"],
    ["ropa", "vestuario", "clothes", "одежда"],
    ["gimnasio", "gym", "deporte", "спортзал", "спорт", "фитнес"],
    ["autonomo", "reta", "cuota", "freelancer", "самозанятый", "автономо", "взнос", "соцстрах"],
    ["iva", "vat", "ндс"],
    ["irpf", "renta", "income tax", "подоходный", "ндфл", "декларация"],
    ["retencion", "retenciones", "withholding", "удержание"],
    ["publicidad", "marketing", "advertising", "реклама", "маркетинг", "ads"],
    ["banco", "comision", "bank", "fee", "банк", "комиссия"],
    ["amortizacion", "depreciation", "амортизация"],
    ["factura", "invoice", "recibo", "счет", "инвойс", "фактура"],
    ["residencia", "residente", "residency", "резиденция", "резидент", "налоговый резидент"],
    ["tarifa plana", "flat rate", "bonificacion", "льготный", "плоская ставка"],
    ["modelo 130", "pago fraccionado", "130", "авансовый"],
    ["modelo 303", "303", "iva trimestral"],
    ["modelo 720", "720", "721", "bienes extranjero", "cuentas extranjero", "зарубежные счета", "иностранные активы"],
    ["verifactu", "veri factu", "facturacion electronica", "верифакту"],
    ["exportacion", "export", "no sujeto", "fuera ue", "extracomunitario", "экспорт", "вне ес", "необлагаемые"],
    ["inversion sujeto pasivo", "autorepercusion", "reverse charge", "isp", "обратное начисление"],
]
_SYN_GROUPS: list[tuple[set[str], set[str]]] = []
for _g in _SYN_RAW:
    _terms = {norm(t).strip() for t in _g}
    _stems = {s for t in _terms for s in tokens(t)}
    _SYN_GROUPS.append((_terms, _stems))


def expand(query: str) -> dict[str, float]:
    """token -> weight (1.0 for query words, 0.6 for synonym expansions)."""
    nq = " " + " ".join(norm(query).split()) + " "
    qstems = tokens(query)
    w = {t: 1.0 for t in qstems}
    for terms, stems in _SYN_GROUPS:
        hit = any(f" {t} " in nq for t in terms if " " in t) or any(
            tokens(t)[0] in qstems for t in terms if " " not in t and tokens(t)
        )
        if hit:
            for s in stems:
                w.setdefault(s, 0.6)
    return w


# ------------------------------------------------------------------ loading
@dataclass
class Doc:
    kind: str  # deduction | topic
    id: str
    title: str
    fields: list[tuple[float, str]]  # (weight, text)
    data: dict = field(default_factory=dict)
    text: str = ""
    source: str = "public"      # "public" (kb/) | "personal" (overlay)


_cache: dict[str, list[Doc]] = {}


def clear_cache() -> None:
    _cache.clear()


def load_deductions(root: Path | None = None) -> list[dict]:
    f = (root or kb_dir()) / "deductions.yaml"
    if not f.is_file():
        return []
    try:
        doc = yaml.safe_load(f.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return []
    if isinstance(doc, dict):
        for k in ("deductions", "items", "entries"):
            if isinstance(doc.get(k), list):
                return [d for d in doc[k] if isinstance(d, dict)]
        return []
    return [d for d in (doc or []) if isinstance(d, dict)]


def load_topics(root: Path | None = None) -> list[dict]:
    d = (root or kb_dir()) / "topics"
    out = []
    if d.is_dir():
        for f in sorted(d.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            m = re.search(r"^#\s+(.+)$", text, re.M)
            out.append({"id": f.stem, "title": m.group(1).strip() if m else f.stem, "text": text, "path": str(f)})
    return out


def _flat(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (str, int, float)):
        return str(v)
    if isinstance(v, dict):
        return " ".join(_flat(x) for x in v.values())
    return " ".join(_flat(x) for x in v)


def _docs_from(root: Path, source: str) -> list[Doc]:
    out: list[Doc] = []
    for d in load_deductions(root):
        out.append(Doc(
            "deduction", str(d.get("id", "")), str(d.get("item_es") or d.get("item_ru") or d.get("id")),
            [(3.0, _flat([d.get("id"), d.get("item_es"), d.get("item_ru")])),
             (1.5, _flat(d.get("synonyms") or d.get("tags"))),
             (1.0, _flat([d.get("conditions"), d.get("documents"), d.get("pitfalls")])),
             (0.5, _flat(d.get("dgt")))],
            data=d, text=_flat([d.get("item_ru"), d.get("item_es"), d.get("conditions")]), source=source))
    for t in load_topics(root):
        heads = " ".join(re.findall(r"^#{1,4}\s+(.+)$", t["text"], re.M))
        out.append(Doc("topic", t["id"], t["title"],
                       [(3.0, t["title"] + " " + t["id"].replace("-", " ").replace("_", " ")), (2.0, heads), (1.0, t["text"])],
                       data={"path": t["path"]}, text=t["text"], source=source))
    return out


def docs() -> list[Doc]:
    """Public KB plus the personal overlay (same kind+id: personal wins; new ids are added)."""
    root, proot = kb_dir(), personal_kb_dir()
    key = f"{root}|{proot}"
    if key in _cache:
        return _cache[key]
    merged: dict[tuple[str, str], Doc] = {}
    order: list[tuple[str, str]] = []
    for d in _docs_from(root, "public") + _docs_from(proot, "personal"):
        k = (d.kind, d.id)
        if k not in merged:
            order.append(k)
        merged[k] = d
    out = [merged[k] for k in order]
    _cache[key] = out
    return out


# ------------------------------------------------------------------ search
def _snippet(text: str, qtokens: set[str], width: int = 220) -> str:
    flat = " ".join(text.split())
    low = norm(flat)
    for tok in qtokens:
        i = low.find(tok)
        if i >= 0 and len(low) == len(flat):
            a = max(0, i - width // 3)
            return ("..." if a else "") + flat[a:a + width]
    return flat[:width]


def search(query: str, limit: int = 8, kinds: tuple[str, ...] = ("deduction", "topic")) -> list[dict]:
    w = expand(query)
    if not w:
        return []
    hits = []
    for d in docs():
        if d.kind not in kinds:
            continue
        score = 0.0
        for fw, text in d.fields:
            tk = tokens(text)
            if not tk:
                continue
            for q, qw in w.items():
                tf = sum(1 for t in tk if t == q or (len(q) >= 5 and t.startswith(q)))
                if tf:
                    score += fw * qw * (1 + math.log(tf))
        if score > 0:
            h = {"type": d.kind, "id": d.id, "title": d.title, "score": round(score, 3),
                 "snippet": _snippet(d.text, set(w))}
            if d.source == "personal":
                h["source"] = "personal"
            if d.kind == "deduction":
                h["verdict"] = d.data.get("verdict")
            hits.append(h)
    hits.sort(key=lambda h: -h["score"])
    return hits[:limit]


def sources_for(entry: dict) -> list[dict]:
    src = []
    for law in entry.get("law") or []:
        src.append({"boe_id": law.get("boe_id"), "article": law.get("article"), "url": law.get("url"), "quote": law.get("quote")})
    for d in entry.get("dgt") or []:
        src.append({"article": d.get("id"), "url": d.get("url"), "quote": d.get("summary_ru"), "date": d.get("date"), "kind": "DGT"})
    return src


def check_expense(text: str, limit: int = 3) -> dict:
    hits = search(text, limit=limit, kinds=("deduction",))
    topics = search(text, limit=3, kinds=("topic",))
    if not hits:
        return {"result": {"verdict": "unknown", "message": "No matching entry in kb/deductions.yaml. Do not assume deductible; ask a gestor or add to KB.",
                           "see_also": topics}, "breakdown": [], "sources": [], "warnings": ["no KB match"]}
    top = hits[0]
    doc = next(d for d in docs() if d.kind == "deduction" and d.id == top["id"])
    entry = doc.data
    res = {k: entry.get(k) for k in ("id", "item_ru", "item_es", "verdict", "share", "conditions", "documents", "pitfalls", "updated")}
    res["match_score"] = top["score"]
    if doc.source == "personal":
        res["source"] = "personal"
    res["alternatives"] = [{"id": h["id"], "title": h["title"], "verdict": h.get("verdict"), "score": h["score"],
                            **({"source": "personal"} if h.get("source") == "personal" else {})} for h in hits[1:]]
    res["see_also"] = topics
    warns = []
    if len(hits) > 1 and hits[1]["score"] > 0.8 * top["score"]:
        warns.append("ambiguous match: second candidate scores close to the first; check alternatives")
    return {"result": res, "breakdown": [{"step": "kb_lookup", "label": f"Best KB match for '{text}'", "value": top["id"], "params": []}],
            "sources": sources_for(entry), "warnings": warns}
