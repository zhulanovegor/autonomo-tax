# Verification of regional IRPF rules, batch B (cm, ct, ex, ga, md, mc, ri), years 2025-2027

Verifier: rules-verifier-b. Date: 2026-12-02. Method: every source re-fetched fresh from the BOE API (`legislacion-consolidada/id/<ID>/texto/indice` + `/bloque/<id>`, Accept: application/xml); amending laws and the STC read from `diario_boe/xml.php?id=<ID>`. Fresh copies: `/private/tmp/claude-regions-verify-b/fresh/<ID>/` and `/private/tmp/claude-regions-verify-b/amend/`. `sources/boe/*` snapshots were NOT used as evidence. For each param and year: (1) every quote and quote_more is a substring of the fresh text (whitespace-normalised) of the version in force at 31-12 of the year; (2) every number in `value` appears in the quotes and equals the text; (3) scale bounds and rates equal the fresh table and cuotas integras were recomputed cumulatively at every bound; (4) retroactivity/effects clauses read directly; (5) all `source.url` return HTTP 200.

Totals: 147 params checked (7 regions x 7 params x 3 years). ok = 144, mismatch = 3, unsupported = 0. Longest single quote string = 400 chars (no quote exceeds the limit). No `derived_fields` and no `retroactive:` key occur in any scope file (`derived_fields` is only referenced by tools/verify_rules.py), so red flag 8 is a no-op for these files. `verified2` was appended to all 147 params (no other field touched; a before/after load of every YAML confirmed all other content is identical).

## ERRORS (exact corrections)

**E1. cm / 2025 / irpf.cm.deductions / source.version (+ provenance), values are correct**
- Field: `value[0].source.version`, `value[0].source` of the a9 item, param-level `source.version` and `also_sources[0].version` (a13): currently `'2025-01-01'` and `'2025-01-01'`. That version does not exist in BOE (BOE versions of Ley 8/2013 art. 9: 2013-11-30, 2019-12-28, 2022-02-08, 2026-03-31). Correct value: `'2026-03-31'` (art. 9 and art. 13, BOE-A-2026-23387).
- Missing key: param `retroactive: {from: 2025-01-01, by: BOE-A-2026-23387, clause: 'DF 6ª', quote: "con excepción de las deducciones fiscales sobre el Impuesto sobre la Renta de las Personas Físicas previstas en su artículo 18, que se aplicarán a hechos imponibles producidos a partir del periodo impositivo iniciado el 1 de enero de 2025."}` (exact text of Disposición final sexta of Ley 1/2026 CLM, read from BOE-A-2026-23387).
- Snapshot: `sources/boe/CM_BOE-A-2014-1368_Ley-8-2013-CLM-medidas-tributarias.txt` was edited (line 3 note + synthetic `--- VERSION fecha_vigencia=2025-01-01 ... [EFECTOS RETROACTIVOS ...]` lines at lines 105 and 161 in blocks a9 and a13). CONTRACT section 9 (Retroactivity) says never edit a saved snapshot. Restore it verbatim. (Same pattern exists in the CN snapshot, out of my scope.)
- Fresh quote proving the 2025 value 500 (art. 9.1, version 2026-03-31): "1. Los contribuyentes podrán deducirse de la cuota íntegra autonómica el 15 por ciento de las cantidades satisfechas por el arrendamiento de la vivienda que constituya o vaya a constituir su residencia habitual en Castilla-La Mancha durante el período impositivo, con un máximo de 500 euros." (the 2022-02-08 version in force without retroactivity says 450 euros).

**E2. ct / 2026 and 2027 / irpf.ct.deductions: omitted rent deduction (rural municipalities)**
- Ley 8/2025, de 30 de julio, del Estatuto de los municipios rurales (BOE-A-2025-16833), art. 61, consolidated block `a6-3`, version 2026-01-01 (DF 10ª: IRPF measures of title V chapter I 'surten efectos a partir del 1 de enero del año posterior a la aprobación', i.e. 1-1-2026). Add item to value for 2026 and 2027, e.g. `id: ct_ded_alquiler_vivienda_habitual_municipio_rural`, `amount_or_pct: {pct: 0.15, cap: 600, special_attention: {pct: 0.20, cap: 600}}`, `limit: {cap_eur: 600, joint_cap_eur: 1200, shared_equally_between_declarants_same_dwelling: true}`, `income_limit: {individual: 30000, joint: 45000, measure: 'base imponible general + ahorro, menos el mínimo personal y familiar (art. 61.3; 61.2.b says salvo el mínimo)'}`, conditions: age <= 35 at devengo, or family unit with children <= 16 enrolled in the local school (not required for children <= 3); NIF of landlord; incompatible with art. 612-3 (art. 61.4).
- Source: `boe_id: BOE-A-2025-16833`, `article: art. 61 Ley 8/2025`, `block: a6-3`, `version: '2026-01-01'`, quote: "1. La persona contribuyente puede deducir el 15 %, hasta un máximo de 600 euros anuales, de los importes pagados en el período impositivo en concepto de alquiler de la vivienda habitual situada en un municipio rural. Este porcentaje es del 20 % si la vivienda habitual se encuentra en un municipio rural de atención especial." quote_more: "3. En el caso de tributación conjunta, si alguno de los declarantes se encuentra en alguna de las circunstancias establecidas por el apartado 2.a), el importe máximo de la deducción es de 1.200 euros, y el límite máximo de la suma de la base imponible general y del ahorro, menos el mínimo personal y familiar, de la unidad familiar es de 45.000 euros."
- Also correct the param `note` (it says Catalonia has no other rent deduction) and add Ley 8/2025 to the 612-3 note (incompatibility). The 2025 file is correct (the law has no effect before 2026).

