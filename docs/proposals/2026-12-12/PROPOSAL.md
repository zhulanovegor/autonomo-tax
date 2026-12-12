# Предложение обновления правил: 2026-12-12 (ветка rules-update/2026-12-12)

Режим: fintech. Ничего не закоммичено, не запушено, не влито. Это черновик для независимого верификатора и для вашего решения.

## 1. Что изменилось в праве

### 1.1 Castilla-La Mancha: Ley 10/2026, de 3 de diciembre (DOCM-q-2026-90299)

- Закон: Ley 10/2026 «de Medidas Tributarias, Administrativas y de Simplificación de Castilla-La Mancha», DOCM № 236 от 10-12-2026. [BOE-запись](https://www.boe.es/buscar/act.php?id=DOCM-q-2026-90299), [PDF с текстом](https://www.boe.es/ccaa/docm/2026/236/q42191-42240.pdf).
- Для IRPF важна только статья 2: она меняет Ley 8/2013 CLM ([консолидированный текст BOE-A-2014-1368](https://www.boe.es/buscar/act.php?id=BOE-A-2014-1368)). Затронуты только **вычеты** (deducciones) из autonómica cuota. **Шкала (art. 13 bis), mínimos и шкала ahorro не менялись**: в статье 2 нет ни одного положения про art. 13 bis, а mínimos в законе CLM своих нет (применяются государственные). Поэтому параметры `irpf.cm.general_scale`, `savings_scale`, `min_taxpayer`, `min_descendants`, `min_ascendants`, `min_disability` (2025/2026/2027) оставлены без изменений. Монитор пометил их потому, что «изменена норма целиком».
- Что именно меняет статья 2 (по пунктам закона):
  - Uno: art. 3.2 (суммы вычета на образование: 200/100/75 € и т. п. по tramos дохода), новый art. 3.6 (+100 € за ребёнка/потомка с инвалидностью ≥ 65 %).
  - Dos: art. 3 bis переименован в «escuelas infantiles», проценты те же (30 %, максимум 500 €); новая формулировка apartados 1 и 4.
  - Tres..Nueve: пороги дохода в arts. 7, 8, 9.3.b, 9 bis, 9 ter, 9 quáter, 9 quinquies: 12.500/25.000 → 15.750/31.500.
  - Diez, Once: art. 12 и art. 12 ter (пороги, база).
  - Doce: art. 12 quáter.1 переписан: собственный лимит «base liquidable < 22.946/31.485 €» исчез.
  - Trece: art. 12 quinquies (вычет за домработницу, 20 %, лимит 150 €).
  - Catorce: из art. 12 octies удалён apartado 5.
  - Quince: **новый** art. 12 decies (вычет для < 36 лет, у которых в общую базу включена субсидия/помощь Junta на покупку или аренду жилья: средние ставки × сумма субсидии).
  - Dieciséis: art. 13.2: общий порог дохода для arts. 1, 2, 2 bis, 3 bis, 4, 5, 6, **12 quáter, 12 quinquies, 12 octies, 12 decies**: **34.020 € индивидуально / 45.360 € совместно** (было 27.000/36.000, art. 12 quáter тут не входил); новые буквы 13.3.h) и i) (несовместимости с 12 decies).
  - Diecisiete..Veinticinco: ISD (14, 14 bis, 16, 16 ter, quáter, quinquies, 18) и ITP/AJD (19.3, 21.3): к IRPF не относятся и в проекте не моделируются.
- Подтверждение арифметики: в exposición de motivos сказано, что пороги подняты на 26 %: 27.000 × 1,26 = 34.020; 36.000 × 1,26 = 45.360; 12.500 × 1,26 = 15.750; 25.000 × 1,26 = 31.500.

### 1.2 С какой даты и за какие годы

- Disposición final segunda: закон вступает в силу на следующий день после публикации в DOCM (публикация 10-12-2026 → **11-12-2026**; в метаданных BOE `fecha_vigencia` 20261211), «con excepción de las deducciones fiscales sobre el IRPF previstas en su artículo 2, que se aplicarán a hechos imponibles producidos a partir del periodo impositivo iniciado el 1 de enero de 2026».
- Вывод: новые вычеты и пороги применяются к налоговому году **2026** (IRPF devenga 31 декабря; закон уже в силе на эту дату) и далее.
- **2025 не меняется**: клаузула начинается с периода, начатого 1-1-2026. Файл 2025 не тронут. Блок `retroactive` не нужен: версия, действующая на 31-12-2026, уже включает Ley 10/2026 (в отличие от Ley 1/2026, чья DF 6ª действительно вводила эффект с 1-1-2025).
- **2027**: отдельной нормы нет, действует то же текущее право (по принятой в файлах 2027 конвенции: «действующая версия, открытая без конечной даты»); значения 2027 = значения 2026.
- Оговорка: консолидированный текст BOE-A-2014-1368 на 2026-12-12 **ещё не включает** Ley 10/2026 (в индексе блоков последняя правка 2026-03-30; в метаданных `estado_consolidacion = Desactualizado`, а `fecha_actualizacion` 2026-12-10 отражает только добавление записи об изменении). Поэтому новые значения процитированы из текста самого закона, а не из консолидированного блока. BOE XML этого закона содержит только метаданные (пустой `<texto>`), текст взят из PDF, размещённого на BOE.

### 1.3 LIVA (BOE-A-1992-28740): пункт 2

Консолидированный текст обновлён 2026-12-04 без нового изменяющего акта. Блоки с последней правкой: 2026-11-25 (art. 163 novovicies и соседние, DT 13ª, art. 120: это уже учтённый RDL 43/2026), 2026-10-07 (arts. 20, 91). Блоков с датой после 2026-11-25 нет. Полная онлайн-проверка (`tools/verify_rules.py --strict-numbers`, свежие блоки BOE) параметров `iva.rates`, `iva.annual_regime_2027`, `iva.deduction_right_non_subject_exports`, `iva.place_of_supply_b2b_services` за 2025, 2026 и 2027: **все цитаты на месте дословно, 0 ошибок**. Ничего не менялось.

### 1.4 Orden HAC/1309/2026 (BOE-A-2026-25478): пункт 3

Приказ от 27-11-2026 изменяет **форму 035** (OSS/IOSS: специальные режимы для услуг и дистанционных продаж конечным потребителям; вносит изменения Regl. (UE) 2026/1869) и описание claves 13 таблицы L3.2 в Orden HFP/417/2017 (libros registro IVA, SII). Вступает в силу 1-1-2027 (формы 035 с 1-1-2027; регистры полученных фактур с 1-1-2027). Формы **036/037 не затронуты**, вопреки формулировке монитора «035/036». В `kb/` и `data/rules/` упоминаний 035, OSS/IOSS, HAC/611/2021, HFP/417/2017 нет; ссылки на 036/037 (alta, ROI, casilla 582, календарь) остаются верными. Изменений в KB не нужно.

### 1.5 DGT: пункт 4

Из 70 новых consultas по заголовкам почти все про IS, ITP, IVA-тип на работы, участки (parcelas). Исключения:
- **V6187-26** (30-11-2026, art. 32.3 LIRPF): уже покрытая KB-тема `reduccion_inicio_actividad_32_3`. Вывод DGT: >50 % дохода 2026 от компании, где человек работал по найму в 2025 (британская компания, переезд в Испанию 31-12-2025) → reducción por inicio de actividad не применяется. Это **подтверждает**, а не меняет пункт 4 топика; добавлено как дополнительная ссылка (текст консультации получен из PETETE, сохранён в `kb/sources/dgt/V6187-26.txt`).
- V6205-26 (gastos de suministros del inmueble) оказалась консультацией по IS (sociedad), к autónomo не относится.
- Остальные по заголовкам относятся к IS/ITP/IVA недвижимости и не пересекаются с `kb/deductions.yaml` и `kb/topics`; индивидуально не вскрывались.

## 2. Таблица изменений параметров

Меняется один параметр: `irpf.cm.deductions` (каталог вычетов CLM, информационный: движок сам вычеты не считает, он принимает суммы от пользователя в `regional_deductions`). Файлы: `data/rules/2026/irpf_cm.yaml`, `data/rules/2027/irpf_cm.yaml` (правки идентичны). Файл 2025 не менялся.

| param id | год | элемент каталога | было → стало | источник |
|---|---|---|---|---|
| irpf.cm.deductions | 2026, 2027 | cm_ded_alquiler_vivienda_habitual_menores_36 (art. 9) | income_limit 12.500 / 25.000 € → **15.750 / 31.500 €** (индивид. / совместно; минус mínimo por descendientes); добавлено условие: несовместим с 12 decies | Ley 10/2026 art. 2.Cinco: «b) Que la suma de la base imponible general y la del ahorro del contribuyente menos el mínimo por descendientes no supere la cuantía de 15.750 euros en tributación individual y 31.500 euros en tributación conjunta.»; art. 2.Dieciséis (13.3.h) |
| irpf.cm.deductions | 2026, 2027 | cm_ded_nacimiento_adopcion (art. 1), cm_ded_familia_numerosa (art. 2), cm_ded_discapacidad_contribuyente (art. 4), cm_ded_discapacidad_ascendientes_descendientes (art. 5) | income_limit 27.000 / 36.000 € → **34.020 / 45.360 €**; суммы вычетов не менялись | Ley 10/2026 art. 2.Dieciséis (art. 13.2): «...no sea superior a 34.020 euros en tributación individual o a 45.360 euros en tributación conjunta.» |
| irpf.cm.deductions | 2026, 2027 | cm_ded_guarderia (art. 3 bis; id сохранён для совместимости) | income_limit 27.000 / 36.000 → **34.020 / 45.360 €**; название «guardería» → «escuelas infantiles»; суммы те же (30 %, 500 €; 250 € в год 3-летия: apartado 3 не менялся) | Ley 10/2026 art. 2.Dos: «...el 30 por ciento de las cantidades satisfechas en el periodo impositivo por los gastos en escuelas infantiles autorizadas, por hijas o hijos menores de 3 años, con un máximo de 500 euros...»; art. 13.2 |
| irpf.cm.deductions | 2026, 2027 | cm_ded_traslado_residencia_actividad_rural (art. 12 quáter) | лимит «base liquidable < 22.946 / 31.485 €» → **base imponible (general + ahorro) ≤ 34.020 / 45.360 €** (через art. 13.2); 500 € и условия те же | Ley 10/2026 art. 2.Doce (letra с лимитом base liquidable исчезла: остались a) tope por cuota autonómica, b) conjunta, c) permanencia) и art. 2.Dieciséis |
| irpf.cm.general_scale, savings_scale, min_taxpayer, min_descendants, min_ascendants, min_disability | 2025, 2026, 2027 | n/a | **без изменений** | в Ley 10/2026 нет изменений art. 13 bis; своих mínimos в CLM нет (art. 56.3 LIRPF) |
| irpf.cm.deductions | 2025 | n/a | без изменений (клаузула DF 2ª действует с периода, начатого 1-1-2026) | DF 2ª Ley 10/2026 |

