# ML anomaly detection

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Phase 14 uses scikit-learn `IsolationForest` for unsupervised anomaly scoring. Model version is `phase14-iforest-v1`; the local artifact path is `storage/models/alerts/phase14-iforest-v1.joblib`.

## Training

- `POST /api/v1/anomalies/model/train` is bounded and synchronous.
- Training uses leakage-free numeric features from authoritative transactions, refunds, settlements, invoices and fees.
- Labels are never used as input features.
- Metadata records `execution_backend` as either `scikit-learn` or `deterministic_fallback`.
- When the compiled sklearn extension is unavailable in a local Windows process, the deterministic fallback still yields reproducible scores and metadata.

## Inference

Inference emits scores, thresholds and evidence with detection method `ml`. The UI shows model status, version, threshold, score distribution and recent detections. An ML finding is a review signal, never a confirmed fraud, compliance or loss determination.
