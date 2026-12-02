# Contract: rules data, engine, knowledge base

This file is the shared contract between all parts of the plugin. Change it only
through the lead (main session). Every agent reads it before work.

Scope: Spanish **autónomo**, **estimación directa simplificada (EDS)**, IVA
**régimen general**, resident in **Comunitat Valenciana** (code `vc`). State
rules + Valencia rules. Tax years **2025, 2026, 2027** (2027 only for what is
already published in BOE). Other regions: out of scope for now, but keep the
`region` key so they can be added later.

## 1. Golden rule: every number has a primary source

No number enters `data/rules/` without:

- `source.boe_id` (e.g. `BOE-A-2006-20764`) or `source.doc` (DOGV id, AEAT
  manual page, TGSS page) — primary source only. Blogs (ponaehali, irpf.dev,
  gestorías, Telegram), user spreadsheets and model memory are **not** sources; they
  are only cross-checks.
- `source.article` (e.g. `art. 63.1`, `DA 67`).
- `source.url` that resolves (HTTP 200) to the text.
- `source.quote`: the exact Spanish sentence(s) from the source that contain
  the number (≤ 400 chars). This is what the verifier compares against.
- `effective_from` / `effective_to` (ISO dates; `null` = open).
- `status`: `in_force` | `pending_convalidation` (RDL not yet convalidated by
  Congreso) | `announced` (not in BOE yet — must not be used by engine by
  default).
- `verified`: `{by: "<agent-or-human>", on: "YYYY-MM-DD"}`; the verifier
  agent fills `verified2` independently.

If the primary source cannot be found, do **not** guess: write the parameter
with `value: null`, `status: unknown`, and a `todo:` note.

## 2. File layout

```
data/rules/<year>/<area>.yaml     # area ∈ irpf_state, irpf_vc, activity, reta, iva, calendar
data/rules/README.md              # how to add a year
sources/boe/<BOE-ID>_<slug>.txt   # raw text snapshots used as sources
kb/                               # knowledge base (see §5)
src/autonomo_tax/                 # engine + MCP server (Python ≥3.11, uv)
tests/                            # pytest; tests/golden/*.yaml cases
updater/                          # BOE/DGT monitor
```

## 3. Rule file format

```yaml
# data/rules/2026/irpf_state.yaml
year: 2026
area: irpf_state
params:
  irpf.state.general_scale:
    value:            # list of brackets, `up_to: null` = no upper limit
      - {up_to: 12450, rate: 0.095}
      - {up_to: 20200, rate: 0.12}
    unit: brackets
    source: {boe_id: BOE-A-2006-20764, article: "art. 63.1", url: "...", quote: "..."}
    effective_from: 2026-01-01
    effective_to: null
    status: in_force
    verified: {by: rules-agent, on: 2026-12-02}
```

Rates are decimals (0.095), money in euros (numbers, not strings).

## 4. Parameter ids (engine depends on exactly these)

IRPF — state (`irpf_state.yaml`):
- `irpf.state.general_scale` — brackets, art. 63.1 LIRPF
- `irpf.state.savings_scale` — brackets, art. 66.1 LIRPF
- `irpf.state.min_taxpayer` — `{base, over_65, over_75}` art. 57
- `irpf.state.min_descendants` — `{first, second, third, fourth_plus, under_3_extra}` art. 58
- `irpf.state.min_ascendants` — `{over_65, over_75}` art. 59
- `irpf.state.min_disability` — `{d33, d65, assistance}` art. 60
- `irpf.state.joint_reduction_marriage` — number, art. 84.2.3º
- `irpf.state.joint_reduction_single_parent` — number, art. 84.2.4º

IRPF — Valencia (`irpf_vc.yaml`):
- `irpf.vc.general_scale` — brackets (tramo autonómico, Ley 13/1997 Comunitat Valenciana, consolidated text in BOE or DOGV)
- `irpf.vc.savings_scale` — brackets (autonómica part of savings scale, art. 76 LIRPF — state law)
- `irpf.vc.min_taxpayer`, `irpf.vc.min_descendants`, `irpf.vc.min_ascendants`, `irpf.vc.min_disability` — same shape as state; if Valencia has no own mínimos for that year, copy the state value and set `source` to art. 56.3 LIRPF with a note
- `irpf.vc.deductions` — list of Valencia autonomic deductions relevant to this profile: `{id, name, amount_or_pct, limit, income_limit, conditions, article}` (rent of habitual home, etc.)

