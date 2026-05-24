# Nonparametric Statistical Test Report

Generated at: `2026-05-22T12:02:35`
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
- statistic: `15.1182795699`
- p-value: `0.0005213235`
- significant at alpha=0.05: `True`

| Algorithm | average rank |
|---|---:|
| CAOA | 2.100000 |
| CAOASSR | 1.516667 |
| GWO | 2.383333 |

Lower average rank is better because total tardiness is minimized.

## Descriptive Statistics

| Algorithm | n | mean | std | median | min | max | q1 | q3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 267.300000 | 2.628098 | 266.000000 | 265.000000 | 274.000000 | 266.000000 | 268.000000 |
| CAOASSR | 30 | 265.666667 | 0.802296 | 265.500000 | 265.000000 | 268.000000 | 265.000000 | 266.000000 |
| GWO | 30 | 270.666667 | 7.734086 | 266.000000 | 265.000000 | 291.000000 | 266.000000 | 273.750000 |

## Pairwise Tests

| Treatment | Control | rank-sum p | signed-rank p | A12 | magnitude | mean delta |
|---|---|---:|---:|---:|---|---:|
| CAOA | CAOASSR | 0.0028365415 | 0.0014278412 | 0.286667 | large | 1.633333 |
| CAOA | GWO | 0.3903747357 | 0.0547987355 | 0.563333 | small | -3.366667 |
| CAOASSR | GWO | 0.0019218203 | 0.0007117542 | 0.723333 | large | -5.000000 |

Negative mean delta favors the treatment algorithm.

## Control-Based Post-Hoc

Control algorithm: `CAOASSR`

| Control | Comparator | signed-rank p | Holm adjusted p | Holm reject | A12 control better | magnitude | mean delta |
|---|---|---:|---:|---|---:|---|---:|
| CAOASSR | CAOA | 0.0014278412 | 0.0014278412 | True | 0.713333 | large | -1.633333 |
| CAOASSR | GWO | 0.0007117542 | 0.0014235083 | True | 0.723333 | large | -5.000000 |

Negative mean delta favors the control algorithm.

## Runtime

| Algorithm | n | mean seconds | std | median | min | max |
|---|---:|---:|---:|---:|---:|---:|
| CAOA | 30 | 57.019847 | 3.367305 | 56.224808 | 51.296590 | 61.663810 |
| CAOASSR | 30 | 72.487778 | 3.981796 | 70.987476 | 67.622523 | 78.675480 |
| GWO | 30 | 48.172917 | 2.666105 | 46.405821 | 45.070099 | 52.075047 |

## Feasibility And Errors

| Algorithm | runs | feasible success | infeasible/error | success rate |
|---|---:|---:|---:|---:|
| CAOA | 30 | 30 | 0 | 1.000000 |
| CAOASSR | 30 | 30 | 0 | 1.000000 |
| GWO | 30 | 30 | 0 | 1.000000 |