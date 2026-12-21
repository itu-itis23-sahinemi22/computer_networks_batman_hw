# Issue #10 — Q3 AODV & DSDV Baseline Runs (Density & Mobility)

## 1. Execution & Reproducibility

All 160 AODV and DSDV baseline runs were executed on branch `10-q3-aodv-dsdv-runs` using OMNeT++ 6.4.0 / INET 4.7.0 (release builds) via the new sweep script `scripts/run_q3_baselines.sh`:

```bash
# Inside OMNeT++ mingwenv.cmd (CLANG64)
cd /c/omnetpp-6.4.0-windows-x86_64/omnetpp-6.4.0/samples/computer_networks_batman_hw
./scripts/run_q3_baselines.sh --clean -j 10
```

**OMNeT++ 6.4.0 run-filter note:** Regex filters such as `$router =~ "*Aodv*"` or `".*Aodv.*"` select 0 runs in OMNeT++ 6.4.0. `scripts/run_q3_baselines.sh` uses exact equality filters (`$router == "inet.node.aodv.AodvRouter" && $numHosts == 10`, etc.), verified by `--dry-run`.

**Verified outputs (no B.A.T.M.A.N. runs executed; no provided files or INET sources modified):**

| Config | Router | Points | Seeds/pt | `.sca` | `.vec` |
| --- | --- | ---: | ---: | ---: | ---: |
| `Q3_Density` | `inet.node.aodv.AodvRouter` | 4 (`numHosts ∈ {10, 20, 30, 40}`) | 10 | 40 | 40 |
| `Q3_Density` | `inet.node.dsdv.DsdvRouter` | 4 (`numHosts ∈ {10, 20, 30, 40}`) | 10 | 40 | 40 |
| `Q3_Mobility` | `inet.node.aodv.AodvRouter` | 4 (`maxSpeed ∈ {2, 5, 10, 20}` m/s) | 10 | 40 | 40 |
| `Q3_Mobility` | `inet.node.dsdv.DsdvRouter` | 4 (`maxSpeed ∈ {2, 5, 10, 20}` m/s) | 10 | 40 | 40 |
| **Total** | | **16 blocks** | **10** | **160** | **160** |

* `*BatmanRouter*` files in `simulations/results/`: **0**.
* Scalar exports and per-run/summary CSVs: `simulations/results/csv/Q3_{Density,Mobility}_{scalars,metrics,summary}.csv` and `q3_baseline_timings.csv`.
* Diagnostic 2-protocol plots (kept out of `report/figures/` so Issue `#14` owns the final 3-protocol figures): `simulations/results/baseline_figures/baseline_Q3_{Density,Mobility}_*.{pdf,png}` (20 files).
* **Compatibility with Issue `#14`:** All 160 `.sca`/`.vec` files use OMNeT++'s standard filenames in `simulations/results/`. Once Issue `#14` runs the 80 B.A.T.M.A.N. runs into the same directory, `./scripts/export.sh Q3_Density && ./scripts/export.sh Q3_Mobility` followed by `python3 scripts/analyze_config.py -c Q3_Density` and `-c Q3_Mobility` will automatically merge all three protocols and write final figures to `report/figures/`.
* **Plotter compatibility fix:** `scripts/plot_style.py` was updated to drop `NaN` rows before computing `n < 2` warnings and rendering legend entries/bars, so AODV (which intentionally has `NaN` for `route_changes_per_node_min`) no longer creates an empty legend entry or bogus `n < 2` annotation on DSDV/B.A.T.M.A.N. route-change plots.

---

## 2. Wall-Clock Timing & B.A.T.M.A.N. Sweep Duration Estimate

Timings below were recorded at `-j 10` (1 balanced parallel wave per 10-seed block) on a 16-logical-processor Windows 11 host (`simulations/results/csv/q3_baseline_timings.csv`).

