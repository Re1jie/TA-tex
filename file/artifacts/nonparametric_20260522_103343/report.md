# Nonparametric Statistical Test Report

Generated at: `2026-05-22T12:43:02`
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
- statistic: `23.7066666667`
- p-value: `0.0000071148`
- significant at alpha=0.05: `True`

| Algorithm | average rank |
|---|---:|
| CAOA | 2.083333 |
| CAOASSR | 1.466667 |
| GWO | 2.450000 |

Lower average rank is better because total tardiness is minimized.

## Descriptive Statistics

| Algorithm | n | mean | std | median | min | max | q1 | q3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 265.700000 | 0.987857 | 265.000000 | 265.000000 | 269.000000 | 265.000000 | 266.000000 |
| CAOASSR | 30 | 265.066667 | 0.253708 | 265.000000 | 265.000000 | 266.000000 | 265.000000 | 265.000000 |
| GWO | 30 | 267.433333 | 3.070250 | 266.000000 | 265.000000 | 276.000000 | 265.000000 | 269.000000 |

## Pairwise Tests

| Treatment | Control | rank-sum p | signed-rank p | A12 | magnitude | mean delta |
|---|---|---:|---:|---:|---|---:|
| CAOA | CAOASSR | 0.0004498279 | 0.0009488534 | 0.295556 | medium | 0.633333 |
| CAOA | GWO | 0.0154900023 | 0.0158566026 | 0.672222 | medium | -1.733333 |
| CAOASSR | GWO | 0.0000005184 | 0.0001075995 | 0.828889 | large | -2.366667 |

Negative mean delta favors the treatment algorithm.

## Control-Based Post-Hoc

Control algorithm: `CAOASSR`

| Control | Comparator | signed-rank p | Holm adjusted p | Holm reject | A12 control better | magnitude | mean delta |
|---|---|---:|---:|---|---:|---|---:|
| CAOASSR | CAOA | 0.0009488534 | 0.0009488534 | True | 0.704444 | medium | -0.633333 |
| CAOASSR | GWO | 0.0001075995 | 0.0002151990 | True | 0.828889 | large | -2.366667 |

Negative mean delta favors the control algorithm.

## Runtime

| Algorithm | n | mean seconds | std | median | min | max |
|---|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 84.811115 | 7.124347 | 83.850589 | 75.921856 | 97.329432 |
| CAOASSR | 30 | 105.636987 | 9.101336 | 105.195329 | 93.126257 | 119.732863 |
| GWO | 30 | 68.115670 | 5.650803 | 67.993377 | 60.917083 | 76.602827 |

## Feasibility And Errors

| Algorithm | runs | feasible success | infeasible/error | success rate |
|---|---:|---:|---:|---:|
| CAOA | 30 | 30 | 0 | 1.000000 |
| CAOASSR | 30 | 30 | 0 | 1.000000 |
| GWO | 30 | 30 | 0 | 1.000000 |