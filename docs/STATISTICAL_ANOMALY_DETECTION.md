# Statistical anomaly detection

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

The statistical detector evaluates seeded and simulated numeric windows against a deterministic baseline. It computes integer-friendly z-style deviations from a baseline mean/standard deviation and reports the result with the rule threshold in basis points or paise.

## Rules

- Baseline windows exclude the observation being scored; no target leakage is used.
- Zero or near-zero variance is handled explicitly rather than dividing by an unstable denominator.
- Observations are bounded by `limit_records`; no unbounded scan runs during UI/E2E verification.
- Findings carry detection method `statistical`, threshold, observed value, deviation and evidence references.

## Interpretation

A z-style score is a ranking signal, not a probability of fraud or loss. The UI labels statistical findings as deterministic review signals and links to the underlying financial evidence. No generated AI explanation is presented.
