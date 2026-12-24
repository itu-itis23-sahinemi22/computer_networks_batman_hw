# Q3 node failure: results and notes (#23)

30 static nodes, one relay shuts down at t = 120 s, 30 seeds, mean ± 95% CI. Figures are in `report/figures/`.

## Setup and assumptions

- **Which relay (assumption, state it in the report):** the assignment does not say which protocol's baseline defines
  the busiest relay. For each seed, all three protocols lose the same node: the one with the highest `numForwarded`
  summed over the three protocols.
- Flow end points (host[0..9]) are excluded. `numForwarded` also counts a node's own unicast packets, and an end point
  cannot recover its own flow.
- The relay differs per seed because node positions differ per seed. List: `report/figures/Q3_Failure_relays.csv`.
- Effect of the assumption: the chosen node is also the busiest relay of the protocol alone in 22 (AODV), 19
  (B.A.T.M.A.N.) and 12 (DSDV) of 30 seeds. Do not write "the busiest relay of each protocol".
- `Q3_FailureBaseline` is the same scenario without the shutdown. Up to t = 120 s all 450 flows are identical in both.
- 30 seeds instead of 10, because with 10 seeds only 3 AODV flows were affected.

## Recovery time

Definition: a flow is affected if it was delivering right before t = 120 s and then has a gap of at least 0.25 s that
starts within 0.1 s after the shutdown. Recovery time = first delivery after the gap - 120 s. Flows that have a gap at
t = 120 s in the baseline too are not counted (AODV 4, DSDV 3). The mean is taken per run first, then over the runs.

| | Recovery time | Median flow | Slowest flow | Affected flows | Runs with an affected flow |
|---|---:|---:|---:|---:|---:|
| B.A.T.M.A.N. | 8.58 ± 1.30 s | 9.09 s | 18.75 s | 53 of 149 | 29 of 30 |
| DSDV | 2.30 ± 1.15 s | 1.16 s | 6.63 s | 20 of 126 | 15 of 30 |
| AODV | 1.23 ± 0.64 s | 0.61 s | 7.59 s | 20 of 105 | 15 of 30 |

"of" = flows that were delivering right before the shutdown (150 flows in total). Every affected flow recovered.

- Same seed, only runs where both protocols have an affected flow: B.A.T.M.A.N. needs 8.1 ± 2.5 s longer than AODV and
  6.5 ± 2.2 s longer than DSDV (n = 14 each).
- The CIs of AODV and DSDV overlap: the data does not show which of the two is faster.
- Sensitivity to the definition: B.A.T.M.A.N. does not change for gaps of 0.25 to 1 s and grace times of 0.1 to 0.5 s.
  DSDV stays between 2.1 and 3.4 s. AODV stays between 1.2 and 3.0 s, except for a 1 s gap with a grace time of 0.2 s or
  more: then few flows are left and unrelated outages raise the mean to about 19 s.

## Other metrics (t = 30 to 300 s)

| | PDR | PDR without failure | PDR lost by the failure | Delay (ms) | Overhead (B/s) | Normalized overhead | Route changes / node / min |
|---|---:|---:|---:|---:|---:|---:|---:|
| B.A.T.M.A.N. | 0.982 ± 0.006 | 0.996 ± 0.003 | 1.4 ± 0.6 points | 6.9 ± 1.3 | 33331 ± 688 | 1.325 ± 0.022 | 20.2 ± 1.4 |
| DSDV | 0.752 ± 0.030 | 0.766 ± 0.028 | 1.5 ± 0.8 points | 27.9 ± 2.4 | 7169 ± 48 | 0.376 ± 0.014 | 773.5 ± 5.4 |
| AODV | 0.684 ± 0.063 | 0.716 ± 0.066 | 3.2 ± 3.2 points | 233.3 ± 93.6 | 3187 ± 1065 | 0.211 ± 0.079 | not requested |

