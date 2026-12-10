# Phase 24.1B financial fact binding

The planner resolves integer paise values from the existing FinancialFact contract. Facts require a cited verified evidence ID, matching period and matching amount. Percentage changes use signed basis points with half-away-from-zero rounding; a zero baseline omits the percentage. Chart series, table cells, and calculation rows store references to the same facts.

