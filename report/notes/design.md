# Design notes: data structures and rule mapping (#18)

Facts for the Design section. All code is in `src/batman/Batman.h` and `Batman.cc`. HNA (Q2.1) is not covered here.

## Data structures

| Structure | Key -> value | Purpose |
|---|---|---|
| `originators` | originator address -> `OriginatorEntry` | one entry per known node |
| `OriginatorEntry::curSeq` | newest seqNum | head of the sliding window |
| `OriginatorEntry::neighbors` | neighbor address -> `NeighborEntry` | candidate next hops toward the originator |
| `NeighborEntry::tqBySeq` | seqNum -> path TQ | input of `averageTq()`, also detects duplicates (rule 4) |
| `OriginatorEntry::directSeqs` | set of seqNums | RQ: OGMs received directly from the originator |
| `echoSeqs` | neighbor address -> set of own seqNums | EQ: own OGMs echoed back by that neighbor |
| `OriginatorEntry::rebroadcastSeqs` | set of seqNums | each seqNum is rebroadcast at most once |
| `bestNextHop`, `bestTq`, `route` | | the selected route and its entry in the IPv4 routing table |
| `lastSeen` (originator and neighbor) | time | input of the purge timer |

Why it is built this way:

- Windows are sets of seqNums, not counters or bit masks. RQ and EQ are the set sizes, and a duplicate cannot be counted
  twice.
- RQ belongs to the originator entry, not to the neighbor entry. Purging a silent neighbor does not erase its RQ window.
- EQ has its own map because it is indexed by the node's own seqNum, not by the seqNum of the originator.
- `tqBySeq` keeps max(`windowSize`, `tqAverageWindow` + 1) seqNums, so the average also works when `windowSize` is 16.
- `tqBySeq` stores the path TQ at the time of reception. A later change of TQ_local does not change old values.

## Sequence numbers

- `seqNewer(a, b)` is `(int16_t)(a - b) > 0`, so the comparison survives the wrap from 65535 to 0.
- `inWindow(seq, cur)` is true if `cur - seq` is in 0 .. `windowSize` - 1, with the same 16-bit arithmetic.
- `slideWindow()` runs when `curSeq` advances, `slideEchoWindow()` when the node sends its own OGM.

## Forwarding rules (Q1.2) in `processOgm()`

| Rule | Condition in the code | Side effect |
|---|---|---|
| 1 | `version != 4` or `sender == self` | |
| 2 | `originator == self` | first adds the seqNum to `echoSeqs[sender]` if `directLink` is set, `prevSender == self` and it is in the window |
| 3 | `prevSender == self` | |
| 4 | not newer than `curSeq`, and either outside the window or already in `tqBySeq` of this sender | |

- Every drop goes through `dropOgm(rule)`, which emits `ogmDropped` with the rule number.
- Order after the rules: window update, RQ (if the sender is the originator), TQ, `updateRoute()`, rebroadcast.
- Rebroadcast condition: `ttl > 1`, the seqNum was not rebroadcast before, and the sender is the originator or the best
  next hop. `updateRoute()` runs first, so the check uses the new best next hop.
- The copy has `prevSender` = sender, `tq` = TQ_fwd, `ttl` - 1, and `directLink` only if the sender is the originator.
- Sending at most one copy per seqNum is our addition to the rules. It bounds the overhead: at most one packet per node,
  originator and interval.

## TQ (Q1.3 and Q2.2), integers on the 0..255 scale

| Value | Code |
|---|---|
| TQ_local | `min(EQ, RQ) * 255 / RQ`, 0 if RQ = 0 (`computeLocalTq()`) |
| TQ_asym (Q2.2) | `255 - 255 * (W - RQ)^3 / W^3`, then `TQ_local * TQ_asym / 255` |
| TQ_path | `TQ_ogm * TQ_local / 255` |
| TQ_fwd | `TQ_path * (255 - hopPenalty) / 255` |
| average | sum over `curSeq` - 1 .. `curSeq` - `tqAverageWindow`, missing = 0, divided by `tqAverageWindow` (`averageTq()`) |

## Routes (Q1.4)

- `updateRoute()` runs after every accepted OGM. It takes the neighbor with the highest average.
- It switches only if the gain is at least `tqHysteresis` = 20. Hysteresis is skipped if there is no current next hop.
- A switch changes the gateway of the existing /32 route (`IRoute::MANET`), so there is no moment without a route.
- `purgeOriginators()` runs every `purgeInterval` = 1 s and removes entries that were silent for more than
  `originatorTimeout` = 10 s:
  - a silent originator: entry and routes are removed;
  - a silent neighbor: only that candidate is removed. If it was the next hop, a new one is selected at once.
- `routeChanged` values: 0 = added, 1 = next hop changed, 2 = removed.

## Lifecycle

- On shutdown or crash `clearState()` cancels all timers and pending OGMs and removes all routes and tables.
- `ownSeq` is not reset, so other nodes do not reject a restarted node as old (rule 4).

## Sizes used for the overhead

- OGM 20 B + UDP 8 B + IPv4 20 B = 48 B per control packet without HNA entries.