- B.A.T.M.A.N. recovers slowest but still has the highest PDR: it loses about 9 s once, while AODV and DSDV lose packets
  during the whole run.
- These values use 30 seeds. The 30-node point of `Q3_Density` uses 10 seeds, so do not mix the two tables.

## Discussion question 3: recovery time and timers

**B.A.T.M.A.N.** has no failure message. Two mechanisms move the route:

| Mechanism | Parameters | Time |
|---|---|---|
| The dead next hop is purged | `originatorTimeout` = 10 s, `purgeInterval` = 1 s | 9 to 11 s |
| The average of the dead path falls until another neighbor is better by `tqHysteresis` = 20 | `ogmInterval`, `tqAverageWindow` = 16 | depends on the alternative, 1 to 9 s |

- 24 of 53 flows recover between 9 and 11.1 s, 22 earlier and 7 later.
- Checked in the log for two flows. Seed 9, flow 3 -> 8: the dead next hop is purged at t = 130.00 s and traffic resumes
  at 130.09 s. Seed 4, flow 0 -> 5: the first replacement at 130.00 s does not deliver, the next switch at 134.00 s does,
  which gives 15.0 s.
- Why the average often does not help in time: nodes rebroadcast only OGMs from their best next hop. If all neighbors
  relied on the dead relay, no newer OGM arrives, `curSeq` stands still and the average does not fall.
- `ogmInterval` sets how fast the average falls, but not the timeout. A shorter `originatorTimeout` would shorten the 9 to 11 s
  group. Neither was varied here.
- `windowSize` has no direct effect: it is used for RQ and EQ, not for the timeout or the average (from the algorithm,
  not measured).

**AODV** reacts to the failure itself: 802.11 gives up after its retry limit (7 short / 4 long), AODV gets the link-break
signal, sends an RERR, and the source starts a new route discovery.

- Half of the affected flows recover in about 0.5 s. The slow ones (4.5 and 7.6 s) are likely repeated discoveries
  (`netTraversalTime` = 2.8 s, `rreqRetries` = 2). Not traced.
- `useHelloMessages` is false in INET, so no Hello timer is involved. `activeRouteTimeout` = 3 s does not matter for a
  flow that sends every 0.1 s.

**DSDV** has no broken-link message in INET. The route is replaced by the next Hello flood that arrives over another
neighbor (`helloInterval` = 5 s) or expires (`routeLifetime` = 5 s).

- 15 of 20 flows recover within 2 s and 5 flows after 5.3 to 6.6 s: they got the new route in the first or in the second
  Hello round after the failure.
- **The short time is partly luck.** All nodes send their first Hello between 0 and 1 s and then every 5 s, so a
  round starts right after t = 120 s. A failure just after a round would take up to about 5 s longer. This follows from
  the code (`maxVariance` = 1) and the two groups above. Other failure times were not simulated.

## Limits

- AODV and DSDV have fewer affected flows partly because fewer of their flows were delivering before the failure.
- Recovery needs an alternative path. In these topologies every affected flow had one.

## Reproduce

Set `INET_ROOT` first, see `scripts/run.sh --help`. The relay list is already in `Q3_Failure`; `busiest_relay.py` prints it.

```
scripts/run.sh -c Q3_FailureBaseline
scripts/export.sh Q3_FailureBaseline --vectors
python3 scripts/busiest_relay.py
scripts/run.sh -c Q3_Failure
scripts/export.sh Q3_Failure --vectors
python3 scripts/analyze_config.py -c Q3_Failure \
    --baseline-vectors simulations/results/csv/Q3_FailureBaseline_vectors.csv
```

- Seeds 0 to 9 of the baseline were taken from `Q3_Density` with 30 nodes, which has the same settings (checked with one run).
- Representative run for the submission: seed 9. Flow 3 -> 8 is affected with all three protocols (B.A.T.M.A.N. 10.1 s,
  AODV 2.1 s, DSDV 1.0 s).
