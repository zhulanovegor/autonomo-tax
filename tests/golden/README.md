# Golden cases

`tests/test_golden.py` runs every `tests/golden/cases/**/*.yaml` against the **real** rules in `data/rules`
(marker `real_rules`). A file holds one case or `cases: [...]`. A missing/unverified rule fails the case with a
"rule data missing" message instead of crashing.

```yaml
id: aeat-manual-2025-eds-ex1
source: {doc: "...", url: "...", locator: "page/section"}
year: 2025
tool: irpf_annual | modelo_130 | modelo_303 | reta_cuota | reta_regularizacion
inputs: {...}            # exact kwargs of the tool function in src/autonomo_tax/api.py (year is filled from `year` if absent)
expected: {key: number}  # flat keys of `result`; only keys listed here are compared
tolerance: 1.0           # euros (default 1.0)
skip_reason: null        # if set, the case is xfail with this reason
```

Flat result keys: irpf: ingresos, gastos_deducibles, rendimiento_neto_previo, gastos_dificil_justificacion, rendimiento_neto,
reduccion_32_2, reduccion_32_3, rendimiento_neto_reducido, base_liquidable_general, base_liquidable_ahorro,
minimo_personal_familiar_estatal, minimo_personal_familiar_autonomico, cuota_integra_estatal, cuota_integra_autonomica,
cuota_integra, cuota_liquida, cuota_diferencial (values of the chosen option: individual unless joint is cheaper);
130: pago_130; 303: iva_devengado, iva_deducible, resultado_303; reta_cuota: base_cotizacion, cuota_mensual;
reta_regularizacion: diferencia_regularizacion (positive = to pay, negative = refund).
