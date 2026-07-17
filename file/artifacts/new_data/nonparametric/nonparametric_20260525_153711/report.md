# Nonparametric Test Summary

Generated: `2026-05-25T19:55:24`
Objective: `minimize total_tardiness`
Runs: `30` per algorithm, seeds `1`-`30`, alpha `0.05`
Control algorithm: `CAOASSR`

## Method

Friedman is used for the global paired test. If significant, the control algorithm is compared against each comparator using Wilcoxon signed-rank with Holm correction. Vargha-Delaney A12 is reported for minimization, so A12 > 0.5 favors the control algorithm.

## Global Test

Friedman statistic = `25.324324`, p-value = `0.0000031688`. Decision: `reject H0`. Best average rank: `CAOASSR`.

| Algorithm | mean tardiness | std | median | average rank |
|---|---:|---:|---:|---:|
| CAOA | 265.433333 | 0.626062 | 265.000000 | 1.950000 |
| CAOASSR | 265.066667 | 0.253708 | 265.000000 | 1.516667 |
| GWO | 266.833333 | 2.478644 | 266.000000 | 2.533333 |

## Post-Hoc

`mean_delta = control - comparator`; negative values favor the control algorithm because total tardiness is minimized.

| Comparison | mean delta | W | p-value | Holm p | decision | A12 | effect |
|---|---:|---:|---:|---:|---|---:|---|
| CAOASSR vs CAOA | -0.366667 | 5.000000 | 0.0079741006 | 0.0079741006 | reject_h0 | 0.652222 | medium |
| CAOASSR vs GWO | -1.766667 | 0.000000 | 0.0000576736 | 0.0001153472 | reject_h0 | 0.842222 | large |

## Runtime And Feasibility

| Algorithm | mean seconds | feasible runs | success rate |
|---|---:|---:|---:|
| CAOA | 166.132733 | 30/30 | 1.000000 |
| CAOASSR | 208.401385 | 30/30 | 1.000000 |
| GWO | 141.804662 | 30/30 | 1.000000 |