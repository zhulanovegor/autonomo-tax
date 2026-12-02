# Fixes applied to regional rules (an, as, ib, cn, cm, ct, ri), 2026-12-02

Fixer, from VERIFICATION_REGIONS_A/B ERRORS (confirmed by the lead). All touched params: `verified2 = {by: fixer, result: fixed-pending-review}`. Nothing committed.

1. ib 2026+2027, ib_ded_nacimiento: added income_limit.family_increase_pct 0.2 and over_limit_pct_of_deduction 0.5 (art. 6 ter.3.b v2026-06-14, exact quotes in quote_more), two matching conditions; removed the false condition that Ley 4/2026 removed them (DF 67.11 only rewrites apartado 1).
2. cn 2025 general_scale + deductions: source.version pinned to 2026-01-01 (Ley 9/2025 text used); param-level `retroactive` (Ley 9/2025, DF undecima proemio, exact quote). sources/boe/CN_*.txt restored verbatim (7 synthetic VERSION blocks + 2 header lines removed). Notes updated.
3. cm 2025 deductions: source/also_sources version 2025-01-01 -> 2026-03-31; `retroactive` (Ley 1/2026 DF 6a, full sentence). sources/boe/CM_BOE-A-2014-1368 restored verbatim (2 synthetic blocks + header removed).
4. an 2025 deductions: items art. 10 and art. 11 get `retroactive` (Ley 8/2025 DF 18.b, exact quote); source.version = "original (BOE-A-2026-945, published 2026-01-16; no consolidated versions)".
5. as 2025-2027 (general_scale, min_*, deductions): also_sources preamble/exposicion quotes replaced by DF unica Ley 3/2025 (or DF tercera Ley 5/2025) + LIRPF art. 12.2 (new snapshot sources/boe/AS_BOE-A-2006-20764_LIRPF-art12-devengo.txt). Note added: no express retroactivity clause, applies because in force at devengo; `needs_human_review: true`.
6. ct 2026+2027 deductions: new item ct_ded_alquiler_vivienda_habitual_municipio_rural (Ley 8/2025, BOE-A-2025-16833 art. 61 block a6-3 v2026-01-01: 15 % / 20 % special attention, cap 600; joint cap 1.200 and income limit 45.000 if a declarant meets art. 61.2.a; incompatible with 612-3; split between declarants; NIF). DF 10a effects clause as param also_sources. New snapshot sources/boe/CT_BOE-A-2025-16833_Ley-8-2025-Cataluna-municipios-rurales-art61.txt. Note fixed; 612-3 item got the incompatibility condition. OPEN POINT: art. 61.2.b (individual) literally says "salvo el mínimo personal y familiar" while 61.3 (joint) says "menos"; documented in measure/note, human to confirm.
7. ri 2025 art. 32.8 item: added `annulled: {by: STC 63/2026, boe_id: BOE-A-2026-22714, date: 2026-09-22, note, source: {…, quote: fallo}}`; value unchanged.

## Verify gap (needs a lead decision)
tools/verify_rules.py has no support for `retroactive`: it picks the version in force at 31 Dec of the param year, so cn 2025 and cm 2025 (pinned to later versions 2026-01-01 / 2026-03-31) fail offline (3 failed params) now that the synthetic snapshot lines are gone. Verified fix (3 lines, tested on a copy in the scratchpad -> 0 failed), in `verify_against` after `expected, _ = pick_version(st, year_end)`:

    decl = to_date(spec.get("version"))
    if p.get("retroactive") and decl and decl > year_end:
        expected = next((v for v in st.versions if v.date == decl), expected)