| Config | Router | Parameter | Runs | Block Wall Time (s) | Amortized s/run |
| --- | --- | --- | ---: | ---: | ---: |
| `Q3_Density` | `AodvRouter` | `numHosts=10` | 10 | 27.700 | 2.770 |
| `Q3_Density` | `AodvRouter` | `numHosts=20` | 10 | 76.877 | 7.688 |
| `Q3_Density` | `AodvRouter` | `numHosts=30` | 10 | 81.394 | 8.139 |
| `Q3_Density` | `AodvRouter` | `numHosts=40` | 10 | 136.083 | 13.608 |
| `Q3_Density` | `DsdvRouter` | `numHosts=10` | 10 | 26.730 | 2.673 |
| `Q3_Density` | `DsdvRouter` | `numHosts=20` | 10 | 79.065 | 7.907 |
| `Q3_Density` | `DsdvRouter` | `numHosts=30` | 10 | 149.853 | 14.985 |
| `Q3_Density` | `DsdvRouter` | `numHosts=40` | 10 | 276.897 | 27.690 |
| `Q3_Mobility` | `AodvRouter` | `maxSpeed=2` | 10 | 72.320 | 7.232 |
| `Q3_Mobility` | `AodvRouter` | `maxSpeed=5` | 10 | 98.494 | 9.849 |
| `Q3_Mobility` | `AodvRouter` | `maxSpeed=10` | 10 | 107.889 | 10.789 |
| `Q3_Mobility` | `AodvRouter` | `maxSpeed=20` | 10 | 127.124 | 12.712 |
| `Q3_Mobility` | `DsdvRouter` | `maxSpeed=2` | 10 | 186.578 | 18.658 |
| `Q3_Mobility` | `DsdvRouter` | `maxSpeed=5` | 10 | 189.381 | 18.938 |
| `Q3_Mobility` | `DsdvRouter` | `maxSpeed=10` | 10 | 192.683 | 19.268 |
| `Q3_Mobility` | `DsdvRouter` | `maxSpeed=20` | 10 | 203.133 | 20.313 |

**Aggregated simulation totals (excluding export/analysis):**

| Subset | Runs | Wall Time (s) | Wall Time (min) | Avg s/run |
| --- | ---: | ---: | ---: | ---: |
| `Q3_Density` — AODV | 40 | 322.054 | 5.37 | 8.051 |
| `Q3_Density` — DSDV | 40 | 532.545 | 8.88 | 13.314 |
| `Q3_Mobility` — AODV | 40 | 405.827 | 6.76 | 10.146 |
| `Q3_Mobility` — DSDV | 40 | 771.775 | 12.86 | 19.294 |
| **Total AODV** | 80 | 727.881 | 12.13 | 9.099 |
| **Total DSDV** | 80 | 1304.320 | 21.74 | 16.304 |
| **All 160 runs** | **160** | **2032.201** | **33.87** | **12.701** |

Total end-to-end runtime (including `--clean`, `opp_scavetool` export, and Python analysis/plotting) was **35 min 13 s**.

**Scaling observations:**
* Static DSDV wall time grows roughly quadratically with `numHosts` (`26.7 s → 79.1 s → 149.9 s → 276.9 s` from 10 to 40 nodes), tracking its O(N²) network-wide Hello flooding (`14.8 → 85.8 → 211.5 → 393.4` control pkts/s).
* Reactive AODV scales much more gently with density (`27.7 s → 76.9 s → 81.4 s → 136.1 s`) because control traffic is driven by the 5 active flows rather than every node pair, though mobility raises AODV runtime from `72.3 s` (2 m/s) to `127.1 s` (20 m/s) due to link-break rediscovery.
* Mobility adds ~25–35% overhead to DSDV wall time at 30 nodes (`149.9 s` static vs `186.6–203.1 s` mobile) primarily from `RandomWaypointMobility` position updates and wireless channel recalculations.

**Estimated B.A.T.M.A.N. sweep durations (at `-j 10`):**
B.A.T.M.A.N. is proactive like DSDV, but its default `ogmInterval = 1 s` is **5× faster** than DSDV's `helloInterval = 5 s`. Although B.A.T.M.A.N. suppresses non-best-hop rebroadcasts (unlike DSDV's full flood of every new sequence number), higher packet generation rate (UDP + IPv4 + 802.11 contention events) typically puts proactive flooding cost at **1×–3×** DSDV's runtime depending on mesh density and pruning effectiveness:

