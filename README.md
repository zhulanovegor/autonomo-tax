# autonomo-tax

Плагин для Claude Code: налоги испанского **autónomo** (IRPF, cuota RETA, Modelo 130 / 303, вычеты) с проверяемыми источниками.
Каждое число берётся из файлов правил `data/rules/`, у каждого параметра есть ссылка на первоисточник (BOE и др.), статья и точная цитата.

> **Это не налоговая консультация.** Плагин считает по опубликованным нормам и может ошибаться или отставать от закона.
> Важные решения и подачу деклараций сверяйте с gestor / asesor fiscal.

## Что умеет

MCP-инструменты: `irpf_annual`, `modelo_130`, `modelo_303`, `reta_cuota`, `reta_regularizacion`, `cash_plan` (сколько откладывать помесячно),
`check_expense` и `search_kb` (база знаний по вычетам с цитатами BOE/DGT), `get_rule`, `deadlines`, `whats_new`.
Рассчитано на estimación directa simplificada и IVA régimen general; налоговые годы 2025-2027 (2027 — только то, что уже опубликовано в BOE).

## Регионы

15 автономных сообществ общего режима. **Регион обязателен** (в профиле или в вызове): значения по умолчанию нет.

| код | регион | код | регион |
|---|---|---|---|
| an | Andalucía | ct | Cataluña |
| ar | Aragón | ex | Extremadura |
| as | Principado de Asturias | ga | Galicia |
| ib | Illes Balears | md | Comunidad de Madrid |
| cn | Canarias | mc | Región de Murcia |
| cb | Cantabria | ri | La Rioja |
| cl | Castilla y León | vc | Comunitat Valenciana |
| cm | Castilla-La Mancha | | |

- Если для региона и года нет файла `data/rules/<год>/irpf_<код>.yaml`, `irpf_annual` вернёт понятную ошибку; `region: state_only` считает только государственную часть.
- **Canarias (`cn`)**: IRPF считается, но косвенный налог там IGIC (Modelo 420), а не IVA: `modelo_303` отказывает, `cash_plan` пропускает IVA с предупреждением.
- **Вне охвата**: País Vasco и Navarra (форальные системы), Ceuta и Melilla (IPSI, бонификация 60 %).

## Установка

Нужен [`uv`](https://docs.astral.sh/uv/) (плагин запускает MCP-сервер через `uvx`):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh      # или: brew install uv
```

```bash
claude plugin marketplace add zhulanovegor/autonomo-tax
claude plugin install autonomo-tax@autonomo-tax
```

Перезапустите Claude Code. Первый запуск скачивает зависимости (нужен интернет).

## Профиль

Профиль живёт вне репозитория и никогда не коммитится:

```bash
mkdir -p ~/.config/autonomo-tax
cp profile.example.yaml ~/.config/autonomo-tax/profile.yaml   # файл есть в репозитории плагина
```

Заполните минимум `region:` (код из таблицы), семью, дату alta, клиентов. Путь можно изменить переменной `AUTONOMO_TAX_PROFILE`.
Не храните в профиле NIE, IBAN и адрес.

## Личный слой (personal overlay)

Всё, что относится только к вам (ваши вопросы, заметки, нюансы), кладите в `~/.config/autonomo-tax/personal/kb/`
(`deductions.yaml` в том же формате, что `kb/deductions.yaml`, и `topics/*.md`). Он подгружается поверх общей базы знаний:
запись с тем же `id` заменяет общую, новые добавляются, а в результатах помечаются `source: "personal"`.
Папку можно переопределить переменной `AUTONOMO_TAX_PERSONAL_DIR`. Публичный репозиторий содержит только общие правила и общие знания.

## Обновления

Правила и код обновляются через новые версии плагина в маркетплейсе (у каждой версии растёт номер в `plugin.json`).

- Вручную: `claude plugin marketplace update autonomo-tax`, затем `claude plugin update autonomo-tax@autonomo-tax`; нужен перезапуск Claude Code.
- Автоматически: у маркетплейсов в Claude Code есть флаг автообновления (в `~/.claude/plugins/known_marketplaces.json` это поле `autoUpdate`);
  включается в интерфейсе `/plugin` в списке маркетплейсов. Для сторонних маркетплейсов по умолчанию он выключен.
  Название пункта в интерфейсе зависит от версии Claude Code: если не нашли, обновляйтесь командами выше.

## Откуда правила и как они проверяются

- Каждый параметр в `data/rules/<год>/*.yaml`: `source` (BOE id или иной первоисточник, статья, URL, **цитата**), `effective_from/to`, `status`, кто и когда проверил.
  Блоги и память модели источниками не считаются. Нет первоисточника: `value: null`, `status: unknown`, и движок такое значение отказывается использовать.
- `tools/verify_rules.py` сверяет цитаты с текстом закона; golden-тесты воспроизводят примеры из мануалов AEAT и Seguridad Social до евро.
- Монитор `updater/` следит за BOE, DOGV и DGT; изменения готовятся отдельной веткой и применяются только после проверки человеком.
- Формат и контракт: `docs/CONTRACT.md`, обновление: `docs/UPDATING.md`.

## Нашли неверное правило

Откройте GitHub issue: укажите параметр (`param_id`, год, регион), что считаете верным и **ссылку на BOE** (или другой первоисточник) с цитатой.
Без первоисточника правило не меняется.

## Лицензия

MIT, см. `LICENSE`.

---

# English summary

**autonomo-tax** is a Claude Code plugin (MCP server + skill + knowledge base) for Spanish autónomo taxes: annual IRPF, RETA cuota, Modelo 130/303,
cash set-aside planning, and an expense knowledge base with BOE/DGT citations. Every number comes from rule files in `data/rules/`
with a primary source (BOE id, article, URL, exact quote).

**Not tax advice.** Verify with a gestor before filing anything.

- **Regions**: the 15 common-regime communities (codes above). The region is required (profile `region:` or call argument); there is no default.
  Out of scope: País Vasco, Navarra, Ceuta, Melilla. Canarias gets IRPF but no Modelo 303 (IGIC / Modelo 420).
- **Prerequisite**: [`uv`](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`).
- **Install**: `claude plugin marketplace add zhulanovegor/autonomo-tax`, then `claude plugin install autonomo-tax@autonomo-tax`; restart Claude Code.
- **Profile**: copy `profile.example.yaml` to `~/.config/autonomo-tax/profile.yaml`, set `region`. Personal KB overlay: `~/.config/autonomo-tax/personal/kb/`.
- **Updates**: `claude plugin marketplace update autonomo-tax` then `claude plugin update autonomo-tax@autonomo-tax`; or enable the marketplace's auto-update in the `/plugin` UI.
- **Wrong rule?** Open a GitHub issue with the parameter id, year, region and a BOE link.

MIT licensed.
