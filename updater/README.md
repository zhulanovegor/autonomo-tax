# updater: BOE / DGT monitor

Keeps the rules in `data/rules/` from going silently stale. The monitor is **read-only
with respect to the rules**: it never edits `data/rules`, `kb/` or `sources/`. It only
writes a report (`updater/reports/`) and its own state (`updater/state/state.json`,
gitignored). A human decides what to change.

## What it watches

1. **Tracked norms** (`tracked.yaml`): LIRPF `BOE-A-2006-20764`, RIRPF `BOE-A-2007-6820`,
   LIVA `BOE-A-1992-28740`, RIVA `BOE-A-1992-28925`, Ley 20/2007 (Estatuto del trabajo
   autónomo) `BOE-A-2007-13409`, LGSS (RDL 8/2015) `BOE-A-2015-11724`, LGT 58/2003
   `BOE-A-2003-23186`, Ley 13/1997 Comunitat Valenciana `BOE-A-1998-8202`,
   RD 1619/2012 (facturación) `BOE-A-2012-14696`. For each one it reads
   `.../legislacion-consolidada/id/<ID>/metadatos` (`fecha_actualizacion`) and
   `.../analisis` (list of later amending norms with the text of the change). New
   amending norms are resolved (date, rank, number) and mapped to `param ids`.
2. **BOE daily journal** (`/boe/sumario/<YYYYMMDD>`): titles in sections I, III and T.C. are
   matched against keywords (IRPF, autónomos, IVA, modelo 130/303/100/390, estimación
   objetiva, facturación, cotización, Real Decreto-ley, ...). Section I hits are
   "высокий". Sundays/no-BOE days (404) are fine. Congreso resolutions "Acuerdo de
   convalidación / derogación del Real Decreto-ley N/YYYY" are mapped to the RDL number.
3. **Pending-RDL tracker** (in the state file): every RDL amending a tracked norm (promulgated
   up to 60 days before `--until`) gets a deadline = promulgation + 30 business days
   (Mon-Fri minus the national holidays of `holidays.yaml`, see "RDL deadline" below). Status: `pending`,
   `convalidated`, `derogated` (Congreso did not convalidate), `overdue` (deadline passed, no
   resolution found: check by hand), `unverified` (the window closed before the journal
   scan covered it). For RDLs still open at `--since` the journal is back-filled from their
   publication date, so a convalidation published before `--since` is still found.
4. **DGT / PETETE** (best effort, informational, does not affect the exit code): PETETE has no
   documented API, but its web form posts to `https://petete.tributos.hacienda.gob.es/consultas/do/search`
   (fields `FreeText`, `FECHA-SALIDA` as `dd/mm/yyyy..dd/mm/yyyy`, `tab=2` = consultas
   vinculantes). The monitor runs the five keywords (autónomo, estimación directa, gastos
   deducibles, suministros vivienda, inicio de actividad) over `since - 45 days .. until`,
   because the PETETE database is updated with a lag of weeks (on 2026-12-02 it was current
   to 31/10/2026). If the endpoint or HTML changes, the step is skipped with a note in the report.
   Only the consultation id, facts and question are read; verify any id in PETETE before it enters `kb/`.

5. **DOGV (Comunitat Valenciana)**: Valencian tax laws (e.g. Ley 5/2026 GV, medidas fiscales) appear in DOGV
   weeks before BOE republishes them. Source: the REST back end of the official DOGV portal (the Angular
   front end at `dogv.gva.es/dogv-portal-frontend` calls it; found in its JS bundle, not a documented API):
   `GET https://dogv.gva.es/dogv-portal/dogv?lang=es&date=YYYY-MM-DD` returns the whole day (ordinary and
   *bis* editions merged) as JSON: `cabecera.numeroDogv`, `disposiciones[]` with `id`, `titulo`,
   `seccion.descripcion`, `organismo`, `codigoInsercion` (e.g. `2026/26204`), `urlPdf`. A day without DOGV
   answers HTTP 200 with all fields null; `lang` is mandatory (440 otherwise); `lang=va` gives Valencian titles
   (the monitor fetches `es` and matches Spanish AND Valencian patterns). Also exist: `/dogv/calendar?startDate=&endDate=`
   (days with an issue), `/dogv/latest`, `/disposicion/{id}` (full text). Not usable: `dogv.gva.es/datos/...` (403),
   no RSS (alerts need a user account). Reliability: stable in our tests (all ~33 requests OK, no auth, JSON),
   but it is an undocumented back end that can change; a failed day is an error (exit 20) and is retried next run.
   Title keywords (`tracked.yaml` → `dogv_keywords`, Spanish + Valencian: Impuesto sobre la Renta / impost sobre
   la renda, tramo autonómico / tram autonòmic, medidas fiscales / mesures fiscals, budget laws / pressupostos,
   tributos cedidos / tributs cedits, deducción / deducció) map to `irpf.vc.*` param ids. "Budget" only matches
   titles that are themselves a Ley/Decreto-ley de presupuestos. Hits go to the report section
   «DOGV (Comunitat Valenciana)», count towards exit code 10 and appear in the JSON as `dogv_hits`. Replay
   2026-07-25..2026-08-15 finds Ley 5/2026 (DOGV 2026-08-10, `2026/26204`, medidas fiscales) and Ley 4/2026 (presupuestos).
   `--no-dogv` skips the step.

