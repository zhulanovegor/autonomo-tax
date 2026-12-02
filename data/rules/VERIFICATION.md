# Independent verification of data/rules (verifier: rules-verifier, 2026-12-02)

Method: every source re-fetched fresh from the BOE open-data API (consolidated blocks with all `<version>`s; daily-journal XML for Órdenes, RDLs, Ley 5/2026 GV, Congreso resolutions), saved in `/private/tmp/claude-rules-verify/{raw,txt}`. The other agent's snapshots in `sources/boe/` were not used. Script checks: (1) every `quote`/`quote_more`/`quote_full` (287 in params, plus per-item quotes of `irpf.vc.deductions` and `calendar.deadlines`) is a substring of the fresh text after whitespace/NBSP/em-space/pipe normalisation, both in the version named by `source.version` and in the version in force on 31-12 of the year; (2) all scales recomputed (cuota on every bracket bound) for state, savings and Valencia 2025/2026/2027; RETA tables compared row by row; (3) status checked against BOE sumarios 2026-11-20..2026-12-02 and consolidated amendment notes. Valencian norms were read through their BOE republication (BOE-A-2026-19331, BOE-A-2023-5483, DOGV-r-2022-90328 text); dogv.gva.es itself was not queried. RETA 2026 also cross-checked with the seg-social.es page.

Totals: 105 param-years: **102 ok, 0 mismatch, 3 unsupported** (all three are honest nulls: `reta.brackets` 2027, `reta.tarifa_plana` 2026 and 2027). `verified2` written to every param.

## Claim verdicts

**a. Valencia scale 2026 / 2027 (Ley 5/2026 GV) - CONFIRMED.** Ley 5/2026, de 31-7 (DOGV 10425 of 2026-08-10, BOE 2026-09-17, in force 2026-08-11). Art. 18: "Con efectos para los hechos imponibles devengados desde el 1 de enero de 2026, inclusive, se modifica el artículo 2 de la Ley 13/1997 ..." with 8,8 / 11,7 / 14,6 / 17 / 19,4 / 21,9 / 24,4 / 26,1 / 27,35 / 28,35 / 29,35 %. Because IRPF accrues on 31-12, it applies to the whole tax year 2026 (retroactive; Q1-Q3 pagos fraccionados were made under the old scale). DT 3ª: "Con efectos para los hechos imponibles devengados desde el 1 de enero de 2027, inclusive" 8,7 / 11,6 / 14,5 / 16,9 / 19,3 / 21,8 / 24,3 / 26 / 27,25 / 28,25 / 29,25 %. Cuotas recomputed exactly (2026: 1.056 ... 47.114; 2027: 1.044 ... 46.914). 2025 scale (Ley 9/2022, v2023-01-01, 9 ... 29,5 %) is the one in force for 2025.

**b. Valencian own mínimos - CONFIRMED, gap resolved.** Art. 2 bis Ley 13/1997 was added by art. 3 Decreto-ley 14/2022, de 24-10 (DOGV-r-2022-90328; in force 2022-10-28, "Este decreto ley entrará en vigor el día siguiente a su publicación"; art. 3 has no temporal limit, unlike art. 2 and the DT which say "hasta el 31 de diciembre de 2022"). Preamble: raises mínimos by 10 %, the maximum allowed. First year of effect: tax year 2022 (accrual 31-12-2022), unchanged since (single consolidated version). Amounts = state x 1,10 exactly: 6.105 / 1.265 / 1.540; 2.640 / 2.970 / 4.400 / 4.950 / 3.080; ascendientes 1.265 / 1.540; discapacidad 3.300 / 9.900 / +3.300. Same for 2025, 2026, 2027 (Ley 5/2026 does not touch art. 2 bis). The yaml `note` ("first year not verifiable") is now answerable: 2022.

