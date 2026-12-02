# KB: налоги autónomo (EDS, IVA régimen general, 15 регионов общего режима)

Назначение: отвечать на сложные вопросы по IRPF/IVA/RETA с цитатами первичных источников. Ответы пользователю — по-русски, источники — испанские.

## Структура
- `deductions.yaml` — каталог расходов (51 пункт): verdict `yes|partial|no|depends`, доля, условия, документы, ловушки, `law[{boe_id,article}]`, `dgt[{id,date,summary_ru,url}]`, `updated`.
- `topics/*.md` — длинные разборы (Коротко → Правила → Edge cases → Источники): residencia_primer_ano_convenios, reduccion_inicio_actividad_32_3, reduccion_32_2_unico_cliente, iva_servicios_cliente_no_ue, iva_saas_ue_usa, reta_tarifa_plana_regularizacion, cambios_2027_rdl_43_2026, verifactu_factura_electronica, modelo_720_721.
- `eval/questions.yaml` — 59 общих вопросов (без персональных данных) с `expected_verdict`, `key_points`, `citations`, `sourced`.
- `sources/dgt/<id>.txt` — выдержка записи PETETE (первые 12 000 знаков) для каждого цитируемого DGT-id. `sources/boe/*.txt` — выгрузки статей из BOE API (консолидированный текст на 2026-12-02).

## Правила качества
1. Любой DGT-id в KB должен иметь файл `sources/dgt/<id>.txt`, полученный из PETETE, и текст должен подтверждать утверждение. Выдумывать номера нельзя.
2. Блоги/гайды — только для поиска, не как источник.
3. Нет первичного источника — писать `todo`/`sourced: false`, не угадывать.

## Как искать в PETETE (скриптом)
Сессия: `GET /consultas`, затем `POST /consultas/do/search` с полями `type2=on`, `NMCMP_1=FreeText`, `VLCMP_1=<до 3 слов>`, `OPCMP_1=.Y` (и/или `NUM-CONSULTA`, `CUESTION-PLANTEADA`, `NORMATIVA`), `tab=2`, `page=N`. Текст: `GET /consultas/do/document?query=<query из ответа>&doc=<doc id>&tab=2` с заголовками `X-Requested-With: XMLHttpRequest` и `Referer: https://petete.tributos.hacienda.gob.es/consultas` и cookie JSESSIONID (без них 401). Ссылка на консультацию: `https://petete.tributos.hacienda.gob.es/consultas/?num_consulta=V1234-25`.
BOE: `https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/<BOE-ID>/texto` (XML; брать последнюю `version` каждого `bloque`; таблицы в `<table>`).

## Как добавить пункт
1. Найти DGT (поиск выше), скачать, прочитать, убедиться, что цитата подтверждает вердикт; сохранить `sources/dgt/<id>.txt`.
2. Добавить элемент в `deductions.yaml` по схеме CONTRACT §5; `dgt.date` в ISO.
3. Добавить/обновить вопрос в `eval/questions.yaml`.
4. Не вносить NIE/NIF/IBAN/адреса/номера полисов.

## Известные пробелы (todo)
Сумма tarifa plana на 2026 (80 €) без первичного акта; 7% LGSS 308 и FP 0,1% не перепроверены; модели 720 (недвижимость) и 721 (Orden HFP/887/2023) без выгрузки; включение зарубежных доходов до alta в 130 и зачёт иностранных налогов на оборот малого бизнеса — без DGT; RDL 43/2026 ожидает convalidación.

## Личный слой (не в репозитории)
Личные вопросы, топики и переопределения (ситуация конкретного пользователя) лежат вне репозитория: `~/.config/autonomo-tax/personal/kb/` (`topics/*.md`, `eval/questions.yaml`, `deductions.yaml` с переопределениями по id). Движок подмешивает их поверх `kb/`, когда каталог есть (CONTRACT §9). Строки, которые нельзя коммитить, перечислены в `~/.config/autonomo-tax/private-strings.txt` (проверка: `tools/scan_personal_data.py`).