6. **Regional tax laws (15 regions)**: `tracked.yaml` → `regional_norms` (kept separate from `norms`) lists the consolidated tax
   law of every common-regime region (ids also stored in `data/rules/regions.yaml` → `boe_id`): an BOE-A-2021-17915, ar BOA-d-2005-90006,
   as BOE-A-2015-945, ib BOE-A-2014-6925, cn BOC-j-2009-90008, cb BOCT-c-2008-90028, cl BOCL-h-2013-90254, cm BOE-A-2014-1368,
   ct BOE-A-2024-6951 (Codigo tributario, libro sexto), ex BOE-A-2018-8159, ga BOE-A-2011-18161, md BOCM-m-2010-90068,
   mc BOE-A-2011-10542, ri BOE-A-2017-13750, vc BOE-A-1998-8202 (already tracked as `VC_L13_1997`, not watched twice). All are served by
   the BOE consolidated API (`metadatos` + `analisis`), including the non-BOE prefixes. They are watched exactly like the state norms
   (state key `REG_<CODE>`); changes map to `irpf.<code>.*` param ids (`regional_param_suffixes`, plus every `irpf.<code>.*` found in
   `data/rules`). BOE-A-2025-16833 (Ley 8/2025 Cataluña) is the Estatuto de los municipios rurales, not a tax law, so it is not tracked.
   **Baseline**: a region without a state entry (first run, or the first run after this feature on an existing state) only records its
   current `fecha_actualizacion` and the amending ids already listed; nothing historic is reported as new. If that run fails
   for the region, nothing is stored and the next run baselines again. Report section «Регионы» (table of all 15 regions + new
   changes); `--regions all|none|an,ct,...` selects the regions (tests use it to stay on recorded fixtures). A regional id that
   does not resolve is an error (exit 20). Non-BOE amending ids (DOGC, BOCM, ...) have no date source: reported as new only after the baseline.

## RDL deadline (holidays)

Deadline = promulgation + 30 business days (art. 86.2 CE "treinta días siguientes a su promulgación"), counted
from the day after promulgation, business day = Monday-Friday that is not in `holidays.yaml`. Assumption:
Congreso counts these 30 days as días hábiles, as art. 90 of the Reglamento del Congreso does for its own plazos
("los plazos señalados por días ... se computarán en días hábiles"); that article does not define which days
are hábiles and does not by itself govern the constitutional term, so Saturdays and holidays being excluded
is practice, not verified against an official Congreso rule. Calendar-day counting would give an earlier date
(2026-12-24 for RDL 43/2026). Periods without sessions are not excluded (a decree-law debate can be held in
the Diputación Permanente). `holidays.yaml` lists the nationwide holidays 2025-2027 extracted from the BOE resolutions
of the Dirección General de Trabajo (BOE-A-2024-21316, BOE-A-2025-21667, BOE-A-2026-21254): rows marked in all 17 CCAA
+ Ceuta + Melilla. Regional holidays and Jueves Santo (17/19) are excluded. Add the next year's resolution
(published each October) before the end of 2027: deadlines beyond the covered years silently ignore holidays.
RDL 43/2026 (promulgated 2026-11-24, BOE 2026-11-25): holidays 8 Dec, 25 Dec, 1 Jan, 6 Jan => deadline
**2027-01-11** (weekday-only count: 2027-01-05, kept in the state as `deadline`; `deadline_holidays` is the one used
for status and reports).

## Run

```bash
cd <repo>
uv run --project <repo> python updater/monitor.py            # since last run (-7 days overlap), until today
uv run --project <repo> python updater/monitor.py --since 2026-11-20 --until 2026-11-30
```

Options: `--state PATH` (default `updater/state/state.json`), `--out DIR` (default
`updater/reports/`), `--no-dgt`, `--dry-run` (do not write state), `--today YYYY-MM-DD`,
`--replay-fixtures DIR` (offline), `--record-fixtures DIR` (save real responses),
`--no-dogv`, `--regions`, `--rules-dir` (read `source.boe_id`/`article` from `data/rules/*/*.yaml` so reports point at
the real params), `--tracked`.

First run without `--since` looks back 14 days. Later runs start 7 days before the previous
`--until`; days already scanned and amending norms already seen are skipped, so a run is
idempotent: running twice with the same state reports nothing new the second time.

Output: `updater/reports/<date>.md` (Russian: «Что изменилось», «Что проверить в data/rules
(param ids)», «Статус RDL», coverage/errors) and `<date>.json` (same data). If the file
exists, `_2`, `_3`, ... is appended.

Exit codes: `0` nothing new, `10` changes found (new amending norm, updated consolidated text,
counted BOE hit, RDL status event), `20` no changes but some requests failed (coverage
incomplete: do not read it as "nothing new"). `2` bad arguments.