**c. RDL status - CONFIRMED.** RDL 16/2025: Congreso derogated 2026-01-27 (BOE-A-2026-2024, published 2026-01-28). RDL 2/2026: derogated 2026-02-26 (BOE-A-2026-4667, published 2026-02-28). RDL 3/2026: convalidated 2026-02-26 (BOE-A-2026-4668). RDL 31/2026 convalidated 2026-11-18 (BOE-A-2026-24292). RDL 43/2026 (BOE 2026-11-25, in force 2026-11-26): no convalidation/derogation resolution in BOE through 2026-12-02 (resolutions of 2026-11-18 cover RDL 30-36, of 2026-11-26 cover RDL 37-41); so `pending_convalidation` is correct. The consolidated LIRPF DT 32 history shows the derogation notes for 16/2025 and 2/2026 and re-enactment by RDL 43/2026 art. 2.Tres.

**d. RETA - CONFIRMED.** 2025: Orden PJC/178/2025 art. 18.1: tramos 11-12 base max 4.909,50 (tope máximo 2025) vs 4.139,40 in the DT 1ª RDL 13/2022 table; the Orden governs, data correct. 2026: Orden PJC/297/2026 (BOE 2026-03-31) art. 18.1 same table, max 5.101,20; RDL 3/2026 art. 3.4 (convalidated) keeps the DT 1ª tables "hasta la aprobación de la correspondiente LPGE"; MEI 0,90 (art. 3.2); total 31,5 % = 28,30 + 1,30 + 0,90 + 0,10 + 0,90 (derived). seg-social.es agrees. Tarifa plana 2026: DT 5ª RDL 13/2022 gives 80 EUR only for 2023-2025 and says "A partir del año 2026, el importe ... será fijado por la Ley de Presupuestos Generales del Estado"; RDL 3/2026 states budgets are prorogued ("situación actualmente existente de prórroga presupuestaria") and DA 1ª only keeps Títulos IV and VIII of Ley 31/2022; no 2026 norm (RDL 16/2025, 2/2026, 3/2026, 43/2026, Orden PJC/297/2026) contains a cuota reducida amount (grep "cuota reducida|38 ter|80 euros" empty). So `monthly: null, unknown` is right; blogs saying 80 EUR are not primary sources. 2027: only MEI 1,0 (DT 43ª LGSS) is fixed.

**e. EDS difficult expenses 2026 - CONFIRMED.** RIRPF art. 30 regla 2.ª (v2015-07-12): 5 % of net income, cap 2.000 EUR (LIRPF 30.2.4ª also caps at 2.000). DA 67.1 LIRPF (added by art. 2.Dos RDL 43/2026, effects 2026-01-01): percentages of art. 30 RIRPF "se incrementarán ... en 5 puntos porcentuales, sin que la cuantía resultante de su aplicación pueda superar 3.000 euros anuales" => 10 % / 3.000. Also DA 67.3: counts for the Q4-2026 pago fraccionado. Note the cap reading (total, not increment) is the natural one but untested in practice.

**f. 110.3.c and 32.2 - CONFIRMED.** RIRPF art. 110.3.c: <=9.000: 100; 9.000,01-10.000: 75; 10.000,01-11.000: 50; 11.000,01-12.000: 25 (applies if previous-year net <=12.000); identical in v2018-12-23 and v2027-01-01. LIRPF art. 32.2 (v2023-01-01, unchanged to date): 2.000 base; 6.498 up to 14.047,5, then 6.498 - 1,14 x (RN - 14.047,5) up to 19.747,5, if other income <= 6.500; disability 3.500 / 7.750; 32.2.3º 1.620 up to 8.000, then 1.620 - 0,405 x (income - 8.000) up to 12.000; with art. 20 max 3.700.

## ERRORS list

No numeric or status mismatch found. Findings of lower severity:
1. (doc) `irpf.vc.min_*` notes (2025-2027) say the first year of effect is unverifiable: it is 2022 (DL 14/2022 art. 3). README "Known gaps" should be updated.
2. (incomplete) `activity.m130.rate` 2027 note and `alternative_option` say the 110.5 option is exercised in December; DT 22ª RIRPF (RDL 43/2026 art. 2.Seis) gives March 2027 for 2027 (calendar 2027 has it right).
3. (uncertain) calendar 2026 row "036/037 (censal) Dec 2026" for the 110.5 option: the norm only applies from 2027 and DT 22ª offers March 2027; the author already flags this, suggest removing the row.
4. (omission) `reta.tarifa_plana` 2025: art. 38 ter.10 case (80 EUR for 24 months then 160 EUR) is not captured.
5. (display) 2027 `irpf.vc.general_scale` `quote_more` is stored without `|` separators (journal-XML rendering); content identical to the fresh table.
6. (nuance) 2026 RETA: RDL 3/2026 art. 3.4 points to the DT 1ª tables (tramos 11-12 max 4.139,40) while the Orden fixes 5.101,20 via the tope máximo; the data follow the Orden (correct).