Также в `also_sources` каждого из двух файлов добавлены дословные цитаты: DF 2ª (вступление в силу и применение), новые/изменённые вычеты, которые каталог не содержит (только информационно): art. 12 decies, art. 12 quinquies (20 %, лимит 150 €), art. 3.6 (+100 € за ребёнка с инвалидностью ≥ 65 %). Они в `value` не внесены: контракт §8 ограничивает каталог вычетами на аренду жилья, рождение/усыновление, guardería, многодетность, инвалидность и специфическими для autónomo; остальное перечислено в `todo`.

Технически:
- Новый снимок источника: `sources/boe/CM_DOCM-q-2026-90299_Ley-10-2026-CLM-IRPF-deducciones.txt` (выдержки из текста закона: exposición, art. 2 Uno–Dieciséis, DF 2ª). Исходник существующего снимка Ley 8/2013 не редактировался.
- `verified` обновлён (`rules-update-builder`, 2026-12-12); устаревший `verified2` (2026-12-02) удалён у изменённых параметров: независимый верификатор должен поставить новый. Пока его нет, `verify_rules` даёт предупреждение `verified2 missing` (не ошибку).

## 3. Изменения в KB

- `kb/topics/reduccion_inicio_actividad_32_3.md`: в пункт 4 и список источников добавлена DGT V6187-26 (подтверждает правило 50 % для бывшего зарубежного работодателя; оговорено, что вопрос «начале» из-за зарубежной деятельности она не рассматривает).
- `kb/sources/dgt/V6187-26.txt`: новый сохранённый текст консультации (свежая выборка из PETETE 2026-12-12).
- `kb/VERIFICATION.md`: строка про V6187-26, счётчик 32 → 33 / 28 → 29 «supports».
- Других изменений KB нет (по Orden HAC/1309/2026 и LIVA ничего менять не нужно).

