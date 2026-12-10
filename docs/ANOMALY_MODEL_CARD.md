# Anomaly model card

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

## Model

- Name: `phase14-iforest-v1`
- Algorithm: unsupervised IsolationForest with deterministic fallback
- Version: `phase14-iforest-v1`
- Calculation version: `phase14-v1`
- Intended use: rank synthetic merchant financial records for human review
- Out of scope: production fraud decisioning, account restriction, legal or tax advice

## Data

Training uses authoritative PostgreSQL records for the seeded demo merchant and clearly labelled simulated records. Labels and injected scenario ground truth are excluded from features. Merchant context is server-controlled.

## Features

Amount, timing, method, lifecycle, fee/tax and basis-point ratio features described in `docs/ANOMALY_FEATURE_ENGINEERING.md`. Money remains integer paise in persistence and API responses.

## Performance and limitations

The model reports score distribution, threshold and bounded training/evaluation counts. No supervised accuracy claim is made. Local Windows execution may use the deterministic fallback when the compiled scikit-learn extension is blocked. Findings require evidence review and are never represented as verified fraud, loss or compliance findings.