## Per param x year

Result / note (all `on: 2026-12-02`; full text also in each yaml `verified2`).


### `activity.eds.difficult_expenses_pct`

- 2025: **ok** - fresh RIRPF art.30 regla 2.ª v2015-07-12: 5 % sobre rendimiento neto, tope 2.000 EUR; in force all 2025
- 2026: **ok** - DA 67.1 LIRPF (v2026-11-26, RDL 43/2026 art.2.Dos, efectos 1-1-2026): +5 pp over RIRPF art.30 5 % => 10 %; status pending_convalidation correct (no Congreso resolution in BOE sumarios to 2026-12-02; resolutions exist only for RDL 30-41/2026); fallback 5 % correct
- 2027: **ok** - DA 67 applies only to 2026; 2027 reverts to 5 % (RIRPF art.30 v2015-07-12 unchanged in fresh text)

### `activity.eds.difficult_expenses_cap`

- 2025: **ok** - LIRPF art.30.2.4ª v2018-01-01: no superior a 2.000 EUR/año
- 2026: **ok** - DA 67.1: cuantía resultante no puede superar 3.000 EUR (reading: whole resulting amount, not only the increment); pending_convalidation correct; fallback 2.000 correct
- 2027: **ok** - 2.000 EUR (DA 67 is 2026-only)

### `activity.start_reduction_pct`

- 2025: **ok** - LIRPF art.32.3 v2023-01-01 fresh: 20 %, tope 100.000, 50 % rule; value matches
- 2026: **ok** - LIRPF art.32.3 v2023-01-01 fresh: 20 %, tope 100.000, 50 % rule; value matches
- 2027: **ok** - LIRPF art.32.3 v2023-01-01 fresh: 20 %, tope 100.000, 50 % rule; value matches

### `activity.reduction_32_2`

- 2025: **ok** - LIRPF art.32.2 v2023-01-01 fresh: 2.000 base; 6.498/14.047,5/19.747,5/1,14; 6.500 other-income cap; 3.500/7.750; 32.2.3º 1.620/8.000/12.000/0,405; 3.700; requirements a-g incl. 30 %, 70 %, 4.000 unemployment match
- 2026: **ok** - LIRPF art.32.2 v2023-01-01 fresh: 2.000 base; 6.498/14.047,5/19.747,5/1,14; 6.500 other-income cap; 3.500/7.750; 32.2.3º 1.620/8.000/12.000/0,405; 3.700; requirements a-g incl. 30 %, 70 %, 4.000 unemployment match
- 2027: **ok** - LIRPF art.32.2 v2023-01-01 fresh: 2.000 base; 6.498/14.047,5/19.747,5/1,14; 6.500 other-income cap; 3.500/7.750; 32.2.3º 1.620/8.000/12.000/0,405; 3.700; requirements a-g incl. 30 %, 70 %, 4.000 unemployment match

### `activity.supplies_home_office_pct`

- 2025: **ok** - LIRPF art.30.2.5ª.b v2018-01-01: 30 % x m2 afectos/m2 totales
- 2026: **ok** - LIRPF art.30.2.5ª.b v2018-01-01: 30 % x m2 afectos/m2 totales
- 2027: **ok** - LIRPF art.30.2.5ª.b v2018-01-01: 30 % x m2 afectos/m2 totales

### `activity.health_insurance_cap`

- 2025: **ok** - LIRPF art.30.2.5ª.a v2018-01-01: 500 / 1.500 EUR
- 2026: **ok** - LIRPF art.30.2.5ª.a v2018-01-01: 500 / 1.500 EUR
- 2027: **ok** - LIRPF art.30.2.5ª.a v2018-01-01: 500 / 1.500 EUR

### `activity.dietas`

