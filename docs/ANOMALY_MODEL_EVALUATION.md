# Anomaly model evaluation

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Phase 14 exposes honest, bounded model evaluation rather than claiming predictive accuracy.

## Reported metrics

- Training and evaluation record counts.
- Active backend (`scikit-learn` or `deterministic_fallback`).
- Model version `phase14-iforest-v1` and active threshold.
- Score distribution buckets and observed-vs-threshold counts.
- Recent detection counts by severity and method.

## Explicit limitations

- There are no independent human-confirmed fraud labels, so supervised precision/recall/F1 are not presented.
- `metrics.supervised.labels_used_as_features` is always `false`.
- Anomaly ground-truth scenario rows remain separate evaluation evidence and are never fed into the model.
- A high score does not prove fraud, financial loss or a compliance failure.

The UI and API expose these limitations next to the score distribution and model status.