## 4. Как это меняет ваши цифры

Регион вашего профиля: **Comunitat Valenciana (vc)**, не Castilla-La Mancha. Параметры CLM к вашему расчёту не применяются, а вычеты CLM движок в любом случае не считает.

Проверка движком (старые правила = `HEAD` без правок, новые = рабочее дерево; контрольный нейтральный пример: доход 48.000 €, расходы 6.000 € + RETA 3.500 €, ваш профиль, `use_fallback=true`):

| Год | Регион | Результат до == после | Разница |
|---|---|---|---|
| 2025 | регион профиля (vc) | полностью идентичен | 0 € |
| 2026 | регион профиля (vc) | полностью идентичен | 0 € |
| 2027 | регион профиля (vc) | полностью идентичен | 0 € |
| 2025/2026/2027 | cm (для контроля) | тоже идентичен (каталог вычетов не участвует в расчёте) | 0 € |

Итог: **разница 0 €** по всем затронутым годам. Влияние обновления только информационное: для налогоплательщиков CLM каталог вычетов теперь показывает новые пороги дохода.

## 5. Проверки

- `uv run pytest -q`: 171 passed, 6 xfailed; тест `tests/tools/test_proposal_flow.py` в рабочем дереве без переменной окружения падает (в тестовом клоне нет ветки `main`, `git rev-parse main` → 128), как и при вызове из `tools/check_proposal.sh`, который выставляет `IRPF_SKIP_FLOW_TEST=1`. С этой переменной: **171 passed, 1 skipped, 6 xfailed**. Падение связано с окружением (worktree), а не с правками.
- `tools/verify_rules.py --strict-numbers` (онлайн, свежие блоки BOE) и `--offline` по `irpf_cm.yaml` 2025–2027 и `iva.yaml` 2025–2027: 0 failed (по CM 2 предупреждения `verified2 missing`).
- `tools/scan_personal_data.py --all`: 0 совпадений. Личные данные в файлы не записывались; в тексте использован только нейтральный пример. `tools/check_proposal.sh` нужно прогнать после коммита.