- 2025: **ok** - RIRPF art.9.A.3.a v2023-07-17 fresh: 53,34/91,35 pernocta; 26,67/48,08 sin pernocta
- 2026: **ok** - RIRPF art.9.A.3.a v2023-07-17 fresh: 53,34/91,35 pernocta; 26,67/48,08 sin pernocta
- 2027: **ok** - RIRPF art.9.A.3.a v2023-07-17 fresh: 53,34/91,35 pernocta; 26,67/48,08 sin pernocta

### `activity.m130.rate`

- 2025: **ok** - LIRPF art.101.11.a v2023-01-01 and RIRPF 110.1.a: 20 %
- 2026: **ok** - same, 20 % (art.101.11 reform only from 2027-01-01)
- 2027: **ok** - LIRPF art.101.11.a v2027-01-01 (RDL 43/2026 art.2.Uno): 19 % if INCN < 250.000 EUR, option 110.5; pending_convalidation correct. Gap (not an error): DT 22ª RIRPF (March 2027 window for the 110.5 option in 2027) is in calendar.yaml but not in this param note, which says December

### `activity.m130.deduction_110_3c`

- 2025: **ok** - RIRPF art.110.3.c fresh (v2018-12-23, unchanged in v2027-01-01): <=9.000:100; 9.000,01-10.000:75; 10.000,01-11.000:50; 11.000,01-12.000:25; threshold 12.000
- 2026: **ok** - RIRPF art.110.3.c fresh (v2018-12-23, unchanged in v2027-01-01): <=9.000:100; 9.000,01-10.000:75; 10.000,01-11.000:50; 11.000,01-12.000:25; threshold 12.000
- 2027: **ok** - RIRPF art.110.3.c fresh (v2018-12-23, unchanged in v2027-01-01): <=9.000:100; 9.000,01-10.000:75; 10.000,01-11.000:50; 11.000,01-12.000:25; threshold 12.000

### `activity.m130.exemption_70pct_withholding`

- 2025: **ok** - RIRPF art.109.2 v2007-04-01: 70 % retención en año anterior (apartado 2, not 1)
- 2026: **ok** - same
- 2027: **ok** - RIRPF art.109.2 v2027-01-01 (RDL 43/2026 art.2.Cuatro): INCN <85.000 and cuota diferencial negativa >= pagos; 70 % rule kept; pending_convalidation correct

### `activity.withholding_professional`

- 2025: **ok** - RIRPF art.95.1 v2023-01-26: 15 % / 7 % (start + 2 years); LIRPF 101.5.a 15 %
- 2026: **ok** - RIRPF art.95.1 v2023-01-26: 15 % / 7 % (start + 2 years); LIRPF 101.5.a 15 %
- 2027: **ok** - RIRPF art.95.1 v2023-01-26: 15 % / 7 % (start + 2 years); LIRPF 101.5.a 15 %

### `calendar.deadlines`

- 2025: **ok** - all rows checked: art.111 RIRPF (130: 1-20 Apr/Jul/Oct, 1-30 Jan), art.71.4 RIVA (303), Orden EHA/3111/2009 art.8 (390), Orden HAC/242/2025 (IRPF 2-4 to 30-6-2025), 720/721 1-1..31-3 all quotes present in fresh text
- 2026: **ok** - rows verified incl. Orden HAC/277/2026 art.7.1 (8-4..30-6-2026). Row 036/037 Dec-2026 (art.110.5) quote exists but applicability in Dec 2026 is uncertain (flagged by author); DT 22ª RIRPF gives March 2027
- 2027: **ok** - rows verified incl. DT 22ª RIRPF and DT 7ª RIVA quotes (present in RDL 43/2026 fresh text); IRPF 2026 campaign unknown correctly (no Orden yet)

### `irpf.state.general_scale`

- 2025: **ok** - LIRPF art.63.1 v2021-01-01 fresh; recomputed cuotas 0 / 1.182,75 / 2.112,75 / 4.362,75 / 8.950,75 / 62.950,75 exact; bounds and rates 9,5/12/15/18,5/22,5/24,5 match
- 2026: **ok** - LIRPF art.63.1 v2021-01-01 fresh; recomputed cuotas 0 / 1.182,75 / 2.112,75 / 4.362,75 / 8.950,75 / 62.950,75 exact; bounds and rates 9,5/12/15/18,5/22,5/24,5 match
- 2027: **ok** - LIRPF art.63.1 v2021-01-01 fresh; recomputed cuotas 0 / 1.182,75 / 2.112,75 / 4.362,75 / 8.950,75 / 62.950,75 exact; bounds and rates 9,5/12/15/18,5/22,5/24,5 match