Traffic: at most 2 requests/second, 3 retries with backoff on 5xx/429/timeouts. A fresh run
over a ~10-day window makes about 100 requests (about one minute).

## JSON sidecar (stable schema for the "proposal" step)

`updater/reports/<date>.json`, `schema_version: 2`. The old keys (`amendments`, `norm_updates`,
`journal_hits`, `rdl_events`, `rdl_status`, `review_params`, `dgt_new`, `errors`, `days_*`) are kept; the
downstream block is:

| key | content |
|---|---|
| `changed_norms[]` | `{boe_id, amending_id, text, params[], norm, date, rdl, articles[], url, region}` (`region` = region code for regional norms, else null). `boe_id` = tracked norm, `amending_id` = BOE id of the amending act (null when only the consolidated text was updated), `text` = BOE wording of the change, `params` = param ids to re-check |
| `boe_hits[]` | `{id, date, title, section, priority, matches[], counted, params[] (always empty: no mapping), url}` |
| `dogv_hits[]` | `{id (codigoInsercion), date, title, section, priority, matches[], params[] (irpf.vc.*), url}` |
| `rdl_status_changes[]` | `{rdl, old, new, affected_params[], deadline, resolution_id, published, url}`; `new` in `convalidated, derogated, overdue` |
| `new_dgt[]` | `{id, date (null: PETETE lists carry no date), title, url}` |
| `affected_params` | sorted, deduplicated union of all `params` / `affected_params` above |
| `regions[]` | one row per region: `{region, name, norms[{norm, boe_id}], status (baseline, unchanged, amended, updated, error, not_checked), fecha_actualizacion, amendments[], params[]}` |
| `dogv_hits_raw` | full DOGV hit records (`dogv_id`, `dogv_num`, `dept`, `url_pdf`) |

Empty lists mean "nothing new". `affected_params` is a list for human review, not a proof that a value changed.

## Schedule (weekly)

cron (Mondays 08:00):

```cron
0 8 * * 1  cd <repo> && uv run --project . python updater/monitor.py >> updater/state/cron.log 2>&1; [ $? -eq 10 ] && osascript -e 'display notification "Есть изменения BOE: см. updater/reports" with title "autonomo-tax"'
```

or a Claude Code scheduled task / `launchd` job running the same command. Exit code 10 or 20
is the signal to open the newest report.

## How a human applies a change

1. Open the report, read «Что изменилось» and the linked BOE text (not the summary).
2. For every param under «Что проверить в data/rules»: find it in `data/rules/<year>/<area>.yaml`,
   read the new primary source, and update `value`, `source.article`, `source.url`,
   `source.quote` (exact Spanish sentence, <= 400 chars), `effective_from/effective_to`,
   `status` (`pending_convalidation` for an RDL not yet convalidated; `in_force` after the
   Congreso resolution), `verified: {by, on}` (see `docs/CONTRACT.md` §1, §3).
3. Save a text snapshot in `sources/boe/` if the quote comes from a new disposition.
4. Update `kb/` entries and `kb/topics/*.md` that cite the changed article; DGT ids only after
   fetching them from PETETE.
5. Run `uv run --project <repo> pytest -q` (golden cases may need a
   new expected value, with the cited rule) and the updater tests (below).
6. Watch the «Статус RDL» table: when `overdue` or `derogated` appears, switch the dependent
   params back to the previous regime / `pending_convalidation` and look for the re-enacting RDL
   (as RDL 2/2026 re-enacted RDL 16/2025).
7. If a changed article has no param id (the "без связанных param id" list), add a mapping in
   `tracked.yaml` (`param_map`) or decide it is irrelevant.

## Limits

- The consolidated `analisis` can lag a few days behind the journal; the journal scan covers that gap.
- Autonomic norms published only in DOGV (not in BOE) amending Ley 13/1997 appear in `analisis` with
  `DOGV-...` ids that have no date source; on a fresh state they are treated as baseline, later new ones are reported.
- Business-day count ignores regional holidays and holidays after 2027 (see "RDL deadline").
- DOGV: undocumented back end; titles only (not full text); a decree-law or resolution whose title does not
  match the keywords is missed. `esBis` of the day response is not reliable, so it is not exposed.
- Article recognition parses the Spanish "texto" of the change; if it cannot parse any article,
  all params of that norm are listed for manual review.

## Tests

```bash
uv run --project <repo> pytest updater/tests -q
```

They run offline from recorded real responses in `updater/tests/fixtures/*.json.gz`
(replay of 2026-11-20..2026-11-30 with `--regions none`; `tests/test_regions.py` uses recorded `ct` and `md` laws; DOGV days 2026-07-25..2026-08-15 and 2026-11-20..2026-11-30;
`tests/test_extensions.py` covers DOGV, holiday-aware deadlines and the JSON schema). To re-record: run the monitor with `--record-fixtures
updater/tests/fixtures` on a fresh `--state` and the same dates (it hits the network).
