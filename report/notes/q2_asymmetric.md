# Q2.2 Asymmetric links: results and notes (#11)

`Q2_Asymmetric`, 10 seeds per setting, 100 s, `windowSize = 64`. Mean ± 95% CI.
TQ, RQ and EQ are averaged from t = 65 s on, when the window is full.

## TQ_local of the node[0] <-> node[1] link

| Direction | Penalty | RQ (of 64) | EQ (of 64) | TQ_local |
|---|---|---:|---:|---:|
| node[0] -> node[1] | off | 11.8 ± 1.1 | 10.8 ± 1.1 | 225.6 ± 18.0 |
| node[0] -> node[1] | on | 11.8 ± 2.1 | 12.5 ± 1.2 | 104.2 ± 13.2 |
| node[1] -> node[0] | off | 62.3 ± 0.7 | 11.0 ± 1.0 | 44.5 ± 4.3 |
| node[1] -> node[0] | on | 62.0 ± 0.6 | 11.0 ± 1.6 | 44.8 ± 6.7 |

## Route node[0] -> node[1]

| Penalty | averageTq, direct | averageTq via node[2] | Route after t = 20 s | UDP received / sent |
|---|---:|---:|---|---:|
| off | 33.4 ± 8.9 | 171.9 ± 11.4 | via node[2], 100% of the time | 800 / 801 |
| on | 14.0 ± 6.2 | 164.7 ± 15.3 | via node[2], 100% of the time | 800 / 801 |

## Points for the report

- Why EQ/RQ rates node[0] -> node[1] as good: node[0] hears node[1]'s own OGMs and node[1]'s echoes over the
  same weak direction. Both counts are low by the same factor, which cancels in EQ/RQ.
- The ratio is not wrong: node[1] does receive node[0] well. It says nothing about the weak return direction,
  which 802.11 ACKs need.
- The penalty uses RQ alone: RQ = 11.8 gives TQ_asym = 255 - 255 * (52.2/64)^3 = 117, so TQ_local drops from
  about 226 to 104. For node[1] -> node[0] RQ is about 62, TQ_asym is about 255 and nothing changes.
- What keeps the route off the direct link without the penalty: `averageTq()` counts missing seqNums as 0.
  node[0] hears about 1 in 5 of node[1]'s OGMs directly, so the direct average is about 33. The path via node[2]
  delivers most seqNums, and the gap is far above `tqHysteresis` = 20.

## Reproduce

```
scripts/run.sh -c Q2_Asymmetric -- --cmdenv-express-mode=false --cmdenv-redirect-output=true \
    '--**.batman.cmdenv-log-level=detail' '--**.cmdenv-log-level=off'
python3 scripts/q2_asymmetric.py
```
