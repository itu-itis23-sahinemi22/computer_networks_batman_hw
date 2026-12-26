# Q3 Discussion Questions (1 & 2) and INET DSDV Deviations (#16)

Data-backed answers ready for the Q3 evaluation section of the report (`#19`). All numbers are
mean ± 95% CI over 10 seeds (`t = 30..300 s`, 270 s effective window) from `Q3_Density` and
`Q3_Mobility` (`report/notes/q3_density_mobility.md`, `report/notes/q3_aodv_dsdv_baseline.md`;
figures in `report/figures/Q3_Density_*` and `report/figures/Q3_Mobility_*`).

- Discussion question 3 (route recovery time vs. protocol timers) is in `report/notes/q3_failure.md` (`#23`).
- Discussion question 4 (whether one `ogmInterval` fits all speeds) is in `report/notes/q3_ogm_interval.md` (`#15`).

---

## Discussion Question 1: Lowest Overhead in the Static Network and Effect of Speed

> *Which protocol has the lowest overhead in the static network, and why does this change as speed increases?*

### Static network (`Q3_Density`, 10–40 static nodes, 5 CBR flows)

| Nodes | B.A.T.M.A.N. (B/s) | AODV (B/s) | DSDV (B/s) | B.A.T.M.A.N. norm. | AODV norm. | DSDV norm. |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 3037 ± 503 | 918 ± 316 | **532 ± 76** | 0.160 ± 0.015 | 0.071 ± 0.034 | **0.037 ± 0.005** |
| 20 | 15772 ± 638 | **1517 ± 936** | 3087 ± 83 | 0.620 ± 0.022 | **0.087 ± 0.062** | 0.149 ± 0.009 |
| 30 | 36153 ± 750 | **1604 ± 653** | 7614 ± 38 | 1.414 ± 0.028 | **0.081 ± 0.034** | 0.366 ± 0.018 |
| 40 | 63268 ± 1027 | **1652 ± 1457** | 14163 ± 164 | 2.478 ± 0.035 | **0.082 ± 0.069** | 0.698 ± 0.048 |

- **AODV has the lowest overhead across all well-connected static meshes (20, 30, and 40 nodes)**,
  both in control bytes per second (`1517–1652 B/s`) and in normalized overhead (`0.081–0.087`).
  Because AODV is reactive and INET defaults to `useHelloMessages = false` (`Aodv.ned`), idle
  nodes emit no periodic beacons; control traffic (RREQ/RREP/RERR, averaging `51.1–51.4 B` per
  packet with UDP+IPv4 headers) is generated only on demand for the 5 active CBR flows and scales
  almost flatly with node count once routes are found. At `N = 30` (the 0 m/s baseline of
  `Q3_Mobility`), DSDV sends **4.7×** and B.A.T.M.A.N. sends **22.5×** as many control bytes as
  AODV; at `N = 40`, the ratios grow to **8.6×** (DSDV) and **38.3×** (B.A.T.M.A.N.).
- **Sparse-network exception (`N = 10`):** At 10 static nodes in `600 m × 600 m`, **DSDV**
  (`532 ± 76 B/s`, norm. `0.037`) is lower than AODV (`918 ± 316 B/s`, norm. `0.071`). In sparse,
  partially disconnected topologies (AODV PDR `0.578`, down to `0.300` in individual seeds),
  unreachable or fragile flows cause AODV to flood repeated RREQ retries (`rreqRetries = 2`) as
  new CBR packets arrive every 100 ms, whereas DSDV's $O(N^2)$ Hello flood is small at `N = 10`
  and naturally truncated by partitions (`73.9%` of the connected ideal `720 B/s`).