## 6. Что неоднозначно

1. Текст закона получен из PDF на BOE (XML без `<texto>`): извлечён программно, колонтитулы убраны; верификатору стоит сверить цитаты с PDF/DOCM.
2. Консолидированный текст BOE ещё не обновлён: после консолидации нужно перепроверить значения по блокам a3, a3-5, a9, a12, a1-6 (12 quáter), a13 и при желании перенести цитаты с снимка закона на консолидированные блоки (записано в `todo`).
3. Каталог не расширялся новыми вычетами (12 decies, 12 quinquies, 3.6): решение по контракту §8; если нужно, это отдельное расширение.
4. 2027: значения продолжают действующее право; новый закон о presupuestos CLM на 2027 может изменить их.

## 7. Проверка

Независимый верификатор, 2026-12-12. Источники перепроверены заново: официальный PDF `https://www.boe.es/ccaa/docm/2026/236/q42191-42240.pdf` (50 стр., текст извлечён pypdf), снимки из `sources/` как основа не использовались, но сверены с PDF.

- **Значения (ok).** Все изменённые числа совпадают с законом:
  - art. 13.2 (Dieciséis): «...no sea superior a 34.020 euros en tributación individual o a 45.360 euros en tributación conjunta.», в перечне теперь «los artículos 1, 2, 2 bis, 3 bis, 4, 5, 6, 12 quáter, 12 quinquies, 12 octies y 12 decies». Применено к arts. 1, 2, 3 bis, 4, 5 и 12 quáter каталога: ok.
  - art. 9.3.b (Cinco): «...menos el mínimo por descendientes no supere la cuantía de 15.750 euros en tributación individual y 31.500 euros en tributación conjunta.»: ok. Несовместимость: 13.3 «h) Las previstas en los artículos 9, 9 bis, 9 ter, 9 quáter, 9 quinquies y 12 decies.»: ok.
  - art. 3 bis.1 (Dos): «el 30 por ciento ... escuelas infantiles autorizadas, por hijas o hijos menores de 3 años, con un máximo de 500 euros por cada hija o hijo»; 3 bis.3 (250 €) в законе не затронут (изменены apartados 1 и 4): ok.
  - art. 12 quáter.1 (Doce): переписан apartado 1; в новом тексте нет буквы про base liquidable 22.946/31.485. В исходнике (BOE-A-2014-1368, версия 2021-06-01) этот лимит был именно в apartado 1.a), так что он действительно исчез, а 12 quáter теперь под общим лимитом art. 13.2: ok.