| Downstream Sweep | Runs | DSDV Baseline (1×) | Conservative 2×–3× Estimate | Notes |
| --- | ---: | ---: | ---: | --- |
| `#14` `Q3_Density` (B.A.T.M.A.N.) | 40 | ~8.9 min | **~18–27 min** | `numHosts=40` dominates (`ogmInterval=1 s`) |
| `#14` `Q3_Mobility` (B.A.T.M.A.N.) | 40 | ~12.9 min | **~26–39 min** | 30 nodes, mobile |
| **`#14` Combined total** | **80** | **~21.7 min** | **~44–65 min** | Plan ~1 hour; run overnight if `ogmInterval` produces heavy contention |
| `#23` `Q3_Failure` (all 3 protocols) | 30 | ~6.4 min (AODV+DSDV baseline) | **~12–20 min** | 30 static nodes (10 AODV + 10 DSDV + 10 B.A.T.M.A.N.) |
| `#15` `Q3_OgmInterval` (B.A.T.M.A.N.) | 40 | ~12.9 min (at 1 s equiv.) | **~25–45 min** | `0.5 s` block alone can be ~2× the `1 s` block; `2 s`/`4 s` much faster |

*(Running `-j 10` matches 10 seeds per block cleanly; if `Q3_Density` B.A.T.M.A.N. is batched across multiple blocks at once, `-j 12`–`14` can utilize more of the 16 threads.)*

---

## 3. Baseline Metrics Summary (Mean ± 95% CI, n = 10)

All statistics exclude the 30 s warm-up period (`effective_duration_s = 270 s`). Zero NaN values occurred for PDR, delay, overhead, or normalized overhead across all 160 runs (`min udp_recv_pkts = 4,044` in `Q3_Density` and `10,107` in `Q3_Mobility`, out of `13,500` sent packets per run).

### `Q3_Density` (static, 600 m × 600 m)

| Router | `numHosts` | PDR | Mean Delay (ms) | Overhead (B/s) | Normalized Overhead | Route Changes / Node / Min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AODV | 10 | 0.578 ± 0.140 | 598.30 ± 407.69 | 917.53 ± 316.37 | 0.0706 ± 0.0336 | — |
| AODV | 20 | 0.779 ± 0.102 | 211.46 ± 243.67 | 1516.70 ± 936.43 | 0.0869 ± 0.0619 | — |
| AODV | 30 | 0.808 ± 0.096 | 74.56 ± 33.28 | 1604.40 ± 653.16 | 0.0808 ± 0.0342 | — |
| AODV | 40 | 0.810 ± 0.098 | 69.53 ± 45.95 | 1652.50 ± 1456.67 | 0.0816 ± 0.0692 | — |
| DSDV | 10 | 0.582 ± 0.128 | 11.82 ± 4.57 | 532.27 ± 76.33 | 0.0372 ± 0.0050 | 153.55 ± 25.40 |
| DSDV | 20 | 0.817 ± 0.054 | 18.39 ± 5.41 | 3087.03 ± 82.74 | 0.1487 ± 0.0092 | 490.46 ± 13.79 |
| DSDV | 30* | 0.815 ± 0.037 | 27.20 ± 6.33 | 7613.60 ± 38.09 | 0.3665 ± 0.0180 | 821.93 ± 4.24 |
| DSDV | 40 | 0.798 ± 0.047 | 36.30 ± 9.25 | 14162.67 ± 164.33 | 0.6984 ± 0.0478 | 1156.27 ± 13.70 |

\* `Q3_Density` at `numHosts = 30` serves as the `0 m/s` point for `Q3_Mobility`.

### `Q3_Mobility` (30 nodes, RandomWaypointMobility, 5 s pause)

