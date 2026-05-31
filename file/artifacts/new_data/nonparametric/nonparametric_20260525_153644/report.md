# Nonparametric Test Summary

Generated: `2026-05-25T17:02:57`
Objective: `minimize total_tardiness`
Runs: `30` per algorithm, seeds `1`-`30`, alpha `0.05`
Control algorithm: `CAOASSR`

## Method

Friedman is used for the global paired test. If significant, the control algorithm is compared against each comparator using Wilcoxon signed-rank with Holm correction. Vargha-Delaney A12 is reported for minimization, so A12 > 0.5 favors the control algorithm.

## Global Test

Friedman statistic = `7.867925`, p-value = `0.0195659931`. Decision: `reject H0`. Best average rank: `CAOASSR`.

| Algorithm | mean tardiness | std | median | average rank |
|---|---:|---:|---:|---:|
| CAOA | 269.566667 | 3.597732 | 268.500000 | 2.116667 |
| CAOASSR | 267.166667 | 1.913353 | 266.500000 | 1.616667 |
| GWO | 270.766667 | 5.556502 | 269.000000 | 2.266667 |

## Post-Hoc

`mean_delta = control - comparator`; negative values favor the control algorithm because total tardiness is minimized.

| Comparison | mean delta | W | p-value | Holm p | decision | A12 | effect |
|---|---:|---:|---:|---:|---|---:|---|
| CAOASSR vs CAOA | -2.400000 | 63.000000 | 0.0072524457 | 0.0115357522 | reject_h0 | 0.695000 | medium |
| CAOASSR vs GWO | -3.600000 | 67.000000 | 0.0057678761 | 0.0115357522 | reject_h0 | 0.649444 | medium |

## Runtime And Feasibility

| Algorithm | mean seconds | feasible runs | success rate |
|---|---:|---:|---:|
| CAOA | 51.291754 | 30/30 | 1.000000 |
| CAOASSR | 68.340928 | 30/30 | 1.000000 |
| GWO | 52.681944 | 30/30 | 1.000000 |