- **Цитаты (ok).** Все 15 цитат/quote_more с `boe_id: DOCM-q-2026-90299` (в каждом из двух файлов) найдены дословно в PDF (нормализация пробелов и колонтитулов). Все 184 содержательные строки снимка `sources/boe/CM_DOCM-q-2026-90299_...txt` присутствуют в PDF: расхождений 0.
- **Даты (ok).** DF 2ª: «La presente ley entrará en vigor el día siguiente al de su publicación en el Diario Oficial de Castilla-La Mancha, con excepción de las deducciones fiscales sobre el Impuesto sobre la Renta de las Personas Físicas previstas en su artículo 2, que se aplicarán a hechos imponibles producidos a partir del periodo impositivo iniciado el 1 de enero de 2026.» Значит 2025 не меняется (файл 2025: diff пуст), 2026 и 2027 меняются. Подтверждено. DA única (retroactividad) касается только ITP по Ley 1/2026, к IRPF не относится.
- **Шкала и суммы (ok).** В art. 2 нет ни одного положения про art. 13 bis, tarifa/escala или mínimos (grep по тексту закона: `13 bis`, `escala`, `tarifa` — 0 совпадений вне отсылок). Суммы и проценты каталожных вычетов не менялись: art. 1 и 2 (nacimiento, familia numerosa), 4, 5 в Ley 10/2026 вообще не упомянуты, кроме общего лимита art. 13.2; art. 9.1/9.2 (15 %/20 %, 500/612 €) не тронуты (Cinco меняет только apartado 3); art. 3 bis: 30 %/500 € те же. Новые вычеты (12 decies, 12 quinquies, art. 3.6) и пересмотренные tramos art. 3.2 (200/100/75 € и т. д.) в каталог не входят и корректно вынесены в `also_sources`/`todo`.
- **Ничего не потеряно (ok).** Остатков старых лимитов (27.000/36.000, 12.500/25.000, 22.946/31.485) в value нет; встречаются только в пояснениях «было»/«suprime». Старых ссылок на них в `src/`, `tests/`, `kb/` нет.
- **Метаданные BOE.** BOE metadata: `BOE-A-2014-1368` `estado_consolidacion = Desactualizado`, `fecha_actualizacion` 2026-12-10: подтверждено, консолидированный текст закон ещё не включает, ссылка на текст закона как источник корректна.
- **DGT V6187-26 (ok).** Существует в PETETE (search по FreeText + `do/document`, doc 71018, «Fecha salida 30/11/2026», Normativa: LIRPF art. 32.3 párrafo 5). Вывод: «De acuerdo con lo manifestado en el escrito de consulta, más del 50 por ciento de los ingresos del periodo impositivo 2026 proceden de la entidad en la que la consultante trabajó como empleada por cuenta ajena en 2025 ... al no cumplirse este requisito, no podrá aplicar la reducción por inicio de actividad.» Утверждение в `kb/topics/reduccion_inicio_actividad_32_3.md` п. 4 (в том числе оговорка, что вопрос «начала» из-за зарубежной деятельности не рассматривался) соответствует тексту. Запись в `kb/VERIFICATION.md` (33 id, строка V6187-26 «supports») корректна. Мелочь без последствий: строка в таблице вставлена между V5368-26 и V5569-26, а не по порядку.
- **Тесты.** `IRPF_SKIP_FLOW_TEST=1 uv run pytest -q`: 171 passed, 1 skipped, 6 xfailed (до и после моей правки). `tools/verify_rules.py --root . --rules data/rules --only-changed-vs main --strict-numbers`: 2 параметра (2026, 2027), 0 failed; после установки verified2 предупреждений 0.
- **verified2.** Установлен для `irpf.cm.deductions` в `data/rules/2026/irpf_cm.yaml` и `data/rules/2027/irpf_cm.yaml` (`by: rules-update-verifier`, `on: 2026-12-12`, `result: ok`), так как CONTRACT §1 и README §7 предписывают заполнять его независимому верификатору.

Замечания (не блокирующие, не влияют на числа):
1. `cm_ded_guarderia`: в item-level `source.quote` теперь только apartado 3 (250 €); 30 % и 500 € подтверждаются только цитатой из `also_sources` (art. 2.Dos). Верификатор это принимает; после консолидации BOE цитаты стоит вернуть на уровень item.

**Вердикт: ok.** Существенных замечаний нет.
