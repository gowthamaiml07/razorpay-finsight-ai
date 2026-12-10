# Phase 24 isolated Playwright report

The complete suite ran 312 cases across the desktop and mobile projects, using one worker and one retry per failed case. It finished in 31.7 minutes with 256 passed, four failed, 52 skipped and no retry recoveries on that run. The 52 skips were existing project-specific conditions. One explicitly identified the Assistant constraint screenshot as desktop-only.

| Resource | Isolated value |
| --- | --- |
| Database | `finsight_ai_phase24_e2e_85854b07abf7`, restored from a PostgreSQL custom-format backup |
| Frontend | `http://localhost:3001`, an independent production build |
| Backend | `http://localhost:8011`, a separately started process |
| Uploads and reports | Copies within the disposable workspace |
| Session, simulator and outbox | Process-local runtime bound to the restored database. Playwright created sessions in the clone |

The launcher checked the actual database name and both filesystem paths before serving requests. Copied test endpoints targeted the isolated ports. Global setup then checked a per-run identity both directly and through the frontend proxy before preparing any authentication fixtures. The development services kept their existing listeners.

The four failures each reproduced on the automatic retry. The Phase 16 Assistant assertion expected the previous Gemini badge wording. Three Phase 20 desktop cases depended on a missing `data/evaluation` directory in the copied project, which produced 500 responses for dataset and evaluation endpoints and a related browser console error. The assertion and runner were corrected. The files were provided before the mobile cases reached the evaluation routes. A fresh clone ran the failed cases and affected Guard cases against the corrected source. It passed eight cases, with four existing project-specific skips and zero failures.

The full run exercised the original running baseline. The subsequent Guard change has separate focused and live RAG evidence.

Run the isolated regression from the project root using the installed environment.

```powershell
& backend/.venv/Scripts/python.exe scripts/run_phase24_isolated_e2e.py
```

The runner requires free ports 3001 and 8011 and local PostgreSQL backup and restore tools. Evidence is saved under `storage/logs/phase24_isolated_<run-id>/`.

- [Isolation runner](../scripts/run_phase24_isolated_e2e.py)
- [Initial run log](../storage/logs/phase24_isolated_85854b07abf7/initial.log)
- [Initial JSON report](../storage/logs/phase24_isolated_85854b07abf7/initial.json)
- [Targeted retry log](../storage/logs/phase24_isolated_b5b69cbd87d4/initial.log)
- [Targeted retry JSON report](../storage/logs/phase24_isolated_b5b69cbd87d4/initial.json)

## Interrupted full rerun

The corrected full rerun recorded 243 passes, ten failures, two retry recoveries, 52 project skips, and five cases that did not run. Two worker errors were outside individual tests. The desktop Gemini and RAG generation requests reached Next.js's 30-second proxy deadline amid Gemini HTTP 503s. The remaining failures followed a host interruption that expired isolated browser sessions. The proxy now allows the bounded multi-stage request up to 100 seconds. Each Gemini call keeps its 30-second deadline.

- [Interrupted full rerun](../storage/logs/phase24_isolated_1cbc7e6a7cc7/initial.json)

## Final targeted verification

The production build with the bounded proxy change passed. The final isolated rerun completed 30 cases in 4.2 minutes, with 28 passed, two desktop-only skips, zero failures and zero retries. It covered the two AI proxy cases, interrupted settings and auth cases, and mobile SSE cases that failed or did not run. Comparing case identity by file, title and browser project across the four run reports yielded 260 applicable passes, 52 intended skips and zero unresolved cases. No single full run was clean.

- [Final targeted JSON report](../storage/logs/phase24_isolated_0967b9d7441f/initial.json)