## WARNINGS (not value errors)

- W1 ri / 2025 / deductions: item `ri_ded_inicio_actividad_agraria_medio_rural` (art. 32.8, 1.000 EUR) correctly present for 2025 (in force at 31-12-2025, Ley 5/2025 from 1-1-2025) but STC 63/2026 annuls it; FJ 4 only protects situations where the deduction was ALREADY APPLIED when the judgment was issued. A 2025 return filed after 22-9-2026 cannot claim it. Recommend an explicit annulled/not-claimable-after-2026-09-22 flag rather than plain `in_force`. Decision: keep in 2025 (historical rule), exclude in 2026/2027 (done correctly).
- W2 ri 2026/2027: art. 31 ter (Ley 9/2025) deflation of scale and mínimos is conditional on IPC La Rioja (Dec) > 3% AND a later bill; no such law exists in BOE, so the unchanged values are right at 2026-12-02. Re-check once a 2027 Rioja budget/medidas law is published.
- W3 No scope file uses `retroactive:` although several versions have effects before publication (ct 2025 DL 5/2025; mc 2025 Ley 3/2025; ex 2026 Ley 2/2026; ri 2025 Ley 5/2025). Not an error: those versions are the ones in force at 31-12 of the year, so the contract's `retroactive` key (for a later version applied to an earlier year) is only required for cm 2025 (E1).
- W4 md 2026/2027 art. 12 ter (studies for under-30s who work) is outside the requested catalogue (rent, birth, childcare, large family, disability, autónomo) but correctly transcribed; harmless.
- W5 2027 files = law in force at 2026-12-02 (no 2027 regional budget/medidas laws published yet for these seven regions); expected to change.

## Red-flag verdicts

