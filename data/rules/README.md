# data/rules: sourced tax rules (autónomo, EDS, IVA general, Comunitat Valenciana)

Contract: `docs/CONTRACT.md`. Layout: `data/rules/<year>/<area>.yaml` with areas
`irpf_state`, `irpf_vc`, `activity`, `reta`, `iva`, `calendar` (years 2025, 2026, 2027).
Param -> norm -> article -> URL table: `data/rules/SOURCES.md`. Raw texts: `sources/boe/`.
Snapshot date of everything: **2026-12-02**.

## Rules of the data

* Every param has `source` (`boe_id`, `article`, `url`, `file`, `block`, `version`, `quote`) copied from a saved snapshot in `sources/boe/`.
  Extra keys beyond the contract (all optional): `quote_more` (further exact quotes for other numbers of the same param), `quote_full`
  (full table when it exceeds 400 chars), `also_sources` (secondary norms), `note`, `todo`, `fallback_value`, `derived_fields`.
* `status`: `in_force` | `pending_convalidation` | `unknown` (value `null` or partial + `todo`). Nothing is `announced`.
* `fallback_value` (only on 2026 EDS difficult-to-justify expenses): the value that applies if Congreso derogates the RDL (see below).
* `effective_from/to`: bounds of the year file (2027 = open end). The legal start date, when different, is in `note`.
* Calendar convention: `calendar.yaml` of year Y lists the deadlines that **fall in calendar year Y** (4T of Y-1 filed in January, 720/721 and IRPF campaign for Y-1).
* Rates are decimals, money in EUR. Brackets use cumulative `up_to` (`null` = no upper limit) with the marginal rate.
* `irpf.vc.deductions` items carry their own `quote`/`quote_more` (checked against the consolidated Ley 13/1997 version in force at the end of the year).

### Quote matching (for verifiers)

Quotes are exact substrings of the snapshot files **after whitespace normalisation** (`re.sub(r'\s+', ' ', text)`). The snapshots keep the
BOE typography, including non-breaking and em spaces (for example `1.<U+2003>Durante` in RDL 43/2026), which a plain `grep` with a normal
space does not match. Table rows are rendered as `cell | cell | cell`. Quotes are line fragments: multi-line quotes use `\n` between rows.
The generator that produced the files also asserted every quote against the snapshot; a re-check script is easy: load YAML, normalise, `in`.

## How the sources were obtained (reproducible, no auth)

BOE open data API (`Accept: application/xml`):

* Consolidated law, one block at a time: `https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/<BOE-ID>/texto/bloque/<block>`
  (block ids from `.../texto/indice`; e.g. LIRPF `a63`, `da-21` = DA 67; LIVA `a1-11` = art. 163 novovicies). Every `<version fecha_vigencia=...>`
  is written to the snapshot as `--- VERSION fecha_vigencia=YYYY-MM-DD publicada_en=<norm>`, so the version in force on a date can be chosen.
  Quotes in YAML name the version (`source.version`).
* Non-consolidated items (Órdenes, RDLs, Resoluciones del Congreso, Ley 5/2026 GV): daily-journal XML `https://www.boe.es/diario_boe/xml.php?id=<BOE-ID>`.
* Amendment history / convalidation: `.../legislacion-consolidada/id/<BOE-ID>/analisis` (`SE DEROGA`, `SE PUBLICA Acuerdo de convalidación`) plus a scan of the
  daily sumarios (`https://www.boe.es/datosabiertos/api/boe/sumario/YYYYMMDD`) for "Resolución ... Congreso ... convalidación|derogación"; evidence in
  `sources/boe/BOE-scan_convalidacion-RDL-2026_2026-12-02.txt`.
* Finding ids: `legislacion-consolidada?query={"query":{"query_string":{"query":"fecha_publicacion:[YYYYMMDD TO YYYYMMDD]"}}}&limit=N` and filtering titles.
* Not used as sources: blogs, gestorías, irpf.dev, user spreadsheets, memory.

## How to add a year (e.g. 2028)

1. Copy `data/rules/2027/*.yaml` to `data/rules/2028/`, set `year`, and re-open every param.
2. For each param, re-fetch the **consolidated block** (see above), read the `VERSION` that is in force at 31 Dec of the year (watch retroactive effects: the Valencian
   2026 scale is stored as version 2026-08-11 but applies from 1 Jan 2026) and update value + `quote` + `source.version` + `verified.on`.
3. RETA: the 2028 tables/rates come from the annual **Orden de cotización** (Orden PJC/178/2025 for 2025, PJC/297/2026 for 2026) or the LPGE; tarifa plana amount from the LPGE
   (DT 5ª RDL 13/2022 only covered 2023-2025). If not published, keep `value: null`, `status: unknown`, `todo`.
4. IRPF campaign / modelo 720-721 / 130-303 dates: annual Orden (e.g. Orden HAC/277/2026 for the 2025 campaign).
5. RDLs: after publication look at `.../analisis` for `SE PUBLICA Acuerdo de convalidación` or `SE DEROGA`. Convalidated -> `in_force`; no resolution yet -> `pending_convalidation`;
   derogated -> remove the effect and restore the previous value.
6. Valencia: check `Ley 13/1997` blocks `a2` (scale), `a2-2` (mínimos), `a4` (deductions) and any new Valencian Decreto-ley/Ley (BOE republishes DOGV items).
7. Re-run the quote check, then the verifier agent fills `verified2`.

## Convalidation status (as of 2026-12-02)

| RDL | Content that matters here | Congreso resolution | Status in data |
|---|---|---|---|
| RDL 16/2025 (23-12-2025, BOE-A-2025-26458) | prórroga 2026 of tax/SS measures | derogated 2026-01-27 (BOE-A-2026-2024) | not in force |
| RDL 2/2026 (3-2-2026, BOE-A-2026-2547) | re-enacted the same tax measures (EO limits, DA 50/55/58 LIRPF, ...) | **also derogated 2026-02-26** (BOE-A-2026-4667) | not in force; EO limits (DT 32 LIRPF / DT 13 LIVA) were re-enacted by RDL 43/2026 |
| RDL 3/2026 (3-2-2026, BOE-A-2026-2548) | 2026 SS bases, MEI 0.90, RETA 2026 tables | convalidated 2026-02-26 (BOE-A-2026-4668) | `in_force` |
| RDL 31/2026 (20-10-2026) | SS protective action; RETA regularisation exclusion | convalidated 2026-11-18 (BOE-A-2026-24292) | n/a (not a modelled number) |
| RDL 43/2026 (24-11-2026, BOE-A-2026-24701) | DA 67 LIRPF (2026), art. 101.11 / 109.2 / 110.5 (2027), annual IVA regime | **none found** | `pending_convalidation` |

## Known gaps (value null / unknown)

* `reta.brackets` 2027, `reta.contribution_rate` 2027 (only MEI = 1.0 pp is fixed by DT 43ª LGSS), `reta.tarifa_plana.monthly` 2026 and 2027, `calendar` IRPF 2026 campaign dates (2027 file).
* `irpf.vc.min_*`: Valencia's own mínimos are in force in the consolidated text (art. 2 bis, added by Decreto-ley 14/2022), but the first year of effect cannot be verified from the saved text.
* `irpf.vc.deductions` only catalogues the rent/children deductions relevant to the profile.
* `iva.rates`: temporary rate cuts for specific goods are not modelled.
