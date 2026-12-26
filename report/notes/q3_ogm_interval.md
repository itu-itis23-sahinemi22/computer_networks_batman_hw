# Q3 ogmInterval sweep: results and notes (#15)

B.A.T.M.A.N. only, 30 nodes, 10 seeds per point, mean ± 95% CI over t = 30 to 300 s. Figures are in `report/figures/`.

- `Q3_OgmInterval`: the sweep the assignment asks for (maximum speed 5 m/s).
- `Q3_OgmSpeed`: the same sweep at 2, 10 and 20 m/s, for discussion question 4. Its figures also contain the 5 m/s runs.

## Results

Packet delivery ratio:

| max. speed | 0.5 s | 1 s | 2 s | 4 s |
|---:|---:|---:|---:|---:|
| 2 m/s | 0.997 ± 0.002 | 0.996 ± 0.002 | 0.993 ± 0.005 | 0.977 ± 0.017 |
| 5 m/s | 0.985 ± 0.007 | 0.978 ± 0.011 | 0.956 ± 0.027 | 0.925 ± 0.015 |
| 10 m/s | 0.966 ± 0.010 | 0.941 ± 0.022 | 0.878 ± 0.034 | 0.845 ± 0.047 |
| 20 m/s | 0.924 ± 0.017 | 0.861 ± 0.038 | 0.783 ± 0.026 | 0.701 ± 0.038 |

Mean delay (ms):

| max. speed | 0.5 s | 1 s | 2 s | 4 s |
|---:|---:|---:|---:|---:|
| 2 m/s | 7.7 ± 1.6 | 5.9 ± 1.0 | 5.1 ± 1.0 | 6.6 ± 2.4 |
| 5 m/s | 10.2 ± 2.7 | 9.1 ± 1.6 | 10.4 ± 2.2 | 13.0 ± 2.8 |
| 10 m/s | 13.8 ± 2.9 | 14.0 ± 5.5 | 16.5 ± 4.4 | 18.9 ± 4.6 |
| 20 m/s | 19.3 ± 4.8 | 18.1 ± 4.7 | 24.4 ± 5.5 | 26.4 ± 4.9 |

Overhead (B/s, whole network):

| max. speed | 0.5 s | 1 s | 2 s | 4 s |
|---:|---:|---:|---:|---:|
| 2 m/s | 72727 ± 909 | 37354 ± 523 | 18618 ± 246 | 9156 ± 179 |
| 5 m/s | 69786 ± 1054 | 34748 ± 540 | 16590 ± 400 | 8245 ± 190 |
| 10 m/s | 66656 ± 1127 | 32396 ± 797 | 14724 ± 531 | 7592 ± 195 |
| 20 m/s | 60973 ± 1697 | 29351 ± 894 | 13423 ± 324 | 6724 ± 177 |

Normalized overhead (control bytes / delivered data bytes):

| max. speed | 0.5 s | 1 s | 2 s | 4 s |
|---:|---:|---:|---:|---:|
| 2 m/s | 2.850 ± 0.034 | 1.465 ± 0.019 | 0.732 ± 0.010 | 0.366 ± 0.006 |
| 5 m/s | 2.767 ± 0.029 | 1.388 ± 0.017 | 0.678 ± 0.011 | 0.348 ± 0.007 |
| 10 m/s | 2.695 ± 0.053 | 1.345 ± 0.026 | 0.656 ± 0.019 | 0.352 ± 0.016 |
| 20 m/s | 2.579 ± 0.068 | 1.334 ± 0.036 | 0.670 ± 0.022 | 0.376 ± 0.018 |

Route changes per node per minute:

| max. speed | 0.5 s | 1 s | 2 s | 4 s |
|---:|---:|---:|---:|---:|
| 2 m/s | 71.7 ± 3.3 | 40.4 ± 2.1 | 26.4 ± 1.3 | 33.4 ± 3.3 |
| 5 m/s | 85.1 ± 3.1 | 54.3 ± 2.0 | 44.7 ± 2.0 | 58.1 ± 4.0 |
| 10 m/s | 100.0 ± 4.2 | 69.7 ± 2.7 | 66.0 ± 4.6 | 81.6 ± 5.3 |
| 20 m/s | 126.7 ± 5.1 | 92.0 ± 3.1 | 88.2 ± 4.7 | 111.1 ± 4.8 |

## Discussion question 4: no single best `ogmInterval`

PDR lost compared with `ogmInterval` = 0.5 s, in percentage points (difference per seed, mean ± 95% CI):

| max. speed | 1 s | 2 s | 4 s | longest interval without a significant loss |
|---:|---:|---:|---:|---|
| 2 m/s | 0.1 ± 0.3 | 0.3 ± 0.5 | 2.0 ± 1.6 | 2 s |
| 5 m/s | 0.7 ± 1.3 | 2.9 ± 2.4 | 6.0 ± 1.7 | 1 s |
| 10 m/s | 2.5 ± 1.9 | 8.9 ± 3.5 | 12.1 ± 4.2 | 0.5 s |
| 20 m/s | 6.3 ± 3.6 | 14.0 ± 3.2 | 22.3 ± 3.5 | 0.5 s |

- The faster the nodes, the shorter the interval has to be. 0.5 s always has the highest mean PDR, but at 2 m/s it sends
  3.9 times the bytes of 2 s for 0.3 points, which is within the noise.
- Going from 1 s to 0.5 s costs about 32 to 35 kB/s at every speed. It gains 0.1 points at 2 m/s and 6.3 points at 20 m/s.
- At 10 and 20 m/s the best value is the shortest one in the sweep, so an even shorter interval could be better. This was
  not measured.
- 1 s (the default) is a reasonable compromise if one value must serve all speeds: it loses at most 6.3 points to 0.5 s
  and halves the overhead.

## Notes

- Overhead follows 1/`ogmInterval`: halving the interval roughly doubles it at every speed.
- Why long intervals lose packets at high speed (from the algorithm): `averageTq()` covers 16 sequence numbers, which is
  8, 16, 32 and 64 s. At 20 m/s a neighbor can leave the radio range long before its average drops.
- Overhead falls by 16 to 28% from 2 to 20 m/s. Likely reason: only OGMs from the best next hop are rebroadcast, and
  with fast nodes the best next hop is more often out of range. Not measured separately.
- Route changes have a minimum at 2 s. Below it, more OGMs give more TQ updates and more switches. At 4 s routes are also
  removed and added again: 5 removals per node per minute at 5 m/s, against 0.7 at 2 s and 0.2 at 1 s.
  `originatorTimeout` = 10 s spans only 2.5 OGMs at 4 s, so a few lost OGMs are probably enough to lose the originator. The sweep keeps
  `originatorTimeout` fixed, so part of the PDR loss at 4 s may come from this.
- Delay differences between neighboring intervals are mostly within the noise. The CIs are wide.
- Delay counts delivered packets only.

## Reproduce

Set `INET_ROOT` first, see `scripts/run.sh --help`.

```
scripts/run.sh -c Q3_OgmInterval
scripts/run.sh -c Q3_OgmSpeed
scripts/export.sh Q3_OgmInterval
scripts/export.sh Q3_OgmSpeed --glob 'Q3_Ogm*'
python3 scripts/analyze_config.py -c Q3_OgmInterval
python3 scripts/analyze_config.py -c Q3_OgmSpeed
```
