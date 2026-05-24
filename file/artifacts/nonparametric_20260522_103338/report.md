# Nonparametric Statistical Test Report

Generated at: `2026-05-22T11:16:41`
Objective: `minimize total_tardiness`
Runs per algorithm: `30`
Seeds: `1` to `30`

## Method

- Friedman test is used as the paired global nonparametric test across algorithms.
- Wilcoxon signed-rank is used as the paired post-hoc test because every algorithm uses the same controlled seed index.
- Holm correction adjusts post-hoc p-values for multiple comparisons.
- Vargha-Delaney A12 reports stochastic superiority for minimization: values above 0.5 favor the first/control algorithm.

## Friedman Test

- n blocks: `30`
- k algorithms: `3`
- statistic: `22.1228070175`
- p-value: `0.0000157070`
- significant at alpha=0.05: `True`

| Algorithm | average rank |
|---|---:|
| CAOA | 2.600000 |
| CAOASSR | 1.416667 |
| GWO | 1.983333 |

Lower average rank is better because total tardiness is minimized.

## Descriptive Statistics

| Algorithm | n | mean | std | median | min | max | q1 | q3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 273.966667 | 6.562607 | 273.000000 | 265.000000 | 289.000000 | 268.250000 | 278.000000 |
| CAOASSR | 30 | 267.633333 | 2.941772 | 266.500000 | 265.000000 | 277.000000 | 266.000000 | 268.000000 |
| GWO | 30 | 271.366667 | 6.960397 | 268.000000 | 265.000000 | 291.000000 | 266.000000 | 276.750000 |

## Pairwise Tests

| Treatment | Control | rank-sum p | signed-rank p | A12 | magnitude | mean delta |
|---|---|---:|---:|---:|---|---:|
| CAOA | CAOASSR | 0.0000235952 | 0.0000371693 | 0.183889 | large | 6.333333 |
| CAOA | GWO | 0.0646558409 | 0.0373703394 | 0.361111 | small | 2.600000 |
| CAOASSR | GWO | 0.0962121794 | 0.0026519257 | 0.623889 | small | -3.733333 |

Negative mean delta favors the treatment algorithm.

## Control-Based Post-Hoc

Control algorithm: `CAOASSR`

| Control | Comparator | signed-rank p | Holm adjusted p | Holm reject | A12 control better | magnitude | mean delta |
|---|---|---:|---:|---|---:|---|---:|
| CAOASSR | CAOA | 0.0000371693 | 0.0000743386 | True | 0.816111 | large | -6.333333 |
| CAOASSR | GWO | 0.0026519257 | 0.0026519257 | True | 0.623889 | small | -3.733333 |

Negative mean delta favors the control algorithm.

## Runtime

| Algorithm | n | mean seconds | std | median | min | max |
|---|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 26.074852 | 0.741252 | 26.121405 | 24.173404 | 27.256514 |
| CAOASSR | 30 | 34.537049 | 0.489448 | 34.583092 | 33.336154 | 35.634237 |
| GWO | 30 | 25.348621 | 0.311566 | 25.311388 | 24.681537 | 26.152839 |

## Feasibility And Errors

| Algorithm | runs | feasible success | infeasible/error | success rate |
|---|---:|---:|---:|---:|
| CAOA | 30 | 30 | 0 | 1.000000 |
| CAOASSR | 30 | 30 | 0 | 1.000000 |
| GWO | 30 | 30 | 0 | 1.000000 |