Activity income (`activity.yaml`):
- `activity.eds.difficult_expenses_pct` — art. 30.2.4ª RIRPF (+ DA 67 LIRPF for 2026)
- `activity.eds.difficult_expenses_cap` — euros
- `activity.start_reduction_pct` — art. 32.3 LIRPF (20%) + conditions text
- `activity.reduction_32_2` — art. 32.2 LIRPF: the reduction table for 32.2.1º (dependent / single client) and 32.2.2º (other, rendimientos < threshold); give each tier `{net_up_to, amount | formula}`
- `activity.supplies_home_office_pct` — 30%, art. 30.2.5ª.b LIRPF
- `activity.health_insurance_cap` — `{per_person, per_person_disabled}` art. 30.2.5ª.a LIRPF
- `activity.dietas` — `{spain_overnight, spain_no_overnight, abroad_overnight, abroad_no_overnight}` art. 9 RIRPF / art. 30.2.5ª.c
- `activity.m130.rate` — art. 110 RIRPF / 101.11 LIRPF (2027 change by RDL 43/2026)
- `activity.m130.deduction_110_3c` — the table of art. 110.3.c RIRPF (quarterly deduction by previous-year net income)
- `activity.m130.exemption_70pct_withholding` — rule text, art. 109.1 RIRPF
- `activity.withholding_professional` — `{general: 0.15, start: 0.07}` art. 101.5 LIRPF / 95.1 RIRPF

Social security (`reta.yaml`):
- `reta.brackets` — list `{net_monthly_from, net_monthly_to, base_min, base_max}` per year (RDL 13/2022 DT; later laws/orders for 2026+)
- `reta.contribution_rate` — total rate incl. MEI, and its split `{cc, cp, at_ep, cese, fp, mei}`
- `reta.generic_expense_deduction_pct` — 7% (3% for societarios) for computing rendimientos for SS, art. 308 LGSS
- `reta.tarifa_plana` — `{monthly: 80, months: 12, extension_months: 12, extension_condition}` art. 38 ter Ley 20/2007

IVA (`iva.yaml`):
- `iva.rates` — `{general, reduced, super_reduced}`
- `iva.place_of_supply_b2b_services` — rule text: art. 69.Uno.1º LIVA (services to a business established outside Spain → not subject in Spain)
- `iva.deduction_right_non_subject_exports` — rule text: art. 94.Uno.2º LIVA
- `iva.annual_regime_2027` — new régimen especial de declaración anual (RDL 43/2026, art. 163 novovicies LIVA): threshold, opt-in window, consequences

Calendar (`calendar.yaml`):
- `calendar.deadlines` — list `{form, period, from, to, note}` for 130, 303, 390, 100, 720/721, census options (December opt-ins)

## 5. Knowledge base (`kb/`)

- `kb/deductions.yaml` — catalog of expense items. Each:
  `{id, item_ru, item_es, verdict: yes|partial|no|depends, share, conditions[], documents[], pitfalls[], law: [{boe_id, article}], dgt: [{id: "V0000-00", date, summary_ru, url}], updated}`.
  Every `dgt` id must be verified to exist (fetched from PETETE). No invented ids.
- `kb/topics/*.md` — longer explanations for complex questions (residency
  2026 & Georgia treaty, art. 32.3 start reduction with prior foreign activity,
  IVA on services to non-EU client, ROI for EU-billed software, tarifa plana &
  RETA regularización, 2027 changes, VeriFactu dates, Modelo 720/721).
  Every claim carries a citation `[LIRPF art. X]` / `[DGT V....-..]`.
- `kb/eval/questions.yaml` — the user's real hard questions with expected
  answer + citation, used as the KB acceptance test.

## 6. Engine and MCP tools (`src/autonomo_tax/`)

