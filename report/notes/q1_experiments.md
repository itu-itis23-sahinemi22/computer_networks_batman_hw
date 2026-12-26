# Q1.5 Chain, Diamond and Grid: results and notes (#12)

10 seeds per point, mean ± 95% CI. Figures and tables are in `report/figures/`.

## Q1_Chain: convergence vs `ogmInterval` (60 s)

| ogmInterval | All routes exist | All nodes known | Overhead per node |
|---:|---:|---:|---:|
| 0.5 s | 3.43 ± 0.52 s | 2.24 ± 0.44 s | 561 ± 3 B/s |
| 1 s | 6.15 ± 0.60 s | 4.80 ± 0.59 s | 276 ± 1 B/s |
| 2 s | 13.35 ± 3.11 s | 8.23 ± 1.32 s | 134 ± 1 B/s |

- "All routes exist": every node has a route to the other 5. "All nodes known": every node has received an OGM of
  the other 5. Use the first one as convergence time.
- Convergence takes about 6 to 7 OGM intervals. Routes come later than the first OGM because the newest seqNum is
  skipped in `averageTq()` and TQ_local needs an echo first.

## Q1_Diamond: path A -> D (100 s, `ogmInterval` = 1 s)

| Path | Share of time after t = 20 s |
|---|---:|
| A-C1-C2-D | 61 ± 21% |
| A-B-C2-D | 39 ± 21% |
| A-B-D | 0% |

| averageTq toward D | Value |
|---|---:|
| at B, via C2 | 229 ± 5 |
| at B, via D directly | 30 ± 9 |
| at A, via C1 | 170 ± 12 |
| at A, via B | 166 ± 14 |

| TQ_local | Value |
|---|---:|
| B -> D (220 m) | 97 ± 29 |
| A -> B, A -> C1, B -> C2, C1 -> C2, C2 -> D | 250 to 253 |

- A -> D flow: 800 of 801 packets delivered in every run, mean delay 2.72 ms.
- RIP counts hops, so it would choose a 2-hop path such as A-B-D and use the lossy 220 m link.
- TQ rejects B-D twice: TQ_local is low, and missing seqNums count as 0 in the average.
- B-C2 is only 125 m, so A-B-C2-D is as good as A-C1-C2-D. The averages at A differ by less than the noise, and A
  sometimes switches when the gap reaches `tqHysteresis` = 20. The wide CI of the path shares comes from this.
- The averages at A are below the ideal value of about 220. B and C1 sometimes hear D directly over the lossy link and
  rebroadcast that copy first. Each seqNum is rebroadcast once, so the better copy via C2 is then not forwarded.

## Q1_Grid: overhead vs `ogmInterval` and `windowSize` (60 s)

Overhead per node (B/s):

| ogmInterval | W = 16 | W = 64 | W = 128 |
|---:|---:|---:|---:|
| 0.5 s | 2155 ± 6 | 2153 ± 7 | 2157 ± 8 |
| 1 s | 1094 ± 3 | 1095 ± 4 | 1095 ± 4 |
| 2 s | 538 ± 4 | 538 ± 3 | 538 ± 3 |

Route changes per node per minute:

| ogmInterval | W = 16 | W = 64 | W = 128 |
|---:|---:|---:|---:|
| 0.5 s | 91.6 ± 0.6 | 74.7 ± 1.6 | 73.1 ± 2.0 |
| 1 s | 56.8 ± 0.8 | 50.7 ± 0.7 | 50.7 ± 0.7 |
| 2 s | 41.4 ± 1.0 | 40.5 ± 0.9 | 40.5 ± 0.9 |

- Overhead follows 1/`ogmInterval`. Upper bound: each node sends one 48-byte packet (20 OGM + 28 headers) per
  originator and interval, 25 * 48 / `ogmInterval` = 2400, 1200 and 600 B/s. The runs reach about 90% of it.
- `windowSize` does not change the overhead: it changes how links are rated, not how many OGMs are sent.
- A small window makes TQ_local noisier, so routes change more often.
- W = 64 and W = 128 are identical at 1 s and 2 s because 60 s is too short to fill 64 seqNums. The same holds for
  W = 128 at 0.5 s, which only fills after 64 s. State this limit in the report.
- Time until all routes exist does not depend on `windowSize`: 3.7 s, 6.3 s and 13.4 s for 0.5, 1 and 2 s.

## Trade-off

- A shorter `ogmInterval` converges faster and costs proportionally more bytes.
- Reaction to a link that gets worse (from the algorithm, not measured here): `averageTq()` covers 16 intervals, so 8, 16
  or 32 s. A larger `windowSize` also keeps old RQ and EQ counts longer.
- A dead node is removed by `originatorTimeout` = 10 s, independent of both parameters.

## Reproduce

Set `INET_ROOT` first, see `scripts/run.sh --help`.

```
scripts/pipeline.sh -c Q1_Chain --vectors
scripts/pipeline.sh -c Q1_Grid --vectors
scripts/run.sh -c Q1_Diamond -- --cmdenv-express-mode=false --cmdenv-redirect-output=true \
    '--**.batman.cmdenv-log-level=detail' '--**.cmdenv-log-level=off'
scripts/pipeline.sh -c Q1_Diamond --skip-run
python3 scripts/q1_diamond.py
```