| Router | `maxSpeed` (m/s) | PDR | Mean Delay (ms) | Overhead (B/s) | Normalized Overhead | Route Changes / Node / Min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AODV | 0* | 0.808 ± 0.096 | 74.56 ± 33.28 | 1604.40 ± 653.16 | 0.0808 ± 0.0342 | — |
| AODV | 2 | 0.930 ± 0.054 | 38.11 ± 23.94 | 879.44 ± 317.68 | 0.0374 ± 0.0144 | — |
| AODV | 5 | 0.911 ± 0.045 | 52.96 ± 19.04 | 1811.73 ± 596.27 | 0.0791 ± 0.0276 | — |
| AODV | 10 | 0.886 ± 0.039 | 89.34 ± 42.62 | 2504.64 ± 561.75 | 0.1100 ± 0.0228 | — |
| AODV | 20 | 0.847 ± 0.039 | 111.26 ± 41.43 | 3596.68 ± 970.07 | 0.1666 ± 0.0477 | — |
| DSDV | 0* | 0.815 ± 0.037 | 27.20 ± 6.33 | 7613.60 ± 38.09 | 0.3665 ± 0.0180 | 821.93 ± 4.24 |
| DSDV | 2 | 0.881 ± 0.017 | 26.92 ± 4.11 | 7360.96 ± 58.59 | 0.3267 ± 0.0079 | 793.89 ± 6.52 |
| DSDV | 5 | 0.857 ± 0.032 | 30.39 ± 4.32 | 7364.75 ± 111.93 | 0.3366 ± 0.0149 | 794.29 ± 12.48 |
| DSDV | 10 | 0.850 ± 0.030 | 36.63 ± 7.30 | 7392.81 ± 72.10 | 0.3406 ± 0.0152 | 797.42 ± 8.01 |
| DSDV | 20 | 0.832 ± 0.022 | 41.22 ± 7.61 | 7465.33 ± 55.39 | 0.3509 ± 0.0093 | 805.50 ± 6.17 |

**Notable baseline patterns & edge cases:**
* **Static 30-node vs 2 m/s mobility jump:** Both AODV (`0.808 → 0.930` PDR) and DSDV (`0.815 → 0.881` PDR) deliver substantially *more* packets at 2 m/s than when static. In static random placements (`600 m × 600 m`), a subset of seeds suffer persistent poor/lossy links for one or more source–destination pairs (e.g., AODV `Q3_Density` min PDR = `0.300` at `numHosts = 10` vs `0.749` across all `Q3_Mobility` runs). Low mobility breaks persistent partitions and reduces average hop-loss streaks.
* **DSDV overhead invariance under mobility:** DSDV overhead stays nearly flat (`7361 → 7465 B/s`) across `2–20 m/s`, whereas AODV overhead rises **4.1×** (`879 → 3597 B/s`) as link breaks trigger route rediscoveries.
* **AODV delay tail at low density:** At `numHosts = 10`, AODV mean delay is `598.30 ± 407.69 ms` (buffering packets during route discovery over fragile/disconnected topologies), compared to `11.82 ± 4.57 ms` for DSDV (which drops unroutable packets rather than buffering them).
* **Route changes:** All 80 AODV runs record `NaN` for `route_changes_per_node_min` (only B.A.T.M.A.N. and DSDV are requested by the specification).

---

## 4. Observed INET DSDV Deviations from the Protocol Specification

Per the assignment instructions, INET's `Dsdv` implementation (`inet-4.7.0/src/inet/routing/dsdv/Dsdv.cc` and `Dsdv.ned`) was **not modified**; the following deviations from Perkins & Bhagwat's DSDV specification are documented directly from source inspection and our 160 baseline runs:

1. **Per-originator 16-byte `DsdvHello` flooding instead of full/incremental routing-table dumps**
   * *Code:* `Dsdv.ned:19-25` explicitly notes it is a "fairly incomplete / partial / unfinished implementation." `Dsdv.cc:149-185` sends a single fixed `b(128)` (16-byte) `DsdvHello` carrying only the sender's own address and sequence number (`chunkLength = b(128)`), which neighbors rebroadcast individually (`Dsdv.cc:319-329`).
   * *Empirical evidence:* Every single DSDV control packet across all 80 runs is exactly **36.0 bytes** (16 B `DsdvHello` + 20 B IPv4 header, no UDP header). Network-wide control rate scales quadratically with node count: `532.3 B/s` (14.8 pkts/s) at `N=10`, `3087.0 B/s` (85.8 pkts/s) at `N=20`, `7613.6 B/s` (211.5 pkts/s) at `N=30`, and `14162.7 B/s` (393.4 pkts/s) at `N=40`.