### `irpf.state.savings_scale`

- 2025: **ok** - LIRPF art.66.1 v2024-12-22 fresh; cuotas 0/570/5.190/22.440/35.940 recomputed exact; rates 9,5/10,5/11,5/13,5/15
- 2026: **ok** - LIRPF art.66.1 v2024-12-22 fresh; cuotas 0/570/5.190/22.440/35.940 recomputed exact; rates 9,5/10,5/11,5/13,5/15
- 2027: **ok** - LIRPF art.66.1 v2024-12-22 fresh; cuotas 0/570/5.190/22.440/35.940 recomputed exact; rates 9,5/10,5/11,5/13,5/15

### `irpf.state.min_taxpayer`

- 2025: **ok** - LIRPF art.57 v2015-01-01: 5.550 / +1.150 / +1.400
- 2026: **ok** - LIRPF art.57 v2015-01-01: 5.550 / +1.150 / +1.400
- 2027: **ok** - LIRPF art.57 v2015-01-01: 5.550 / +1.150 / +1.400

### `irpf.state.min_descendants`

- 2025: **ok** - LIRPF art.58 v2015-01-01: 2.400/2.700/4.000/4.500, +2.800 under 3
- 2026: **ok** - LIRPF art.58 v2015-01-01: 2.400/2.700/4.000/4.500, +2.800 under 3
- 2027: **ok** - LIRPF art.58 v2015-01-01: 2.400/2.700/4.000/4.500, +2.800 under 3

### `irpf.state.min_ascendants`

- 2025: **ok** - LIRPF art.59 v2015-01-01: 1.150 (+1.400 over 75), income limit 8.000
- 2026: **ok** - LIRPF art.59 v2015-01-01: 1.150 (+1.400 over 75), income limit 8.000
- 2027: **ok** - LIRPF art.59 v2015-01-01: 1.150 (+1.400 over 75), income limit 8.000

### `irpf.state.min_disability`

- 2025: **ok** - LIRPF art.60 v2015-01-01: 3.000 / 9.000 / +3.000 asistencia
- 2026: **ok** - LIRPF art.60 v2015-01-01: 3.000 / 9.000 / +3.000 asistencia
- 2027: **ok** - LIRPF art.60 v2015-01-01: 3.000 / 9.000 / +3.000 asistencia

### `irpf.state.joint_reduction_marriage`

- 2025: **ok** - LIRPF art.84.2.3º v2010-01-01: 3.400
- 2026: **ok** - LIRPF art.84.2.3º v2010-01-01: 3.400
- 2027: **ok** - LIRPF art.84.2.3º v2010-01-01: 3.400

### `irpf.state.joint_reduction_single_parent`

- 2025: **ok** - LIRPF art.84.2.4º v2010-01-01: 2.150
- 2026: **ok** - LIRPF art.84.2.4º v2010-01-01: 2.150
- 2027: **ok** - LIRPF art.84.2.4º v2010-01-01: 2.150

### `irpf.vc.general_scale`

- 2025: **ok** - Ley 13/1997 art.2 v2023-01-01 (Ley 9/2022 GV, BOE-A-2023-5483): 9/12/15/17,5/20/22,5/25/26,5/27,5/28,5/29,5; cuotas recomputed exact; still the version in force at 31-12-2025 (next version is 2026-08-11)
- 2026: **ok** - Ley 5/2026 GV art.18: "Con efectos para los hechos imponibles devengados desde el 1 de enero de 2026, inclusive"; DOGV 10425 of 2026-08-10, in force 2026-08-11; IRPF accrues 31-12 so whole year 2026 (retroactive vs. in-year payments); 8,8..29,35 and cuotas recomputed exact
- 2027: **ok** - Ley 5/2026 GV DT 3ª, efectos devengados desde 1-1-2027: 8,7/11,6/14,5/16,9/19,3/21,8/24,3/26/27,25/28,25/29,25; cuotas 1.044..46.914 recomputed exact. Quote_more has no | separators (journal table rendering) but content identical