- **Why proactive overhead grows quadratically (`O(N²)`):** Every node periodically originates
  routing broadcasts that are rebroadcast across the mesh.
  - **B.A.T.M.A.N.** floods 48 B packets (`20 B OGM + 8 B UDP + 20 B IPv4`) every `ogmInterval = 1 s`,
    bounded by $N^2 \times 48\text{ B/s}$ (`4800, 19200, 43200, 76800 B/s`) because each sequence
    number is rebroadcast at most once (`rebroadcastSeqs`). Measured static overhead stays at
    `82–84%` of this upper bound for `N = 20..40` (`63.3%` at `N = 10`).
  - **INET DSDV** floods 36 B packets (`16 B DsdvHello + 20 B IPv4`, no UDP) every
    `helloInterval = 5 s` (5× slower and 25% smaller per packet than B.A.T.M.A.N.). Its ideal
    single-rebroadcast flood is $N^2 \times 36 / 5\text{ B/s}$ (`720, 2880, 6480, 11520 B/s`),
    yet measured overhead reaches `107.2%`, `117.5%`, and `122.9%` of that ideal at `N = 20, 30, 40`
    because INET's DSDV rebroadcasts the same sequence number again when a shorter-hop copy arrives
    later (DSDV deviation #3 below). Even so, B.A.T.M.A.N. still sends `4.5–5.7×` more control bytes
    than DSDV at every static node count.

### How overhead changes with speed (`Q3_Mobility`, 30 nodes, 5 s pause)

| Max. speed (m/s) | B.A.T.M.A.N. (B/s) | AODV (B/s) | DSDV (B/s) | B.A.T.M.A.N. norm. | AODV norm. | DSDV norm. | DSDV / AODV (B/s) | B.A.T.M.A.N. / AODV (B/s) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 36153 ± 750 | **1604 ± 653** | 7614 ± 38 | 1.414 ± 0.028 | **0.081 ± 0.034** | 0.366 ± 0.018 | 4.7× | 22.5× |
| 2 | 37354 ± 523 | **879 ± 318** | 7361 ± 59 | 1.465 ± 0.019 | **0.037 ± 0.014** | 0.327 ± 0.008 | 8.4× | 42.5× |
| 5 | 34748 ± 540 | **1812 ± 596** | 7365 ± 112 | 1.388 ± 0.017 | **0.079 ± 0.028** | 0.337 ± 0.015 | 4.1× | 19.2× |
| 10 | 32396 ± 797 | **2505 ± 562** | 7393 ± 72 | 1.345 ± 0.026 | **0.110 ± 0.023** | 0.341 ± 0.015 | 3.0× | 12.9× |
| 20 | 29351 ± 894 | **3597 ± 970** | 7465 ± 55 | 1.334 ± 0.036 | **0.167 ± 0.048** | 0.351 ± 0.009 | 2.1× | 8.2× |

Increasing speed produces **three distinct behaviors** across the protocols:

1. **AODV overhead increases sharply with speed (4.1× from 2 to 20 m/s):**
   - From `2 m/s` to `20 m/s`, AODV control traffic rises from `879 ± 318 B/s` to `3597 ± 970 B/s`
     (`4.09×`), and normalized overhead rises from `0.037` to `0.167` (`4.51×`, amplified by PDR
     falling from `0.930` to `0.847`). Every link break on an active flow triggers an 802.11
     link-break callback, an RERR, and a new network-wide RREQ flood; faster nodes break active
     routes proportionally more often.
   - *Why `0 m/s` (`1604 B/s`) is higher than `2 m/s` (`879 B/s`):* In the static 30-node runs,
     several seeds place a flow across a persistent marginal shadowing link or partition (per-seed
     AODV overhead spans `161–3019 B/s`, PDR `0.505–0.997`), causing continuous MAC link-break
     rediscoveries throughout the 270 s run. Slow movement at `2 m/s` resolves persistent bad
     placements (`PDR 0.808 → 0.930`) while breaking links infrequently, giving AODV its minimum
     overhead.
2. **DSDV overhead stays nearly invariant (`7361–7465 B/s`, +1.4% from 2 to 20 m/s):**
   - Because INET's simplified DSDV implements no triggered broken-link updates (deviation #5), its
     control traffic is locked to the fixed `helloInterval = 5 s` flood regardless of node speed.
     Normalized overhead rises slightly (`0.327 → 0.351`) only because delivered data bytes decrease
     with PDR (`0.881 → 0.832`).
3. **B.A.T.M.A.N. overhead *decreases* with speed (−21.4% from 2 to 20 m/s):**
   - Control bytes fall monotonically from `37354 ± 523 B/s` at `2 m/s` (`36153 B/s` static) to
     `29351 ± 894 B/s` at `20 m/s` (−18.8% vs. 0 m/s). Normalized overhead also declines slightly
     (`1.465 → 1.334`, −8.9%) because control traffic drops faster than PDR (`0.996 → 0.861`).
   - *Mechanism (from `Batman.cc:384`, not separately instrumented in Q3):* B.A.T.M.A.N. rebroadcasts
     a non-direct OGM only if it arrives from `orig.bestNextHop`. At high speed, the cached best
     next hop frequently moves out of radio range before `averageTq()` (16 s window) or
     `originatorTimeout` (10 s) switches the route; OGMs arriving via other neighbors are not
     rebroadcast, which prunes part of the flood.
4. **Gap narrows sharply, without crossover in this 5-flow scenario:**
   - Even at `20 m/s`, AODV (`3597 B/s`) remains below DSDV (`7465 B/s`) and B.A.T.M.A.N.
     (`29351 B/s`) because only 5 of the 30 nodes originate data flows. However, the reactive
     advantage shrinks markedly as mobility increases: DSDV/AODV narrows from **8.4×** at `2 m/s`
     to **2.1×** at `20 m/s` (normalized: **8.8× → 2.1×**), and B.A.T.M.A.N./AODV narrows from
     **42.5×** to **8.2×** (normalized: **39.6× → 8.0×**). With more concurrent flows or higher
     speeds, AODV's linear-in-break-rate flooding would eventually overtake fixed-rate proactive
     protocols.

---

## Discussion Question 2: PDR Gap Between B.A.T.M.A.N. and DSDV (TQ vs. Hop Count)

> *Explain the delivery ratio gap between B.A.T.M.A.N. and DSDV in terms of the metric each protocol uses.*

### Observed PDR and delay gap

| Sweep / Point | B.A.T.M.A.N. PDR | DSDV PDR | PDR gap (B − D) | B.A.T.M.A.N. delay (ms) | DSDV delay (ms) |
|---|---:|---:|---:|---:|---:|
| Static `N = 10` | 0.746 ± 0.126 | 0.582 ± 0.128 | **+16.4 pts** | 6.4 ± 2.4 | 11.8 ± 4.6 |
| Static `N = 20` | 0.993 ± 0.010 | 0.817 ± 0.054 | **+17.6 pts** | 4.5 ± 1.2 | 18.4 ± 5.4 |
| Static `N = 30` (`0 m/s`) | 0.999 ± 0.002 | 0.815 ± 0.037 | **+18.4 pts** | 4.8 ± 1.2 | 27.2 ± 6.3 |
| Static `N = 40` | 0.997 ± 0.003 | 0.798 ± 0.047 | **+19.9 pts** | 6.4 ± 1.0 | 36.3 ± 9.2 |
| Mobile `2 m/s` (`N = 30`) | 0.996 ± 0.002 | 0.881 ± 0.017 | **+11.5 pts** | 5.9 ± 1.0 | 26.9 ± 4.1 |
| Mobile `5 m/s` (`N = 30`) | 0.978 ± 0.011 | 0.857 ± 0.032 | **+12.1 pts** | 9.1 ± 1.6 | 30.4 ± 4.3 |
| Mobile `10 m/s` (`N = 30`) | 0.941 ± 0.022 | 0.850 ± 0.030 | **+9.1 pts** | 14.0 ± 5.5 | 36.6 ± 7.3 |
| Mobile `20 m/s` (`N = 30`) | 0.861 ± 0.038 | 0.832 ± 0.022 | **+2.9 pts** (CIs overlap) | 18.1 ± 4.7 | 41.2 ± 7.6 |

### Why TQ beats hop count on the wireless channel

The `Q3_Mesh` channel uses 802.11g at 20 mW with `LogNormalShadowing` (`alpha = 2.5, sigma = 2`),
producing a wide transitional "grey zone" rather than a sharp disk range: reception probability is
~100% up to 120 m, ~95% at 150 m, ~80% at 180 m, ~57% at 200 m, ~36% at 220 m, and ~20% at 240 m
(`simulations/omnetpp.ini`).

1. **DSDV's hop-count metric selects lossy grey-zone shortcuts:**
   - DSDV minimizes hop count (`numHops < metric`, `Dsdv.cc:287`), treating every link that delivers
     even a single small (36 B) Hello broadcast as equally good (cost 1). Whenever a Hello succeeds
     across a 200–240 m marginal edge, DSDV replaces a clean 2-hop path of 100–120 m links with that
     1-hop shortcut.
   - Carrying 512 B unicast UDP frames (plus bidirectional 802.11 ACKs and ARP exchanges) over a
     20–57% reception link causes heavy MAC retries and frame drops. Crucially, increasing static
     density from `N = 20` to `40` creates *more* candidate neighbors at the edge of radio range, so
     DSDV's static PDR **plateaus and slightly declines** (`0.817 → 0.815 → 0.798`) while its mean
     delay doubles (`18.4 → 27.2 → 36.3 ms`) from 802.11 retransmissions.
   - **Direct drop evidence from DSDV `.sca` counters (mean ± 95% CI, n = 10, out of 13,500 sent UDP packets):**

| DSDV point | Lost UDP pkts | `wlan.mac` retry-limit drops | `wlan.mac.dcf` retried unicast tx | `ipv4.ip` ARP-fail drops | `ipv4.ip` no-route drops |
|---|---:|---:|---:|---:|---:|
| Static `N = 10` | 5641.9 ± 1730.3 | 1574.1 ± 826.3 | 17388.6 ± 6619.1 | 647.6 ± 231.1 | 4603.7 ± 1631.7 |
| Static `N = 20` | 2476.9 ± 733.3 | 2501.4 ± 710.0 | 29444.1 ± 5642.5 | 1332.2 ± 364.1 | 579.4 ± 382.0 |
| Static `N = 30` | 2500.9 ± 504.2 | 2408.5 ± 610.0 | 29210.7 ± 5068.3 | 1627.1 ± 273.4 | 290.3 ± 98.5 |
| Static `N = 40` | 2730.7 ± 634.6 | 2500.1 ± 618.6 | 29263.9 ± 5185.8 | 1838.0 ± 450.8 | 236.2 ± 41.6 |
| Mobile `2 m/s` | 1607.7 ± 226.8 | 1570.7 ± 254.9 | 19268.2 ± 2777.6 | 1072.5 ± 157.3 | 132.8 ± 24.4 |
| Mobile `5 m/s` | 1929.7 ± 430.7 | 1911.8 ± 469.4 | 21100.4 ± 4081.2 | 1105.9 ± 267.9 | 224.3 ± 71.9 |
| Mobile `10 m/s` | 2020.6 ± 411.2 | 2331.8 ± 454.6 | 25253.6 ± 4361.1 | 1097.0 ± 258.5 | 195.9 ± 45.2 |
| Mobile `20 m/s` | 2267.9 ± 292.4 | 2650.1 ± 432.9 | 27495.5 ± 3866.6 | 1091.5 ± 152.1 | 253.7 ± 49.3 |

   *(Note: per-layer drop counters also include secondary ICMP error frames generated after IP drops,
   so `retry-limit + ARP-fail + no-route` is not a disjoint sum of lost UDP packets; nonetheless,
   average dropped frame sizes are `566–570 B` at MAC and `538–540 B` at IP, confirming that unicast
   link-layer retries and ARP failures over marginal links dominate connected static DSDV loss.)*

2. **B.A.T.M.A.N.'s TQ metric filters out lossy links and exploits density:**
   - B.A.T.M.A.N. IV evaluates each candidate next hop by multiplicative path quality
     $\text{TQ}_{\text{path}} = \text{TQ}_{\text{OGM}} \cdot \text{TQ}_{\text{local}} / 255$
     with `hopPenalty = 15` (~5.9% per hop), averaged over `tqAverageWindow = 16` sequence numbers
     with every missing OGM counted as `0` (`averageTq()`).
   - A lossy grey-zone link is therefore penalized **twice**: its echo-based $\text{TQ}_{\text{local}}$
     is low, and each dropped OGM contributes a `0` to the 16-sequence-number average. This exact
     mechanism was isolated in `Q1_Diamond` (`report/notes/q1_experiments.md`), where a 220 m lossy
     link gave `averageTq ≈ 30` versus `~170` for a clean 3-hop path, causing B.A.T.M.A.N. to avoid
     the 2-hop shortcut 100% of the time and deliver `800/801` packets at `2.72 ms` delay.
   - In `Q3_Density`, higher density supplies more short, clean relays, allowing B.A.T.M.A.N. to
     climb from `0.746` (`N = 10`) to `0.993` (`N = 20`) and `0.999` (`N = 30`) while keeping delay
     at `4.5–6.4 ms` (4×–6× lower than DSDV because frames succeed on the first MAC attempt).

3. **Secondary INET DSDV contributor (`routeLifetime == helloInterval`):**
   - Even on connected static topologies, INET's DSDV suffers `236–579` `packetDropNoRouteFound`
     drops per run because `routeLifetime = 5 s` equals `helloInterval = 5 s` (deviation #4 below),
     so routing-table entries briefly expire before jittered multi-hop refreshes arrive. B.A.T.M.A.N.
     keeps `originatorTimeout = 10 s` (10× `ogmInterval`) and updates gateways in place without
     deleting active routes.

4. **Why the PDR gap shrinks under mobility (`+18.4 pts` at `0 m/s` → `+2.9 pts` at `20 m/s`):**
   - At `2 m/s`, gentle movement breaks DSDV's persistent static grey-zone routes: DSDV's MAC retry
     drops fall by 35% (`2408.5 → 1570.7`) and ARP failures by 34% (`1627.1 → 1072.5`), lifting
     DSDV PDR from `0.815` to `0.881` (+6.6 pts) and narrowing the gap immediately to `+11.5 pts`.
   - From `2 m/s` to `20 m/s`, B.A.T.M.A.N.'s historical TQ window becomes a lag: `averageTq()` spans
     16 sequence numbers (16 s at `ogmInterval = 1 s`), and switching also requires overcoming
     `tqHysteresis = 20` (or waiting `originatorTimeout = 10 s`). At `20 m/s`, a neighbor can cross
     radio range in ~10 s, so B.A.T.M.A.N. keeps routing through departing neighbors and its PDR
     falls by `13.5 pts` (`0.996 → 0.861`). DSDV replaces routes on every 5 s Hello without
     historical averaging or hysteresis, so its PDR drops more gradually (`0.881 → 0.832`, −4.9 pts).
     At `20 m/s`, the two effects nearly cancel (`0.861 ± 0.038` vs. `0.832 ± 0.022`), though
     `Q3_OgmSpeed` (`report/notes/q3_ogm_interval.md`) shows that halving `ogmInterval` to `0.5 s`
     restores B.A.T.M.A.N.'s `20 m/s` PDR to `0.924 ± 0.017` (+9.2 pts over DSDV).

---

## Observed INET DSDV Deviations from the Protocol Specification

Per the assignment instructions, INET 4.7.0's `Dsdv` module (`inet-4.7.0/src/inet/routing/dsdv/`)
was **not modified**; its deviations from Perkins & Bhagwat's DSDV specification are documented from
source inspection and verified across our 80 DSDV runs in `Q3_Density` and `Q3_Mobility` (plus 30
runs in `Q3_Failure`).

| # | Standard DSDV | INET 4.7.0 `Dsdv` implementation | Code reference | Empirical effect in Q3 |
|---|---|---|---|---|
| 1 | Periodic full table dumps + triggered incremental dumps to 1-hop neighbors | Floods single-originator 16 B `DsdvHello` packets directly over IPv4 (`Protocol::manet`, no UDP) | `Dsdv.ned:19-25`, `DsdvHello.msg:23-29`, `Dsdv.cc:158-193, 309-320` | Every control packet is exactly **36.0 B** (`16 B + 20 B IPv4`); packet rate scales as $O(N^2)$ (`14.8 → 85.8 → 211.5 → 393.4` pkts/s for `N = 10..40`) and stays flat under mobility (`7361–7465 B/s`). |
| 2 | Update existing route entry in place when refreshing sequence number | Calls `rt->deleteRoute()` then `rt->addRoute()` on every accepted Hello, even when next hop and hops are unchanged | `Dsdv.cc:291-307` | `routeTableModified == 0` in **all 80 runs**; `added ≈ deleted`. Static `N = 30` records `821.9 ± 4.2` route-table events/node/min (vs. `20.7` for B.A.T.M.A.N.), with a refresh floor of $2(N-1)(60/5) = 696$. |
| 3 | Weighted settling-time damping before advertising new routes | Immediately installs and rebroadcasts the first newer `seqNum` (`0.01–0.50 s` random delay), then replaces and rebroadcasts *again* on any later shorter-hop copy (`isForwardHello = false`) | `Dsdv.h:53`, `Dsdv.cc:284-320` | `ctrl_pkts == route_table_added + 54 N` **exactly** (0.0 error across all 80 runs). Excess rebroadcasts above a single flood reach **+7.6%** (`N=20`), **+18.1%** (`N=30`), and **+23.5%** (`N=40`), driving `821.9` vs. `696` events/node/min at `N = 30`. |
| 4 | Route timeout safely exceeds periodic update interval | `routeLifetime` (`5 s`) equals `helloInterval` (`5 s`), while Hellos incur `broadcastDelay` (`0–10 ms`) + `0.01–0.50 s/hop` jitter | `Dsdv.ned:34, 37`, `Dsdv.cc:193, 305, 313-319` | Refreshes routinely arrive after `purge()` deletes the previous route, causing spurious `packetDropNoRouteFound` losses even on static meshes (`579.4` at `N=20`, `290.3` at `N=30`, `236.2` at `N=40`). |
| 5 | Odd sequence numbers with `∞` metric triggered immediately on broken links | Only increments even sequence numbers (`sequencenumber += 2`); no link-failure hook or `∞`-metric advertisements | `Dsdv.cc:160, 364-373` | Stale routes expire passively via `routeLifetime = 5 s` or the next 5 s Hello flood. Explains flat mobility overhead (`7361–7465 B/s`) and `Q3_Failure`'s two-round recovery groups (`0–2 s` and `5.3–6.6 s`). |
| 6 | Configurable `netmask` parameter | `par("netmask")` is commented out; netmask is hardcoded to `ALLONES_ADDRESS` (`/32`) | `Dsdv.cc:296`, `omnetpp.ini:140` | `**.dsdv.netmask = "255.255.255.0"` in `omnetpp.ini` has no effect; all DSDV routes are `/32` host routes (matching B.A.T.M.A.N.'s `/32` granularity). |

### Implications to highlight in the report

1. **Route-changes comparison (`Q3_Density` / `Q3_Mobility`):** Because of deviations #2 and #3,
   INET's `routeAdded` + `routeChanged` + `routeDeleted` count for DSDV (`153.5–1156.3` /node/min
   static; `793.9–805.5` mobile) primarily measures periodic delete-then-add refreshes and
   shorter-hop duplicate churn rather than actual next-hop changes, whereas B.A.T.M.A.N.'s
   `routeChanged` signal (`5.6–40.3` static; `40.4–92.0` mobile) counts only genuine route
   additions, next-hop switches, and removals. The two curves should be interpreted with this
   implementation artifact explicitly noted.
2. **Startup phase synchronization (`maxVariance = 1 s`):** `Dsdv::start()` (`Dsdv.cc:117`)
   schedules every node's first Hello within `[0, 1 s]` rather than `[0, 5 s]`, bunching network-wide
   floods into 1 s windows every 5 s. As noted in `report/notes/q3_failure.md`, this phase alignment
   places a Hello round immediately after `t = 120 s` and makes DSDV's measured failure recovery
   time (`2.30 ± 1.15 s`) partly dependent on the shutdown timestamp.

---

## Reproducibility

All figures and numbers above come from the existing sweeps without modifying any simulator or
INET source files:

```bash
# Full 3-protocol Q3 density and mobility tables and figures (#14)
scripts/pipeline.sh -c Q3_Density
scripts/pipeline.sh -c Q3_Mobility

# Baseline AODV/DSDV verification (#10)
./scripts/run_q3_baselines.sh --clean -j 10
```
