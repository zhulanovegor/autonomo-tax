# Proposal checks: rules-update/2026-12-12

Generated 2026-12-12T19:22:44Z at commit a9e0196.

| Check | Result |
|---|---|
| all changes committed | PASS |
| branch ahead of main | PASS (1 commit(s)) |
| pytest | PASS |
| updater-tests | PASS |
| verify-rules | PASS |
| personal-data | PASS |

Overall: **PASS**

## Changed params (vs main)

- 2026:irpf.cm.deductions
- 2027:irpf.cm.deductions

## pytest (last lines)

```
.....................x.xxxx....x........................................ [ 40%]
........................................................................ [ 80%]
.................s................                                       [100%]
171 passed, 1 skipped, 6 xfailed in 69.04s (0:01:09)
```

## updater-tests (last lines)

```
............................................                             [100%]
44 passed in 3.54s
```

## verify-rules (last lines)

```
[verify_rules] --only-changed-vs main: 2 changed param(s)

[verify_rules] online: 2 params checked, 0 failed, 0 with warnings -> OK
```

## personal-data (last lines)

```
[scan] private-strings.txt: 32 string(s) loaded
[scan] scope: all files; 107543 lines scanned
[scan] OK: 0 hit(s)
```
