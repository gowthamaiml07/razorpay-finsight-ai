# Phase 24 development data protection

The isolated runner inventoried the development database in a read-only PostgreSQL transaction. It recorded counts and content digests for the migration, merchants, transactions, settlements and adjustments, invoices, refunds, tax records, event publications and auth sessions. It hashed every development upload and report file with SHA-256. All fingerprints matched the restored test database and the copied files before the isolated listeners were started.

The test backend verified its database identity and resolved upload and report paths before starting application workers. Playwright global setup verified the run identity on both ports before establishing any sessions. Application credentials were used only through process configuration and the local demo fixture.

The first run stopped the isolated services and dropped its database. A Windows file lock interrupted removal of the scratch directory before the original runner could write the post-run comparison. The remaining scratch path was identified and removed before the targeted rerun. The revised runner writes the development comparison before scratch cleanup. The first run's missing post-run digest is an evidence gap.

The targeted rerun independently matched all 12 development table digests, 224 upload hashes and 55 report hashes before and after the run. The comparison recorded identical counts for 30,429 transactions, 1,216 settlements, 2,612 invoices, 2,692 refunds and 44,174 tax rows. Both targeted listeners and the clone database were removed, and residual scratch files were removed after Windows released the lock.

- [Targeted before-and-after comparison](../storage/logs/phase24_isolated_b5b69cbd87d4/data-protection.json)

The recovered comparison after the interrupted full rerun matched all scoped financial tables and the upload and report file hashes. Development event publications rose from 80,504 to 80,509 and auth sessions from 1,387 to 1,388 during the extended measurement window. Those two runtime tables changed, so the interrupted window cannot be described as an exact full fingerprint match.

In the final targeted run all 12 table fingerprints, 224 upload hashes and 55 report hashes matched exactly. The post-run financial validator also passed all 23 checks.

- [Final targeted comparison](../storage/logs/phase24_isolated_0967b9d7441f/data-protection.json)
- [Financial validation](../data/manifests/validation_report_phase24_signoff.json)