2. **Delete-then-add on every sequence-number refresh (zero in-place modifications)**
   * *Code:* `Dsdv.cc:299-318` calls `rt->deleteRoute(entrada_routing)` and `rt->addRoute(e)` whenever a received Hello is accepted — even when the next hop and hop count are identical.
   * *Empirical evidence:* Across **all 80 DSDV runs**, `route_table_modified` is strictly **0.0** (min = 0, max = 0), while `route_table_added` and `route_table_deleted` are virtually equal (mean `deleted - added` = `+1.58` in `Q3_Density` and `+0.13` in `Q3_Mobility`). For example, in static `Q3_Density`:
     * `N=10`: `3452.0` adds, `0.0` mods, `3457.6` deletes (`153.55 ± 25.40` changes/node/min).
     * `N=20`: `22072.7` adds, `0.0` mods, `22068.4` deletes (`490.46 ± 13.79` changes/node/min).
     * `N=30`: `55482.0` adds, `0.0` mods, `55479.2` deletes (`821.93 ± 4.24` changes/node/min).
     * `N=40`: `104060.0` adds, `0.0` mods, `104067.8` deletes (`1156.27 ± 13.70` changes/node/min).
   * *Implication for Q3 comparison (`#14`, `#16`, `#19`):* Even on a completely static, converged 30-node mesh, delete-then-add causes **at least** `2 × (N−1) × (60/5) = 696` route-table events/node/min just from periodic 5 s refreshes. Report this inflation clearly when comparing DSDV's `route_changes_per_node_min` against B.A.T.M.A.N. (which only emits `routeChanged` on real add/switch/remove).

3. **No weighted settling-time damping; duplicate rebroadcasts per sequence number**
   * *Code:* `Dsdv.cc:294-329` immediately accepts and schedules rebroadcast of the *first* Hello carrying a higher sequence number, and deletes/re-adds + rebroadcasts *again* if a later copy with the same sequence number arrives with fewer hops (`msgsequencenumber == stored && numHops < metric`). Note that `isForwardHello` is hardcoded to `false` (`Dsdv.h:53`), so only the `recHello` branch executes.
   * *Empirical evidence:* Every accepted/replaced route-table entry maps 1-to-1 to an extra rebroadcast: across all density levels, `ctrl_pkts == route_table_added + N × (270 s / 5 s)` **exactly** (e.g., at `N=30` static: `55,482.0 + 1,620 = 57,102.0` packets; at `N=40`: `104,060.0 + 2,160 = 106,220.0` packets). Moreover, static `route_changes_per_node_min` *exceeds* the pure 5 s refresh floor `24 × (N−1)` by **+7.6%** at `N=20` (`490.46` vs `456`), **+18.1%** at `N=30` (`821.93` vs `696`), and **+23.5%** at `N=40` (`1156.27` vs `936`) — directly quantifying extra same-sequence-number shorter-hop replacements (and expiry churn below). At `N=10`, disconnected topologies keep actual (`153.55`) below the connected floor (`216`).

4. **`routeLifetime` (5 s) equals `helloInterval` (5 s)**
   * *Code:* `Dsdv.ned:34, 37` defaults both `helloInterval` and `routeLifetime` to `5s`, and `Dsdv.cc:313` sets `expiryTime = simTime() + routeLifetime`. Because Hellos incur `broadcastDelay` jitter plus per-hop forwarding delay `intuniform(1, 50) / 100.0` (0.01–0.50 s per hop, `Dsdv.cc:323-324`), multi-hop refreshes routinely arrive *after* `purgeTimer` deletes the previous entry, creating spurious transient route expirations even in static topologies.

5. **No odd sequence numbers or triggered broken-link (`∞`-metric) advertisements**
   * *Code:* `Dsdv.cc:161` only increments `sequencenumber += 2` (even numbers). Neighbors never detect a broken link immediately or advertise an odd sequence number with infinite metric; stale routes remain active until `routeLifetime` expires passively via `purge()`.

6. **`netmask` parameter ignored (hardcoded `/32` host routes)**
   * *Code:* `Dsdv.cc:304` sets `Ipv4Address netmask = Ipv4Address::ALLONES_ADDRESS;` (commenting out `par("netmask")`), so `**.dsdv.netmask = "255.255.255.0"` in `simulations/omnetpp.ini` has no effect; all installed DSDV routes are `/32` host routes.
