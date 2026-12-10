# Anomaly explainability

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Every anomaly detection exposes a deterministic explanation payload:

- detection method (`rule`, `statistical`, `ml` or `hybrid`)
- rule ID/version or model version
- observed value, expected value where applicable and threshold
- anomaly score and severity
- evidence links to persisted transactions, refunds, settlements, invoices, fees or tax records
- UTC occurrence time with Asia/Kolkata display formatting

## What explanations mean

Explanations describe which bounded feature or rule triggered a review signal. They do not claim causation, intent, verified fraud, financial loss or compliance failure. Score distribution and threshold views are shown as decision context, not as probability scores.

## Assistant boundary

`/alerts/{alert_id}/assistant-context` supplies deterministic suggested questions and evidence references. It uses `ai_status="development_not_configured"` and never presents a fake verified or Gemini-generated answer.