Pure functions; all parameters come from `data/rules` via `rules.get(param_id,
year, region)`; nothing hard-coded. Each result returns `{result, breakdown[],
sources[]}` where every breakdown line names the param ids it used.

MCP server (stdio, `autonomo-tax`) tools:
- `irpf_annual(year, profile, incomes, expenses)` — full annual IRPF for EDS
- `modelo_130(year, quarter, cumulative_income, cumulative_expenses, prior_payments, withholdings)`
- `modelo_303(year, quarter, sales[], purchases[])` — handles non-subject B2B services to non-EU
- `reta_cuota(year, net_monthly, tarifa_plana)` and `reta_regularizacion(year, months, declared_base, real_net_annual)`
- `cash_plan(year, profile, monthly_income, monthly_expenses)` — what to set aside per month/quarter
- `check_expense(text)` — KB lookup with verdict + citations
- `search_kb(query)`, `get_rule(param_id, year)`, `deadlines(from_date)`, `whats_new(since)`

Profile lives outside git: `~/.config/autonomo-tax/profile.yaml`
(example in `profile.example.yaml`). Never commit NIE, IBAN, address.

## 7. Acceptance (lead runs these)

1. `uv run pytest` green.
2. Golden cases from AEAT manual examples reproduce to the euro.
3. User's xlsx (Valenciana sheet, 2025) reproduced within €1, or every
   difference explained by a cited rule.
4. KB eval: every question answered with the expected verdict and a valid
   citation; zero answers without a source.
5. Updater, replayed on 2026-11-20..2026-11-30, detects RDL 43/2026.

## 8. Regions (all 15 common-regime communities)

Region codes (`irpf.<code>.*`, files `data/rules/<year>/irpf_<code>.yaml`):

| code | community | code | community |
|---|---|---|---|
| an | Andalucía | ct | Cataluña |
| ar | Aragón | ex | Extremadura |
| as | Principado de Asturias | ga | Galicia |
| ib | Illes Balears | md | Comunidad de Madrid |
| cn | Canarias | mc | Región de Murcia |
| cb | Cantabria | ri | La Rioja |
| cl | Castilla y León | vc | Comunitat Valenciana |
| cm | Castilla-La Mancha | | |

Out of scope (different tax systems): País Vasco, Navarra (foral), Ceuta and
Melilla (state + 60% bonificación, IPSI). Canarias: IRPF yes, but indirect tax
is IGIC (not IVA) — `modelo_303` must refuse for `cn`.

Each region file has the same param shape as `irpf_vc.yaml`:
`irpf.<code>.general_scale`, `irpf.<code>.savings_scale` (art. 76 LIRPF, state
law, same for all), `irpf.<code>.min_taxpayer`, `min_descendants`,
`min_ascendants`, `min_disability` (if the region has no own amounts: state
values with source art. 56.3 LIRPF and a note), and `irpf.<code>.deductions`
limited to: rent of habitual home, birth/adoption, childcare/guardería, large
family, disability, and any deduction specific to autónomos / starting an
activity / self-employment. Same quote rules (§1). `data/rules/regions.yaml`
lists codes, names and the BOE id of each region's consolidated tax law.

## 9. Personal overlay (never in the public repo)

Anything specific to one user (their situation, questions, numbers, notes)
lives in `~/.config/autonomo-tax/` (profile.yaml, personal/kb/**,
private-strings.txt). The engine loads `personal/kb` on top of `kb/` when
present. The public repo contains only general rules and general knowledge.

Region overrides inside `irpf.<code>.min_disability.value` (optional):
`descendants_override: {d33, d65, assistance}` and `ascendants_override: {…}`
for regions that set own disability amounts only for descendants/ascendants
(e.g. La Rioja art. 31 bis). The engine merges them over the base amounts.

Retroactivity: never edit a saved source snapshot. When a later version of a
text applies to an earlier tax year (e.g. "con efectos desde el 1 de enero de
2025"), keep the snapshot verbatim, pin `source.version` to the version used,
and add `retroactive: {from: YYYY-MM-DD, by: <norm id>, clause: <article>,
quote: "<exact effects clause>"}` to the param.
