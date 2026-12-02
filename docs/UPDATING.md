# How the rules stay current

Principle: **detection and preparation are automatic; applying a change needs
the user's "yes".** A silently wrong tax number is worse than a stale one that
is flagged as stale.

## Weekly flow (scheduled task, Mondays 09:00, runs while the app is open)

```
monitor.py ──► nothing new ──► one line "изменений нет"
    │
    └─ changes (exit 10) ──► tools/propose_branch.sh <date>
                               │   worktree ../irpf-proposals/<date>, branch rules-update/<date>
                               ▼
                         builder agent (Sonnet): edits data/rules + kb in the worktree,
                         every new value with a fresh BOE/DOGV quote; writes PROPOSAL.md
                               ▼
                         independent verifier agent (Sonnet, fresh context): diff only,
                         re-fetches sources; ≤ 3 builder↔verifier rounds
                               ▼
                         tools/check_proposal.sh  (pytest, updater tests,
                         verify_rules --only-changed-vs main, personal-data scan)
                               ▼
                         message to the user: what changes, impact on their numbers,
                         checks status, how to accept / reject
```

Nothing is merged, pushed or sent anywhere by the scheduled run.

## Sources watched (updater/)

| Source | What | Why |
|---|---|---|
| BOE consolidated texts (9 norms in `updater/tracked.yaml`) | new versions + amending norm | IRPF, IVA, RETA, LGT, Valencia law, invoicing |
| BOE daily sumario | RDL, Órdenes (cotización, modelos 130/303/100/390), convalidation resolutions | catches new norms on publication day |
| DOGV daily | Valencian tax laws (Spanish + Valencian keywords) | Valencian laws appear weeks before BOE (only this region is watched so far) |
| RDL tracker | 30 business-day convalidation window (holidays counted) | RDLs can be derogated; params then fall back |
| PETETE (DGT) | new binding consultations on autónomo topics | KB additions |

## Accept / reject

(`<repo>` = path of your checkout of this repository.) In a terminal:

```bash
cd <repo> && tools/accept_update.sh rules-update/<date>
```

```bash
cd <repo> && tools/reject_update.sh rules-update/<date>
```

Or in a Claude session in `<repo>`: «прими обновление rules-update/<date>»
/ «отклони …». Accept re-runs all checks, merges into `main` with a message
listing the changed param ids, rebuilds `dist/autonomo-tax.plugin` (Cowork
copy — reinstall it in Cowork afterwards).

## Manual run

```bash
cd <repo> && uv run python updater/monitor.py
```

## Known limits

- Runs only while the Claude app is open (a missed run fires on next launch).
- PETETE's database lags DGT publication by weeks.
- New-year data that no norm has fixed yet (e.g. RETA brackets 2027, tarifa
  plana amount 2026) stays `null` / `unknown`; the engine refuses to invent it.
- The Cowork package is a snapshot; it is rebuilt on accept, but must be
  reinstalled in Cowork by hand.