### `irpf.vc.savings_scale`

- 2025: **ok** - LIRPF art.76 v2024-12-22 (state law) = art.66 scale 9,5..15; no Valencian own savings scale in Ley 13/1997
- 2026: **ok** - LIRPF art.76 v2024-12-22 (state law) = art.66 scale 9,5..15; no Valencian own savings scale in Ley 13/1997
- 2027: **ok** - LIRPF art.76 v2024-12-22 (state law) = art.66 scale 9,5..15; no Valencian own savings scale in Ley 13/1997

### `irpf.vc.min_taxpayer`

- 2025: **ok** - Ley 13/1997 art.2 bis.1 (added by art.3 Decreto-ley 14/2022 de 24-10, in force 2022-10-28, no temporal limit) = state x1,10: 6.105/1.265/1.540. First year of effect = tax year 2022 (resolves the author's "not verifiable" note)
- 2026: **ok** - Ley 13/1997 art.2 bis.1 (added by art.3 Decreto-ley 14/2022 de 24-10, in force 2022-10-28, no temporal limit) = state x1,10: 6.105/1.265/1.540. First year of effect = tax year 2022 (resolves the author's "not verifiable" note)
- 2027: **ok** - Ley 13/1997 art.2 bis.1 (added by art.3 Decreto-ley 14/2022 de 24-10, in force 2022-10-28, no temporal limit) = state x1,10: 6.105/1.265/1.540. First year of effect = tax year 2022 (resolves the author's "not verifiable" note)

### `irpf.vc.min_descendants`

- 2025: **ok** - art.2 bis.2: 2.640/2.970/4.400/4.950/+3.080 = state x1,10 exactly
- 2026: **ok** - art.2 bis.2: 2.640/2.970/4.400/4.950/+3.080 = state x1,10 exactly
- 2027: **ok** - art.2 bis.2: 2.640/2.970/4.400/4.950/+3.080 = state x1,10 exactly

### `irpf.vc.min_ascendants`

- 2025: **ok** - art.2 bis.3: 1.265 / +1.540 = state x1,10
- 2026: **ok** - art.2 bis.3: 1.265 / +1.540 = state x1,10
- 2027: **ok** - art.2 bis.3: 1.265 / +1.540 = state x1,10

### `irpf.vc.min_disability`

- 2025: **ok** - art.2 bis.4: 3.300 / 9.900 / +3.300 = state x1,10
- 2026: **ok** - art.2 bis.4: 3.300 / 9.900 / +3.300 = state x1,10
- 2027: **ok** - art.2 bis.4: 3.300 / 9.900 / +3.300 = state x1,10

### `irpf.vc.deductions`

- 2025: **ok** - Ley 13/1997 art.4.Uno n) 20 %/800, 25 %/950, 30 %/1.100; ñ) 10 %/224; t) 10 % cuota íntegra autonómica, bases <= 30.000; art.4.Cuatro limits 30.000/47.000; all item quotes present in version in force at year-end (2025-12-30 / 2026-07-03); compatibility n/ñ confirmed
- 2026: **ok** - Ley 13/1997 art.4.Uno n) 20 %/800, 25 %/950, 30 %/1.100; ñ) 10 %/224; t) 10 % cuota íntegra autonómica, bases <= 30.000; art.4.Cuatro limits 30.000/47.000; all item quotes present in version in force at year-end (2025-12-30 / 2026-07-03); compatibility n/ñ confirmed
- 2027: **ok** - Ley 13/1997 art.4.Uno n) 20 %/800, 25 %/950, 30 %/1.100; ñ) 10 %/224; t) 10 % cuota íntegra autonómica, bases <= 30.000; art.4.Cuatro limits 30.000/47.000; all item quotes present in version in force at year-end (2025-12-30 / 2026-07-03); compatibility n/ñ confirmed

### `iva.rates`

- 2025: **ok** - LIVA art.90.Uno 21 %, art.91.Uno 10 %, art.91.Dos 4 % present
- 2026: **ok** - LIVA art.90.Uno 21 %, art.91.Uno 10 %, art.91.Dos 4 % present
- 2027: **ok** - LIVA art.90.Uno 21 %, art.91.Uno 10 %, art.91.Dos 4 % present

