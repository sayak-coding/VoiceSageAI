# Method card: customer intelligence layer (Phase 4)

**Purpose.** Turn themed customer feedback into ranked, owner-assigned actions with a money figure.

**Inputs.** Warehouse tables `fact_feedback`, `fact_feedback_nlp`, `fact_orders`, `customer_segments`; playbook `contracts/actions.yaml`.

**Method.**
1. *Retention gap:* repeat-purchase rate (90 days) of customers voicing a theme versus others, standardised over region x channel x loyalty strata, with a bootstrap confidence interval.
2. *Revenue at risk:* annual run-rate of order value of affected customers x gap.
3. *Priority:* revenue at risk x negative rate x fixability / 3, scaled to 100 for the top theme.
4. *Emerging issues:* Poisson tail test of observed vs expected weekly and 4-week counts per theme-slice, expected from a shrunk 12-week baseline; alert on two hot weeks, one extreme week or a hot 4-week window.
5. *Recommendations:* playbook owner/action/metric + evidence + hotspot + up to three verbatims.

**Measured (seed 42).** 9/9 non-chronic planted issues alerted, median lag 16 days, 93 alerts of which 16 matched no planted issue; gap Spearman 0.62 vs true penalties; total RaR INR 1.34 M/yr.

**Intended use.** Prioritising investigation and ownership. **Not** for automated customer treatment, individual-level decisions, or causal claims.

**Failure modes.** Wrong themes propagate into gaps and alerts; thin slices give noisy alerts; unmeasured confounders bias the gap; alerts tuned on one dataset. See `docs/limitations.md`.

**Monitoring.** `contracts/monitoring.yaml`; challenge-set accuracy and input drift per run; ALERT holds publication.