1. **Castilla-La Mancha (cm): CONFIRMED real, values OK, provenance defective.** Ley 1/2026 (BOE-A-2026-23387), art. 18 Uno-Cinco raise the cap of arts. 9, 9 bis, 9 ter, 9 quáter, 9 quinquies from 450 to 500 EUR (art. 9.1: 500) and Ocho adds art. 13.3.g; DF 6ª: 'entrará en vigor el día siguiente al de su publicación en el DOCM, con excepción de las deducciones fiscales sobre el IRPF previstas en su artículo 18, que se aplicarán a hechos imponibles producidos a partir del periodo impositivo iniciado el 1 de enero de 2025' (the consolidated BOE text adds the same 'Téngase en cuenta'). So art. 18 deductions apply to tax year 2025 and the 2025 values (500, 612 rural, income limits 12.500/25.000, 27.000/36.000, all other items unchanged by Ley 1/2026) are right. The synthetic snapshot line must be removed and replaced by `retroactive:` (E1). Scale: art. 13 bis v2015-01-01 (cuotas recomputed OK); no own mínimos.
2. **Cataluña (ct): mínimo 5.550 CONFIRMED as the only own amount, unchanged.** Art. 611-2 (a6-2) has a single version (2024-03-15) in the fresh consolidated text; none of DL 5/2025, Ley 8/2025, Ley 11/2026 (BOE-A-2026-24007) or DL 6/2026 touches it (version scan of all 234 blocks of DL 1/2024 and the DL 5/2025 / Ley 8/2025 texts). DL 5/2025 (BOE-A-2025-10270): art. 3.1 rewrites art. 611-1 'con efectos de 1 de enero de 2025' (8 tramos 9,5/12,5/16/19/21,5/23,5/24,5/25,5; cuotas recomputed OK); convalidated by Resolución 201/XV of the Parlament (7-5-2025), published in DOGC 9412 of 14-5-2025 and recorded in the BOE text of the DL ('SE PUBLICA Acuerdo de convalidación'). Scale applies from 1-1-2025 and the same text applies 2026 and 2027. Art. 612-1 (300/150/300 + acogimiento) and 612-3 v2025-08-20 (Ley 8/2025 DF 3 'con efectos a partir del 1 de enero de 2025') verified. One omission found: E2.
3. **Extremadura (ex): OK.** Ley 2/2026 (BOE-A-2026-17839) DF 7ª: 'los apartados de la disposición final segunda relativos al IRPF (apartados uno al dieciséis) ... entrarán en vigor con efectos del 1 de enero del 2026'; the new scale (7,75/9,75/16/17,5/21/23,5/24/24,5/25), art. 3 (30.000/55.000), art. 3 bis (500/1.000/1.200), and unified limits are right for 2026 and 2027; 2025 correctly keeps the 2023-09-15 scale (8/10/...) and pre-reform limits (19.000/24.000; 28.000/45.000). The spelled-out age limit 'menos de treinta y seis años cumplidos' (art. 9.1.a.1ª, in force since 2023-09-15) is captured correctly (quote and condition).
4. **Galicia (ga): OK.** Art. 4 bis (a4-2), single version 2023-01-01 (Ley 7/2022 art. 2, efectos 1-1-2022): 5.789/1.199/1.460; descendientes 2.503/2.816/4.172/4.694 +2.920; ascendientes 1.199/1.460; discapacidad 3.129/9.387 +3.129 asistencia. Identical for 2025, 2026, 2027 (no later version). Scale art. 4 v2023-01-01 recomputed OK. Art. 5 Ley 5/2025 changes (version 2026-01-01) touch only Dieciséis, Veintidós, Veinticuatro, Veinticinco, Veintiséis, none catalogued (diffed).
5. **Madrid (md): OK.** Own scale art. 1 (8,5/10,7/12,8/17,4/20,5; bounds 13.362,22/19.004,63/35.425,68/57.320,40; cuotas OK) and four own mínimos (5.956,65 +1.234,26 +1.502,58; 2.575,85/2.897,83/4.400/4.950 +3.005,16; 1.234,26/1.502,58; 3.219,81/9.659,44 +3.219,81) from Ley 13/2023 'periodos impositivos que se inicien a partir del 1 de enero de 2023'. Art. 12 ter added by Ley 6/2025 DF 1.4; DF 6ª 'La presente ley entrará en vigor el día 1 de enero de 2026' so 2026/2027 only: confirmed, absent in 2025 as it should be. No quote string > 400 chars (max 400 in the scope, in mc).
6. **Murcia (mc): CONFIRMED.** Ley 3/2025 (BOE-A-2025-16147) art. 55: 'Con efectos desde el 1 de enero de 2025 y vigencia indefinida' for apartados cinco (5-6), diez (disability 120 -> 150 EUR, limit 19.000/24.000 -> 40.000 individual or joint), once (conciliación, 34.000), trece (rent: 24.380 -> 40.000, <= 40 years), diecisiete, dieciocho, and new diecinueve. Fresh a1 v2025-07-25 equals the YAML for all 7 items; art. 2 scale v2019 unchanged.
7. **La Rioja (ri): OK with W1/W2.** Art. 31 bis (a3-12, v2018-02-01, Ley 2/2018, from 1-1-2018): descendants disability 3.300 / 9.900, asistencia unchanged 3.000 -> `descendants_override` correct. STC 63/2026: Pleno, 22-9-2026, recurso 3001-2026, BOE-A-2026-22714 (BOE no. 269, 29-10-2026); fallo declares unconstitutional and null apartado 1 of the single article of Ley 5/2025 (art. 32.8 of Ley 10/2017); FJ 4 limits effects (already-applied deductions not revisable, no refund claims). Consolidated art. 32 v2026-10-29 reads '8. (Anulado)'. 2026/2027 files correctly exclude it; 2025 keeps it (W1).
8. **derived_fields:** none in any of the 21 files; the only occurrence is in tools/verify_rules.py. Nothing to check by hand. All numbers were nevertheless matched against quote text by script and spot-checked by hand.

## Per region x param x year

Legend: ok = quote(s) present in fresh text of the version in force at 31-12, all numbers equal the text; mismatch = see ERRORS. Fresh versions used are in each `verified2.note` inside the YAML.

### cm - Castilla-La Mancha

| param | 2025 | 2026 | 2027 |
|---|---|---|---|
| irpf.cm.general_scale | ok | ok | ok |
| irpf.cm.savings_scale | ok | ok | ok |
| irpf.cm.min_taxpayer | ok | ok | ok |
| irpf.cm.min_descendants | ok | ok | ok |
| irpf.cm.min_ascendants | ok | ok | ok |
| irpf.cm.min_disability | ok | ok | ok |
| irpf.cm.deductions | mismatch (E1) | ok | ok |