### `iva.place_of_supply_b2b_services`

- 2025: **ok** - LIVA art.69.Uno.1º v2015-01-01 quote present; a contrario consequence flagged by author
- 2026: **ok** - LIVA art.69.Uno.1º v2015-01-01 quote present; a contrario consequence flagged by author
- 2027: **ok** - LIVA art.69.Uno.1º v2015-01-01 quote present; a contrario consequence flagged by author

### `iva.deduction_right_non_subject_exports`

- 2025: **ok** - LIVA art.94.Uno.2º and 1.c) v2021-07-01 present
- 2026: **ok** - LIVA art.94.Uno.2º and 1.c) v2021-07-01 present
- 2027: **ok** - LIVA art.94.Uno.2º and 1.c) v2021-07-01 present

### `iva.annual_regime_2027`

- 2025: **ok** - null correct: regime exists only from 2027-01-01 (RDL 43/2026 art.3)
- 2026: **ok** - null correct (regime from 2027-01-01)
- 2027: **ok** - LIVA arts.163 novovicies-duotricies (RDL 43/2026 art.3.Dos, efectos 1-1-2027): 85.000 EUR, option, 3 pagos a cuenta Apr/Jul/Oct, DT 7ª RIVA March 2027 window; pending_convalidation correct

### `reta.brackets`

- 2025: **ok** - Orden PJC/178/2025 (BOE 2025-02-26) art.18.1 table, all 15 rows min/max recomputed vs quote_full; tramos 11-12 max 4.909,50 (tope máximo 2025) vs 4.139,40 in RDL 13/2022 DT 1ª 2025 table: Orden is right (art.18.1 "con independencia de los rendimientos... base máxima 4.909,50")
- 2026: **ok** - Orden PJC/297/2026 (BOE 2026-03-31) art.18.1: same table, tramos 11-12 max 5.101,20; RDL 3/2026 art.3.4 (convalidated 2026-02-26) keeps DT1 tables; cross-checked with seg-social.es page
- 2027: **unsupported** - value null; no 2027 table or Orden de cotización exists as of 2026-12-02 (RDL 13/2022 DT 1ª.3 calendar not found); null is the correct state

### `reta.contribution_rate`

- 2025: **ok** - Orden PJC/178/2025 art.18.2: CC 28,30; AT/EP 1,30; cese 0,90; FP 0,10; MEI 0,80; derived total 31,4 correct
- 2026: **ok** - Orden PJC/297/2026 art.18.2 / RDL 3/2026 art.3.2: MEI 0,90; others unchanged; total 31,5 correct; seg-social.es agrees
- 2027: **ok** - only MEI 1,0 pp fixed by DT 43ª LGSS (2027); other components null correctly (no 2027 Orden); status unknown correct

### `reta.generic_expense_deduction_pct`

- 2025: **ok** - LGSS art.308.1.c).2ª v2023-01-01: 7 % / 3 % (art.305.2 b,e)
- 2026: **ok** - LGSS art.308.1.c).2ª v2023-01-01: 7 % / 3 % (art.305.2 b,e)
- 2027: **ok** - LGSS art.308.1.c).2ª v2023-01-01: 7 % / 3 % (art.305.2 b,e)

### `reta.tarifa_plana`

- 2025: **ok** - DT 5ª RDL 13/2022 (v2023-01-01): 80 EUR/month 2023-2025; art.38 ter Ley 20/2007 12+12 months. Omission (not error): 38 ter.10 80 then 160 EUR case
- 2026: **unsupported** - monthly null: DT 5ª says from 2026 the amount is fixed by the LPGE; budgets prorogued (RDL 3/2026 exposición: "situación actualmente existente de prórroga presupuestaria"); RDL 3/2026, Orden PJC/297/2026, RDL 16/2025, RDL 2/2026, RDL 43/2026 contain no cuota reducida amount. null/unknown is the correct state; blogs claiming 80 EUR are not primary
- 2027: **unsupported** - monthly null: same reasoning, no LPGE 2027/other norm as of 2026-12-02
