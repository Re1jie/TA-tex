# Nonparametric Test Summary

Generated: `2026-05-25T18:31:51`
Objective: `minimize total_tardiness`
Runs: `30` per algorithm, seeds `1`-`30`, alpha `0.05`
Control algorithm: `CAOASSR`

## Method

Friedman is used for the global paired test. If significant, the control algorithm is compared against each comparator using Wilcoxon signed-rank with Holm correction. Vargha-Delaney A12 is reported for minimization, so A12 > 0.5 favors the control algorithm.

## Global Test

Friedman statistic = `15.461538`, p-value = `0.0004391062`. Decision: `reject H0`. Best average rank: `CAOASSR`.

| Algorithm | mean tardiness | std | median | average rank |
|---|---:|---:|---:|---:|
| CAOA | 266.233333 | 1.040004 | 266.000000 | 2.166667 |
| CAOASSR | 265.466667 | 0.776079 | 265.000000 | 1.466667 |
| GWO | 269.800000 | 5.979275 | 266.000000 | 2.366667 |

## Post-Hoc

`mean_delta = control - comparator`; negative values favor the control algorithm because total tardiness is minimized.

| Comparison | mean delta | W | p-value | Holm p | decision | A12 | effect |
|---|---:|---:|---:|---:|---|---:|---|
| CAOASSR vs CAOA | -0.766667 | 54.500000 | 0.0048836142 | 0.0048836142 | reject_h0 | 0.715000 | large |
| CAOASSR vs GWO | -4.333333 | 14.500000 | 0.0002545275 | 0.0005090551 | reject_h0 | 0.745000 | large |

## Runtime And Feasibility

| Algorithm | mean seconds | feasible runs | success rate |
|---|---:|---:|---:|
| CAOA | 110.406506 | 30/30 | 1.000000 |
| CAOASSR | 140.487853 | 30/30 | 1.000000 |
| GWO | 98.856520 | 30/30 | 1.000000 |