General scale art. 13 bis v2015-01-01 (cuotas 1.182,75/2.112,75/4.362,75/8.950,75 recomputed). Mínimos: no own amounts (all blocks of fresh Ley 8/2013 searched), state values via art. 56.3.

### ct - Cataluña

| param | 2025 | 2026 | 2027 |
|---|---|---|---|
| irpf.ct.general_scale | ok | ok | ok |
| irpf.ct.savings_scale | ok | ok | ok |
| irpf.ct.min_taxpayer | ok | ok | ok |
| irpf.ct.min_descendants | ok | ok | ok |
| irpf.ct.min_ascendants | ok | ok | ok |
| irpf.ct.min_disability | ok | ok | ok |
| irpf.ct.deductions | ok | mismatch (E2) | mismatch (E2) |

Scale art. 611-1 v2025-03-27 (cuotas 1.187,50/2.375/4.135/7.935/15.890/22.940/36.415 recomputed). Mínimo 611-2 = 5.550 only. Deductions: 612-1 and 612-3 verified; no childcare/large-family/disability/autónomo deduction exists in Libro sexto (art. list 612-1..612-15 read); 612-15 (celiac) only if no aid system by 31-12-2026 and out of scope.

### ex - Extremadura

| param | 2025 | 2026 | 2027 |
|---|---|---|---|
| irpf.ex.general_scale | ok | ok | ok |
| irpf.ex.savings_scale | ok | ok | ok |
| irpf.ex.min_taxpayer | ok | ok | ok |
| irpf.ex.min_descendants | ok | ok | ok |
| irpf.ex.min_ascendants | ok | ok | ok |
| irpf.ex.min_disability | ok | ok | ok |
| irpf.ex.deductions | ok | ok | ok |

Scales: 2025 v2023-09-15 (cuotas 996/1.771/2.411/4.336/9.544/14.291/18.851/23.996), 2026-27 v2026-08-05 (964,88/1.720,50/2.360,50/4.285,50/9.493,50/14.240,50/18.800,50/23.945,50). No own mínimos.

### ga - Galicia

| param | 2025 | 2026 | 2027 |
|---|---|---|---|
| irpf.ga.general_scale | ok | ok | ok |
| irpf.ga.savings_scale | ok | ok | ok |
| irpf.ga.min_taxpayer | ok | ok | ok |
| irpf.ga.min_descendants | ok | ok | ok |
| irpf.ga.min_ascendants | ok | ok | ok |
| irpf.ga.min_disability | ok | ok | ok |
| irpf.ga.deductions | ok | ok | ok |

Scale cuotas 1.168,68/2.110,38/4.215,96/8.779,16 recomputed; bounds 12.985,35/21.068,60 consistent (resto columns sum).

### md - Madrid

| param | 2025 | 2026 | 2027 |
|---|---|---|---|
| irpf.md.general_scale | ok | ok | ok |
| irpf.md.savings_scale | ok | ok | ok |
| irpf.md.min_taxpayer | ok | ok | ok |
| irpf.md.min_descendants | ok | ok | ok |
| irpf.md.min_ascendants | ok | ok | ok |
| irpf.md.min_disability | ok | ok | ok |
| irpf.md.deductions | ok | ok | ok |

Scale cuotas 1.135,79/1.739,53/3.841,42/7.651,10 recomputed. BOCM-m-2010-90068 is served by the BOE API (BOE-A-2010-90068 original).

### mc - Murcia

| param | 2025 | 2026 | 2027 |
|---|---|---|---|
| irpf.mc.general_scale | ok | ok | ok |
| irpf.mc.savings_scale | ok | ok | ok |
| irpf.mc.min_taxpayer | ok | ok | ok |
| irpf.mc.min_descendants | ok | ok | ok |
| irpf.mc.min_ascendants | ok | ok | ok |
| irpf.mc.min_disability | ok | ok | ok |
| irpf.mc.deductions | ok | ok | ok |

Scale cuotas 1.182,75/2.050,75/3.886,15/8.540,15 recomputed. No own mínimos (searched all blocks).

### ri - La Rioja

| param | 2025 | 2026 | 2027 |
|---|---|---|---|
| irpf.ri.general_scale | ok | ok | ok |
| irpf.ri.savings_scale | ok | ok | ok |
| irpf.ri.min_taxpayer | ok | ok | ok |
| irpf.ri.min_descendants | ok | ok | ok |
| irpf.ri.min_ascendants | ok | ok | ok |
| irpf.ri.min_disability | ok | ok | ok |
| irpf.ri.deductions | ok | ok | ok |

Scale cuotas 996/1.817,50/3.857,50/4.711,90/6.541,90/8.441,90/23.141,90 recomputed. No own mínimos except art. 31 bis (descendants disability).

