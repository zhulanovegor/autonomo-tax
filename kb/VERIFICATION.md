# VERIFICATION of kb/ (adversarial pass, 2026-12-02)

Method: every DGT id cited in kb/ (deductions.yaml, topics/*.md, eval/questions.yaml) was re-fetched fresh from PETETE (POST /consultas/do/search by NUM-CONSULTA, then GET /consultas/do/document). Stored KB excerpts were not used. Laws were re-fetched from the BOE open-data API (consolidated text, latest `version` of each block). RDL 43/2026 was read from the BOE daily XML (BOE-A-2026-24701; the consolidated API has no standalone entry for it, but its changes already appear in consolidated LIRPF DA 67, RD 1007/2023 DF 4, RIVA 71, RIRPF 109/110).

Totals: 33 distinct DGT ids cited in KB content (V6187-26 added 2026-12-12 in the weekly update, fetched fresh from PETETE). 33/33 exist in PETETE, and all 22 dates stored in deductions.yaml equal the PETETE "Fecha salida". Support: 29 supports (incl. 2 with minor caveats), 3 partially, 1 contradicts the way the KB uses it (V5569-26). Extra: V1234-25 (README example only, irrelevant: LIRPF art. 17 study aid) exists; V1274-25 sits in kb/sources/dgt but is cited nowhere (it is relevant to art. 93 and supports V2477-24).

## 1. DGT table

| id | exists | date (PETETE) | normativa | KB claim attached | supports? | note |
|---|---|---|---|---|---|---|
| V0031-24 | yes | 13/02/2024 | LIRPF 28 | mobile line + handset deductible only if exclusive; handset via amortization | supports | |
| V0244-20 | yes | 04/02/2020 | LIRPF 28; LIVA 93 ss; RIRPF 22 | computer = amortization (simplified table); IVA none if mixed unless bien de inversión | supports | quote also gives LIVA 108.Dos.5º threshold 3.005,06 € that the KB omits (see E5) |
| V0494-16 | yes | 08/02/2016 | LIRPF 32.3 | activity abroad in prior year blocks the 20% start reduction | supports | facts: same activity done in UK in 2014; see deep check a |
| V0511-26 | yes | 05/03/2026 | LIRPF 28-30; RIRPF 22 | owned dwelling: proportional amortization (no land), IBI, intereses, basuras, comunidad, RC seguro | supports | case is an OWNED house; item `home_ibi_community` correctly limits to owners |
| V0515-22 | yes | 14/03/2022 | LIRPF 28 | gastos devengados before start not deductible in IRPF; IVA via LIVA 111-113 | supports | caveat: DGT defines start by RGAT 9.4 (any purchase/payment), not by alta (E7) |
| V0564-25 | yes | 31/03/2025 | CDI Chile; LIRPF 2, 27 | resident taxed on world income; no art. 7 exemption; 130 due | partially | supports world income, no exemption, 130 (subject to RIRPF 109.2). Does NOT address "no split-year / whole 2026" (that rests on LIRPF 12) |
| V0579-26 | yes | 11/03/2026 | LIVA 4, 5, 69, 94; RIRPF 109 | services to UK client not subject; input IVA deductible (94.Uno.2º); 130 due | supports | DGT: "estará obligada ... excepto que le fuera de aplicación lo dispuesto en el citado apartado 2 del artículo 109" and then reasons that a non-resident payer has no duty to withhold |
| V0849-21 | yes | 12/04/2021 | LIRPF 27-32; RIRPF 22 | client meals deductible if required by activity, limit 1% turnover; renting of scanner | supports | cited under `office_supplies` only for renting (marginal). Same DGT contradicts the KB car verdict (E1) |
| V0899-26 | yes | 23/04/2026 | CDI Spain-Switzerland; TRLIRNR | residency: 183 d / núcleo; non-resident period taxed as IRNR via base fija | partially | DGT expressly "presumes" facts (no 2025 residency) and says núcleo de intereses is a question of fact; KB wording "DGT исходила из" is accurate, but KB must not present it as a ruling |
| V1153-26 | yes | 20/05/2026 | LIRPF 28; RIRPF 22 | rent: proportional to afecta part; suministros 30% x m2 | supports | see deep check d |
| V1178-26 | yes | 20/05/2026 | LIRPF 28, 30 | tomador must be the autónomo; 500 €/person | supports | case: tomador = sociedad. Spouse-as-tomador is an extrapolation (U3) |
| V1184-22 | yes | 26/05/2022 | LIRPF 28, 30; LIS 10, 15 | manutención needs correlation, restauración/hostelería, electronic payment; factura not privileged proof | supports | |
| V1425-18 | yes | 29/05/2018 | LIRPF 32.3 | >50% of income from a prior employer blocks 32.3 | supports | applies ONLY to the 50% rule (facts: employee in NL, no activity). It is NOT authority for "activity abroad blocks start" |
| V1510-26 | yes | 12/06/2026 | LIRPF 30.2.5ª.a | children: <25 AND cohabiting; 500/1.500 € | supports | |
| V1606-26 | yes | 17/06/2026 | LIRPF 28; LIVA 93, 94, 108 | phone later afectado: amortize on valor de afectación (RIRPF 23.1); other personal phone does not prove exclusivity | supports | also: IVA on a phone bought for personal use is never deductible (LIVA 93.Cuatro) |
| V1675-25 | yes | 16/09/2025 | LIRPF 28.1 | RC premiums = activity expense (even after cessation) | supports | |
| V1921-19 | yes | 22/07/2019 | LIVA 69-72; RIRPF 109 | no retención by non-resident payer so 130 stays due | supports | |
| V1950-24 | yes | 11/09/2024 | RGAT 42 bis | instrumental account at a foreign platform is reportable on 720; gananciales spouse also files | supports | |
| V2321-20 | yes | 07/07/2020 | LIRPF 28.1 | depreciable base = price + costs less residual value | supports | |
| V2350-21 | yes | 18/08/2021 | LIRPF 28 | manutención requires electronic payment | supports | applies to manutención only |
| V2472-25 | yes | 11/12/2025 | LIRPF 19, 28, 30, 31; LIS 10 | RETA regularization belongs to the year of regularization | supports | |
| V2477-24 | yes | 09/12/2024 | LIRPF 93; RIRPF 113-120 | autónomo cannot opt for art. 93 except 93.1.b.3º/4º | supports | deep check g |
| V2511-25 | yes | 16/12/2025 | LIVA 69 | programmer for US platform: not subject (69.Uno.1º) | supports | |
| V2554-23 | yes | 25/09/2023 | LIRPF 28-30; LIVA 4-5, 93-95, 108; RIRPF 22 | mixed mobile line = nothing; home internet = 30% rule + temporal/registry/justification | supports | deep check c. BUT same DGT says IVA on home internet of a partly-afecta dwelling is deductible proportionally (E4) |
| V2639-25 | yes | 23/12/2025 | LIRPF 27-32; RIRPF 22-39 | EMBA/master deductible in full if related; factura + libro registro | supports | |
| V2984-21 | yes | 24/11/2021 | LIRPF 27-32 | course deductible in full if related (question of fact) | supports | |
| V3116-21 | yes | 14/12/2021 | LIVA 4, 5, 13, 17, 69, 84-86 | online software = service, ISP 84.Uno.2º; ROI (RGAT 3.3); 349 | supports | DGT ties NIF-IVA to services from suppliers "establecidos en la Comunidad"; the RGAT 3.3.b text it quotes is wider (U4) |
| V5303-16 | yes | 14/12/2016 | LIVA 69, 70, 84, 164; LGT 106; TRLIRNR | factura obligatory also for non-sujetas (RD 1619/2012 art. 2); foreign supplier invoice format by supplier's State | partially | invoice-format rule is stated for suppliers in ANOTHER MEMBER STATE only; KB extends to US (U5) |
| V5350-26 | yes | 28/07/2026 | LIRPF 32 | second activity in same year gets no start reduction | supports | |
| V5368-26 | yes | 28/07/2026 | LIRPF 32.3 | non-resident with PE, later resident: no "start" in IRPF year | supports | case = earlier activity in SPAIN via PE, not activity abroad |
| V6187-26 | yes | 30/11/2026 | LIRPF 32.3 | >50% of income from former (foreign) employer of the previous year: no start reduction | supports | fetched 2026-12-12 (weekly update); answers only the 50% rule, not the foreign-activity "start" question |
| V5569-26 | yes | 16/09/2026 | LIRPF 29; RIRPF 22 | KB: turismo deduction "no / 0%"; "even with exclusive use need exclusive afectación and outside 22.4 exceptions" | CONTRADICTS KB verdict | DGT: turismo registered and used exclusively in the activity IS afecto and deductible; any private use = nothing. See E1 |
| V5672-26 | yes | 30/09/2026 | LIRPF 28 | rent of housing near client (Rome) not deductible: no correlation | supports | |

## 2. Law citations checked (BOE consolidated, version for 2026)

| Citation (as used) | Result |
|---|---|
| LIRPF 32.3 (vig. 2023-01-01) | OK, text identical to what DGT quotes |
| LIRPF 32.2.1º-3º, 32.2.2º a-g | OK; 70% test is 32.2.2º.f (LIRPF), not RIRPF 26 |
| LIRPF 30.2.1ª, 2ª, 3ª, 4ª, 5ª a/b/c (vig. 2018) | OK; 4ª still says cap 2.000 € (overridden for 2026 by DA 67) |
| LIRPF DA 67 (vig. 2026-11-26, from RDL 43/2026 art. 2.Dos) | OK: +5 pp, max 3.000 €, 4T 2026 130 |
| LIRPF 9.1, 12, 80, 93 (vig. 2024-12-22), 28.1, 28.3, 29.2, 68.3 | OK |
| LIRPF 101.11 / RIRPF 109.2 / 110.5 (RDL 43/2026 art. 2 Uno, Cuatro, Cinco) | OK as described (20%, 19% if <250k or no prior activity, option 25% x tipo medio, 130 relief <85k + cuota diferencial negativa; professionals >=70% retention). Note: relief applies only from 2027 |
| RIRPF 9.A.3 (26,67 / 53,34 / 48,08 / 91,35), 22.1-4, 23.1, 30.1ª, 30.2ª, 26.1, 110.1.a | OK |
| LIVA 69.Uno.1º, 84.Uno.2º.a, 94.Uno.2º, 95.Dos.2º, 95.Tres.1ª-2ª, 96.Uno.5º | OK |
| LIVA 108.Dos.5º (3.005,06 €) | exists; KB never cites it (E5) |
| LIVA 96.Uno.3º and 6º (food/hospitality IVA only if IRPF-deductible) | KB `meals_dietas` says nothing about IVA on restaurants (omission) |
| LIVA 163 novovicies-duotricies (RDL art. 3) | OK: <=85.000 €, 3 pagos abril/julio/octubre, renuncia 3 años; new entrants can apply in current year |
| RIVA 71.1, 71.7 | OK (current consolidated version already includes the 2027 exemption from 390) |
| RD 1619/2012 art. 2.1, 6.1 (a-n), 8 bis | OK; recipient NIF in invoice is mandatory only in the cases of 6.1.d 1º-2º (E8) |
| RD 1007/2023 art. 3.1.b, DF 4 (as amended by RDL 43/2026 DF 1, RDL 15/2025, RD 254/2025) | OK, see deep check i |
| RD 238/2026 DF 4.1 a/b; Orden HAC/1028/2026 DF única (BOE 5.10.2026, vig. 6.10.2026) | OK |
| LIS 11, 12.3.e (300 €/25.000 €), 15.e (1%) | OK |
| LIS 15.f cited for fines | WRONG paragraph: fines, sanctions, recargos = 15.c (E3) |
| LIS 102-103 (ERD amortization) | exist; relevance to EDS simplified is a KB "todo" |
| Ley 20/2007 art. 38 ter (1, 2, 6), arts. 11-12 (75%, TRADE) | OK. 80 € only guaranteed 2023-2025 (DT 5 RDL 13/2022); 2026 amount unsupported (KB admits) |
| Orden PJC/297/2026 art. 18 (table, 28,30/1,30/0,90 MEI) and art. 3.5 (cese 0,90) | OK, table numbers match to the cent; 544 € arithmetic OK (1.732,03 x 31,4%) |
| Convenio Spain-Georgia arts. 4.2, 7, 14, 24.2.a (BOE-A-2011-9527) | OK |
| RGAT 42 bis.4.e/5, 42 ter.4.c/5 (50.000 €, 1 Jan-31 Mar, +20.000 € rule) | OK. KB omits the "subsequent years only if +20.000 €" rule |
| LGSS 308 and "7%" generic deduction | NOT verified (fetched LGSS file did not return art. 308 text); KB already flags it as unverified |
| RDL 43/2026 art. 3 / DT 7ª RIVA (March 2027 window) | OK |

## 3. Deep-check verdicts

**a. Art. 32.3 LIRPF: prior activity abroad kills the 20% start reduction. CONFIRMED (confidence ~85-90%).**
- Law: "se entenderá que se inicia una actividad económica cuando no se hubiera ejercido actividad económica alguna en el año anterior a la fecha de inicio de la misma". No territorial qualifier. Only carve-out: activities "en cuyo ejercicio se hubiera cesado sin haber llegado a obtener rendimientos netos positivos".
- V0494-16 (UK designer, same activity in UK in 2014, start in Spain 1.5.2015): "al haber desarrollado en 2014 una actividad económica no podrá aplicar en 2015 la reducción por inicio de actividad". This is the only directly on-point ruling found.
- V1425-18 is NOT a foreign-activity authority: it applies the separate 50% employer rule ("todos los ingresos ... proceden de una entidad de la que la consultante ha obtenido rendimientos de trabajo en 2016"). V5368-26 concerns an earlier activity carried out in Spain through a PE as non-resident, not activity abroad. V5350-26: second activity in the same year gets nothing.
- Caveats: (1) only one ruling on foreign activity, and it involved the same activity; reasoning is generic. (2) DGT reads "año anterior" as the preceding calendar year (V0494-16: "el año inmediato anterior ..., es decir, en 2014"; V1425-18: "el período impositivo será el 2016"); the KB's claim "сроки от даты начала, не календарный год" has no DGT support (moot where the foreign activity ran in both the preceding calendar year and the rolling 12-month window). (3) Escape hatch is only an activity ceased without ever positive net income; a foreign sole-trader activity with profit blocks. (4) Not checked: TEAC/court practice.

**b. Art. 32.2.1º needs >=70% income under retención and is incompatible with difícil justificación. CONFIRMED (~95%).**
- LIRPF 32.2.2º.f: "Que al menos el 70 por ciento de los ingresos del período impositivo estén sujetos a retención o ingreso a cuenta." Location is the LIRPF; RIRPF 26.1 only says the requirements of 32.2.2º LIRPF plus the formal duties of art. 68 apply.
- Incompatibility: 32.2.2º.a "si se determina con arreglo a la modalidad simplificada ..., la reducción será incompatible con lo previsto en la regla 4.ª del artículo 30.2"; RIRPF 30.2ª: "no resultará de aplicación dicho porcentaje de deducción cuando el contribuyente opte por la aplicación de la reducción prevista en el artículo 26.1".
- Non-resident payer without PE does not withhold: V1921-19 "al ser el pagador ... una entidad no residente en España no existirá la obligación de retención"; V0579-26 same via RIRPF 76.1.c-d. Other 32.2.2º conditions (gastos <=30%, no employment income) are additional.

**c. Mixed-use mobile = 0% (V2554-23). CONFIRMED (~95%), and it is about phones (a lawyer's mobile line), not cars.**
- IRPF: "Como en el caso planteado, la línea de telefonía móvil se utiliza indistintamente tanto para fines particulares como para fines profesionales, no podrá deducir gasto alguno."
- IVA: "no serán deducibles en ninguna cuantía las cuotas soportadas por los gastos de telefonía móvil". V1606-26 adds the handset is not a bien de inversión for IVA and "la titularidad de otra línea telefónica u otro teléfono para uso personal no acredita esa utilización exclusiva". Handset amortizes only if the line is exclusive (V0031-24).
- Limit: the "0%" is stated for the LINE; V2554-23 is silent on a handset in mixed use (V1606-26/V0031-24 imply the same exclusivity test).

**d. Rent of the home = share of affected area, not 30% (V1153-26). CONFIRMED (~90%).**
- V1153-26: "podrá deducirse los gastos derivados del arrendamiento de la vivienda proporcionalmente a la parte de la vivienda afectada a la actividad económica"; the 30% x m2 rule is quoted only for "gastos de suministros" (LIRPF 30.2.5ª.b, vivienda habitual).
- Caveats: DGT does not fix the m2 ratio for rent (the m2 share, e.g. 10/80 = 12,5%, is the KB's metric); requires an area "susceptible de aprovechamiento separado e independiente" (RIRPF 22.3); co-ownership percentage matters for owners (V0849-21); retención 19%/modelo 115 question is open (KB flags it).

**e. Health insurance: tomador, per-person cap, family. CONFIRMED (~90%).**
- V1178-26: "se exige que el tomador de dicho seguro sea, en este caso, el propio consultante que es la persona que ejerce la actividad económica"; limit "500 euros por cada una de las personas señaladas ... o de 1.500 euros".
- V1510-26: for children "una doble condición: convivencia y ser menor de 25 años".
- Unsupported extension: V1178-26's tomador was a sociedad; the KB also says "tomador - супруг: нельзя". Plausible by the same reasoning (art. 14 Ley 50/1980) but no DGT.

**f. Services to a company outside the EU (e.g. UAE) not subject to IVA; full input IVA deduction. CONFIRMED (~90%).**
- LIVA 69.Uno.1º localizes B2B services where the recipient has its sede/PE; non-EU recipient = not in TAI. V0579-26: "la prestación de tales servicios no estará sujeta al Impuesto sobre el Valor Añadido español"; and "tendrá derecho a la deducción de los gastos relacionados con su actividad ya que, de realizarse en territorio de aplicación del Impuesto, hubiesen generado tal derecho" (94.Uno.2º). V2511-25 same for a US platform.
- Caveats: no DGT concerns a UAE recipient or an employment/payout platform as invoicee; must be a business acting as such; deduction still subject to LIVA 95 (afectación exclusiva).

**g. Art. 93 closed to autónomos. CONFIRMED (~90%).**
- V2477-24: "con la salvedad de los citados supuestos 3º. y 4.º de la letra b) del artículo 93.1 de la LIRPF, no es posible optar por la aplicación del régimen especial". Ley 28/2022 (in force 1.1.2023) is what created the "emprendedora" (ENISA report) and "altamente cualificado/startup/I+D+i >40%" routes; for emprendedores RIRPF 113.2 requires the ENISA report and the residence authorization BEFORE moving to Spain. The user has already moved (Sept 2026), so the ENISA route is practically closed too. Employee-teleworker route (93.1.b.1º) is not for autónomos. V1274-25 (uncited in KB) reinforces: the only activities allowed under the regime are emprendedora / startup / I+D+i.
- KB mentions the 3º/4º exceptions but not the ENISA-before-displacement requirement.

**h. Expenses accrued before alta not deductible (V0515-22). CONFIRMED with one nuance (~80%).**
- V0515-22: "habida cuenta de que se trata de gastos cuyo devengo se produjo con anterioridad al inicio de su actividad económica, no serán deducibles en la determinación del rendimiento neto". IVA: cuotas before start deductible via LIVA 111-113 if intention is confirmed by objective elements.
- Nuance (E7): DGT defines start by RGAT 9.4: "se entenderá producido el comienzo de una actividad ... desde el momento que se realicen cualesquiera entregas, prestaciones o adquisiciones de bienes o servicios, se efectúen cobros o pagos ...". So "inicio" is not automatically the alta date; setup purchases with the aim of the activity could themselves be the start. KB `expenses_before_alta` hard-codes alta date.

**i. VeriFactu / e-invoicing dates. MOSTLY CONFIRMED (~85%), one ERROR (E2).**
- Orden HAC/1028/2026: published 5.10.2026, "entrará en vigor el día siguiente" (6.10.2026), starting the clocks of RD 238/2026. RD 238/2026 DF 4.1: 12 months (volume >8 M€) / "Veinticuatro meses después, para el resto" => e-invoicing ~6.10.2027 / ~6.10.2028. Art. 8 bis RD 1619/2012 applies only if the recipient has sede/PE/domicilio in Spain (non-Spanish client out).
- VeriFactu: RD 1007/2023 DF 4 as amended by RDL 43/2026 DF 1: obligados of art. 3.1 must adapt "cuando se produzca el transcurso del plazo previsto en la letra b) del apartado 1 de la disposición final cuarta del Real Decreto 238/2026" = the 24-month term, for ALL art. 3.1 obligados. The KB wrongly says >8 M€ gets 12 months for VeriFactu. Software producers: 9 months (OK). For the user: ~6.10.2028.

**j. 2026 difícil justificación = 10%, cap 3.000 €. CONFIRMED (~95%).**
- Before the RDL: RIRPF 30.2ª "el porcentaje del 5 por ciento sobre el rendimiento neto, excluido este concepto, sin que la cuantía resultante pueda superar 2.000 euros anuales" and LIRPF 30.2.4ª ("no podrá ser superior a 2.000 euros anuales").
- LIRPF DA 67.1 (RDL 43/2026 art. 2.Dos, effect 1.1.2026, in force 26.11.2026): "se incrementarán para dicho periodo impositivo en 5 puntos porcentuales, sin que la cuantía resultante de su aplicación pueda superar 3.000 euros anuales"; DA 67.3: counts for "pago fraccionado correspondiente al cuarto trimestre de 2026".
- Open: RDL needs convalidation; RDL preamble says Cortes were dissolved (RD 806/2026), elections 29.11.2026, new chambers 23.12.2026. The KB says "convalidado Congreso (30 дней)"; actual convalidation status/venue not verifiable here.

## 4. ERRORS (concrete, with correction)

| # | file / item | what is wrong | correct statement and source |
|---|---|---|---|
| E1 | deductions.yaml `car_turismo` (verdict "no", share "0%", conditions, `summary_ru` of V5569-26); eval q13e, q20 (`no`; "Нужна afectación exclusiva и исключение art. 22.4") | Presents turismo as non-deductible for IT and says exclusive use is not enough without an art. 22.4 exception. | V5569-26 (and V0849-21): a turismo registered in the books and used EXCLUSIVELY in the activity is afecto and its amortization/fuel/maintenance are deductible; the 22.4 list matters only to tolerate incidental private use, which for non-listed activities is NOT tolerated ("si el vehículo se utiliza también para fines particulares no se podrá considerar afecto"). Proper verdict: `depends` (0% if any private use; burden of proof on taxpayer). RIRPF 22.2, 22.4. |
| E2 | topics/verifactu_factura_electronica.md, Коротко ("для тех, у кого оборот >8 млн € — 12 месяцев, ~6.10.2027") | 12-month term is applied to VeriFactu. | RD 1007/2023 DF 4 (RDL 43/2026 DF 1) refers only to letra b) of RD 238/2026 DF 4.1 (24 months) for all art. 3.1 obligados. 12 months applies only to the e-invoicing duty of >8 M€ operators. |
| E3 | deductions.yaml `fines_penalties` law: LIS art. 15.f | Wrong paragraph. | Fines, sanctions, recargos del período ejecutivo and late-filing surcharge: LIS 15.c. 15.f is "gastos de actuaciones contrarias al ordenamiento jurídico". |
| E4 | deductions.yaml `iva_deduction_general` ("смешанные (мобильный, личный интернет) — не вычитается"), `home_internet`, `home_utilities` (no IVA mention) | Ignores that IVA on suministros of a partly-afecta vivienda is deductible proportionally. | V2554-23 (citing TEAC 19.7.2023 unification of criterio, Directive art. 168 bis): "serán deducibles las cuotas del Impuesto soportadas ... por los gastos de suministros, como el gasto de internet vinculado a su vivienda siempre que la misma se encuentre afecta parcialmente ... de forma proporcional a su utilización". Only the mobile line is 0% for IVA. (The IRPF side stays 30% x m2.) |
| E5 | deductions.yaml `laptop` (IVA "на bien de inversión — пропорционально"), eval q23 | Omits the 3.005,06 € threshold, so a mixed-use laptop looks partly deductible. | LIVA 108.Dos.5º: goods under 3.005,06 € are not bienes de inversión, so 95.Tres.1ª partial deduction does not apply; mixed use = no IVA (V0244-20, V1606-26 for phones). Exclusive use = 100%. |
| E6 | topics/cambios_2027_rdl_43_2026.md Источники | Cites a local file `sources/boe/BOE-A-2026-24701_RDL-43-2026.txt` that does not exist in kb/sources/boe (README rule 1/3 says sources must be stored). | File missing; RDL text exists at BOE-A-2026-24701 (XML at boe.es/diario_boe/xml.php?id=BOE-A-2026-24701). Add the file or drop the claim. |
| E7 | deductions.yaml `expenses_before_alta`, `health_insurance_prepaid`; topics (first-quarter transition) | Treats the alta date as the start-of-activity boundary without caveat. | V0515-22 itself recalls RGAT 9.4: start = first purchases/payments/etc. made to intervene in production. Boundary is the real start, which may precede 036; document it. |
| E8 | topics/iva_servicios_cliente_no_ue.md rule 1 ("NIF ... получателя" as mandatory content) | Overstated. | RD 1619/2012 art. 6.1.d: recipient NIF is mandatory only for intra-EU deliveries or when the recipient is the sujeto pasivo; for a non-EU recipient it is optional good practice. |

## 5. UNSUPPORTED claims (no primary source in KB or none found)

| # | file / item | claim | status |
|---|---|---|---|
| U1 | topics/reduccion_inicio_actividad_32_3.md rule 2 | "сроки от даты начала, не календарный год" | DGT V0494-16/V1425-18 use the preceding calendar year; no source for rolling-12-month reading (moot for this user) |
| U2 | reta_tarifa_plana_regularizacion.md; q01a; deductions `reta_cuota` | Tarifa plana = 80 €/month in 2026 | law fixes 80 € only for 2023-2025 (DT 5 RDL 13/2022); 2026 amount comes from LPGE not located. KB admits "todo" |
| U3 | `health_insurance`, `expenses_spouse_name` | "tomador - супруг: нельзя" | V1178-26 decided tomador = sociedad; spouse is an inference |
| U4 | `software_iva_reverse_charge` conditions / iva_saas rule 3 / q04d | "для не-ЕС поставщиков ROI не нужен" while the same item quotes RGAT 3.3.b (recipients of services from any non-established supplier) | V3116-21 para. 4 ties NIF-IVA to suppliers "establecidos en la Comunidad"; the statement for US suppliers is an inference. Internal inconsistency |
| U5 | iva_saas rule 4 | invoice format of supplier determined by supplier's country (V5303-16) also for US suppliers | V5303-16 states it only for suppliers in another Member State |
| U6 | `ai_tools`, iva_saas | "OpenAI Ireland = EU; Anthropic/OpenAI US = non-EU" | empirical, not from a primary source; depends on the billing entity on the invoice (KB already says to check) |
| U7 | `generic_7pct`, reta topic edge cases | 7% generic deduction for RETA base; FP 0,1%; "изменение базы несколько раз в год" | not verified (KB flags it); LGSS file fetch did not yield art. 308 |
| U8 | modelo_720_721.md rule 3, 5 | real-estate 720 threshold (RGAT 54 bis) and 721 (Orden HFP/887/2023) | not checked (KB flags todo) |
| U9 | `small_equipment_lt300`, `laptop`, `monitor_peripherals`, `home_furniture_desk` | LIS 12.3.e libertad de amortización (300 €) applicable in EDS simplified | text of 12.3.e checked (OK) but its application under RIRPF 30.1ª is unresolved (KB flags) |
| U10 | RD 1007/2023 DF 1 -> art. 6.5 RD 1619/2012 (QR / "VERI*FACTU") | QR content | not re-verified in this pass |
| U11 | DA 67 | "ещё должен быть convalidado Congreso" | with Cortes dissolved (RD 806/2026, per RDL preamble) venue/timing of convalidation not established |
| U12 | `rc_insurance` | V1675-25 cited for a new activity | DGT case is post-cessation architect; supports "gasto de actividad" generally, not special for new autónomo |
| U13 | residencia topic rule 5 | foreign pre-alta income inside/outside 130 | open point (no DGT); the KB labels it open |

## 6. Spot check of 15 deductions.yaml items (verdict correctness)

| item | verdict in KB | my check |
|---|---|---|
| saas_subscriptions | yes | OK |
| laptop | partial | verdict OK; IVA text incomplete (E5) |
| mobile_phone_line | partial | OK (V2554-23, V0031-24, V1606-26) |
| home_internet | partial (30% x area share) | IRPF OK (LIRPF 30.2.5ª.b); IVA omission (E4) |
| home_rent | partial (area share) | OK (V1153-26) |
| home_ibi_community | partial | OK (owners only; V0511-26) |
| health_insurance | partial | OK; 1.000 € cap for 2 persons OK |
| health_insurance_prepaid | depends (prorated by days after start) | arithmetic OK (days after start / days of cover); depends on policy period, E7 |
| meals_dietas | partial | OK; amounts match RIRPF 9.A.3; IVA on restaurants (LIVA 96.Uno.3º/6º) not mentioned |
| client_meals_entertainment | partial | OK (LIS 15.e 1%, LIVA 96.Uno.5º) |
| car_turismo | no | WRONG (E1) |
| expenses_before_alta | no | OK with nuance (E7) |
| difficult_justification | yes | OK (10%, 3.000 €, DA 67) |
| fines_penalties | no | verdict OK, citation wrong (E3) |
| spouse_salary / mutualidad / donations / reta_cuota | partial / depends / no / yes | OK (LIRPF 30.2.2ª text matches; 30.2.1ª matches; 68.3 donativos exists) |

## 7. Things the KB gets right that were explicitly attacked
- 32.2: 70% requirement + incompatibility with difícil justificación (b).
- Rent area share vs 30% (d); e.g. 10/80 = 12,5%; 30% x 12,5% = 3,75%.
- 2027 pagos fraccionados / 85.000 € relief / 25% option / annual IVA regime numbers match RDL 43/2026 text.
- Tarifa plana duration (12 full calendar months after alta), extension condition (rendimientos < SMI), no regularization during it (Ley 20/2007 art. 38 ter 1, 2, 6) and the 2026 table/rates (Orden PJC/297/2026 art. 18).
- Convenio Spain-Georgia article numbers (used as an example treaty); RGAT 42 bis/ter thresholds and deadlines.
- All 22 DGT dates in deductions.yaml.

## Round 2 (diff review)

Scope: `git diff -- kb/` plus kb/FIXES.md, checked against fresh BOE/PETETE texts from round 1 and new BOE fetches.

### E1-E8 status
| id | status | note |
|---|---|---|
| E1 car_turismo / q13e / q20 | fixed ✓ | verdict `depends`; exclusive use + registered = afecto, private use = 0 (V5569-26, V0849-21); 50% IVA presumption correctly tied to 95.Tres.2ª |
| E2 VeriFactu 12 months | fixed ✓ | 24 months for all art. 3.1 obligados; 12 months only for e-invoicing >8 M€ (RD 238/2026 DF 4.1.a) |
| E3 LIS 15.f | fixed ✓ | now 15.c; 15.f explained as a different case |
| E4 IVA on home suministros | fixed ✓ | proportional deduction (TEAC 06654/2022 via V2554-23); mobile line stays 0 |
| E5 laptop IVA threshold | fixed ✓ | 108.Dos.5º, <3.005,06 € means no bien de inversión |
| E6 missing RDL file | fixed, with a residual note | file exists at <project root>/sources/boe/BOE-A-2026-24701_RDL-43-2026.txt; it is outside kb/ (README says kb/sources); acceptable because the path is now explicit |
| E7 start-of-activity boundary | fixed ✓ | RGAT 9.4 via V0515-22 applied consistently; alta kept as a conservative marker |
| E8 recipient NIF | fixed ✓ | matches RD 1619/2012 art. 6.1.d |

### New citations introduced in the diff
| citation | real? | supports the claim? |
|---|---|---|
| LIVA 95.Tres.2ª (50% presumption for turismos; 100% list: mixtos mercancías, transporte viajeros, autoescuela, fabricantes pruebas, representantes, vigilancia) | yes | yes, text matches; 95.Tres.3ª regularization also correct |
| LIVA 108.Dos.5º (3.005,06 €) | yes | yes (quoted in V0244-20, V1606-26, V2554-23) |
| LGSS 308.1.c reglas 1ª-2ª, BOE-A-2015-11724 | yes | yes: "deducción por gastos genéricos del 7 por ciento", 3% for 305.2.b and e. NOTE: my round-1 "not verified" came from fetching the wrong id (BOE-A-2015-11430); the lead's id is the correct LGSS |
| LGSS 308.1.a regla 3ª (change of base) | yes | yes (quoted in V2472-25); number of changes per year left to regulation, KB says so |
| Orden PJC/297/2026 art. 37.6 (FP 0,10%) | yes | yes: "el tipo de cotización por formación profesional ... será del 0,10 por ciento"; 1.732,03 x 31,5% = 545,6 € correct |
| RGAT 54 bis (6.d 50.000 € on valor de adquisición 2.d; 6.c; 7: 1.1-31.3, +20.000 €) | yes | yes |
| RGAT 42 quater (5.d 50.000 €; 6: 1.1-31.3; +20.000 €) | yes | yes |
| Orden HFP/886/2023 art. 4, BOE-A-2023-17429 | yes (modelo 721) | yes: filing 1 January-31 March; the 887 to 886 correction is right |
| RDL 13/2022 DT 5 quote ("A partir del año 2026 ... fijado por la LPGE") | yes | yes; DT 5 title confirms 80 € only for 2023-2025 |
| TEAC 06654/2022 of 19.7.2023 as applied in V2554-23 | yes (quoted in V2554-23) | yes for suministros of a partly-afecta vivienda, proportional to use; the proportion itself is not fixed by TEAC or DGT, as the KB states |
| RGAT 9.4 via V0515-22 | yes | yes (verbatim in V0515-22) |

### New errors
None found in the diff. Open items already known (unchanged): 2026 tarifa plana amount (LPGE not located); convalidation status of RDL 43/2026 not established.
