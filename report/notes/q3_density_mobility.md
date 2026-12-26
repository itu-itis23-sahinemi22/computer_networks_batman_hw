# Q3 density and mobility, all protocols: results and notes (#14)

`Q3_Density` (10 to 40 static nodes) and `Q3_Mobility` (30 nodes, 5 s pause), 10 seeds per point,
mean ± 95% CI over t = 30 to 300 s. The 0 m/s point of `Q3_Mobility` is the 30-node run of `Q3_Density`.
Figures are `report/figures/Q3_Density_*` and `report/figures/Q3_Mobility_*`.

## Number of nodes

| Router | Nodes | PDR | Delay (ms) | Overhead (B/s) | Normalized overhead | Route changes / node / min |
|---|---:|---:|---:|---:|---:|---:|
| B.A.T.M.A.N. | 10 | 0.746 ± 0.126 | 6.4 ± 2.4 | 3037 ± 503 | 0.160 ± 0.015 | 5.6 ± 2.4 |
| B.A.T.M.A.N. | 20 | 0.993 ± 0.010 | 4.5 ± 1.2 | 15772 ± 638 | 0.620 ± 0.022 | 9.5 ± 2.4 |
| B.A.T.M.A.N. | 30 | 0.999 ± 0.002 | 4.8 ± 1.2 | 36153 ± 750 | 1.414 ± 0.028 | 20.7 ± 3.8 |
| B.A.T.M.A.N. | 40 | 0.997 ± 0.003 | 6.4 ± 1.0 | 63268 ± 1027 | 2.478 ± 0.035 | 40.3 ± 4.1 |
| AODV | 10 | 0.578 ± 0.140 | 598.3 ± 407.7 | 918 ± 316 | 0.071 ± 0.034 | - |
| AODV | 20 | 0.779 ± 0.102 | 211.5 ± 243.7 | 1517 ± 936 | 0.087 ± 0.062 | - |
| AODV | 30 | 0.808 ± 0.096 | 74.6 ± 33.3 | 1604 ± 653 | 0.081 ± 0.034 | - |
| AODV | 40 | 0.810 ± 0.098 | 69.5 ± 45.9 | 1652 ± 1457 | 0.082 ± 0.069 | - |
| DSDV | 10 | 0.582 ± 0.128 | 11.8 ± 4.6 | 532 ± 76 | 0.037 ± 0.005 | 153.5 ± 25.4 |
| DSDV | 20 | 0.817 ± 0.054 | 18.4 ± 5.4 | 3087 ± 83 | 0.149 ± 0.009 | 490.5 ± 13.8 |
| DSDV | 30 | 0.815 ± 0.037 | 27.2 ± 6.3 | 7614 ± 38 | 0.366 ± 0.018 | 821.9 ± 4.2 |
| DSDV | 40 | 0.798 ± 0.047 | 36.3 ± 9.2 | 14163 ± 164 | 0.698 ± 0.048 | 1156.3 ± 13.7 |

## Maximum speed

| Router | Max. speed (m/s) | PDR | Delay (ms) | Overhead (B/s) | Normalized overhead | Route changes / node / min |
|---|---:|---:|---:|---:|---:|---:|
| B.A.T.M.A.N. | 0 | 0.999 ± 0.002 | 4.8 ± 1.2 | 36153 ± 750 | 1.414 ± 0.028 | 20.7 ± 3.8 |
| B.A.T.M.A.N. | 2 | 0.996 ± 0.002 | 5.9 ± 1.0 | 37354 ± 523 | 1.465 ± 0.019 | 40.4 ± 2.1 |
| B.A.T.M.A.N. | 5 | 0.978 ± 0.011 | 9.1 ± 1.6 | 34748 ± 540 | 1.388 ± 0.017 | 54.3 ± 2.0 |
| B.A.T.M.A.N. | 10 | 0.941 ± 0.022 | 14.0 ± 5.5 | 32396 ± 797 | 1.345 ± 0.026 | 69.7 ± 2.7 |
| B.A.T.M.A.N. | 20 | 0.861 ± 0.038 | 18.1 ± 4.7 | 29351 ± 894 | 1.334 ± 0.036 | 92.0 ± 3.1 |
| AODV | 0 | 0.808 ± 0.096 | 74.6 ± 33.3 | 1604 ± 653 | 0.081 ± 0.034 | - |
| AODV | 2 | 0.930 ± 0.054 | 38.1 ± 23.9 | 879 ± 318 | 0.037 ± 0.014 | - |
| AODV | 5 | 0.911 ± 0.045 | 53.0 ± 19.0 | 1812 ± 596 | 0.079 ± 0.028 | - |
| AODV | 10 | 0.886 ± 0.039 | 89.3 ± 42.6 | 2505 ± 562 | 0.110 ± 0.023 | - |
| AODV | 20 | 0.847 ± 0.039 | 111.3 ± 41.4 | 3597 ± 970 | 0.167 ± 0.048 | - |
| DSDV | 0 | 0.815 ± 0.037 | 27.2 ± 6.3 | 7614 ± 38 | 0.366 ± 0.018 | 821.9 ± 4.2 |
| DSDV | 2 | 0.881 ± 0.017 | 26.9 ± 4.1 | 7361 ± 59 | 0.327 ± 0.008 | 793.9 ± 6.5 |
| DSDV | 5 | 0.857 ± 0.032 | 30.4 ± 4.3 | 7365 ± 112 | 0.337 ± 0.015 | 794.3 ± 12.5 |
| DSDV | 10 | 0.850 ± 0.030 | 36.6 ± 7.3 | 7393 ± 72 | 0.341 ± 0.015 | 797.4 ± 8.0 |
| DSDV | 20 | 0.832 ± 0.022 | 41.2 ± 7.6 | 7465 ± 55 | 0.351 ± 0.009 | 805.5 ± 6.2 |

## Observations

- PDR and delay: B.A.T.M.A.N. has the highest mean PDR and the lowest mean delay at every point.
  At 20 m/s the PDR intervals of the three protocols overlap.
- Overhead: B.A.T.M.A.N. sends the most control bytes at every point. From 2 to 20 m/s its overhead falls,
  that of AODV rises and that of DSDV changes little.
- Route changes: B.A.T.M.A.N. rises with speed. The DSDV counts are explained in
  `q3_aodv_dsdv_baseline.md`.

## Checks

- All 240 runs finished without errors.
- The AODV and DSDV values equal those in `q3_aodv_dsdv_baseline.md`.
- The B.A.T.M.A.N. values at 2 to 20 m/s equal the 1 s column of `q3_ogm_interval.md`.

## Reproduce

```
scripts/pipeline.sh -c Q3_Density
scripts/pipeline.sh -c Q3_Mobility
```

`Q3_Density` has to be exported first, since `Q3_Mobility` takes its 0 m/s point from it.
