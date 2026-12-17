# Quiet laptop replay, 18 December 2026

**Keep the audited pilot for evaluation.** Its strongest measured benefit is
on large local payloads across processes. Native Agnocast remains faster on
small messages and on the isolated Image transfer. Use intra-process delivery
where co-location is acceptable. Do not advertise a universal 1.2× bound.

From 00:53 to 02:32 JST the laptop ran sequential Lyrical Docker workloads.
The [reconciliation](verify.py) counts 652 workload runs, including four
[failed road controls](results/failures.csv). The 648 accepted runs include
intentional overload. Success there means that the workload ran and recorded
the loss. [Host samples](results/host.csv) saw at least 14,144 MiB available
and no suspension. Sampling cannot rule out scheduling noise. Road peak
memory reached 1,860 MiB within a 1,900 MiB container. Host headroom does
not guarantee container headroom.

## What changed with workload

Pairs are median / p95 in milliseconds. Path and crop use the pooled
post-warmup observations. Nominal and double show complete three-LiDAR
groups only. The partial groups include an intentional timeout.
[All stages](results/summary.csv) include both. Road values are medians
of two valid per-run statistics, including replacement fine trial 3 for
Cyclone. The independent road checker uses all 285 frames per valid run.

| Workload | rmw_agnocast | Native | Cyclone DDS | Zenoh |
|---|---:|---:|---:|---:|
| Path 10 Hz | .091 / .145 | .051 / .101 | .202 / .255 | .261 / .360 |
| Path 50 Hz | .052 / .145 | .038 / .103 | .118 / .241 | .157 / .347 |
| Straight crop 10 Hz | .481 / .596 | .371 / .664 | 1.271 / 1.490 | 1.153 / 1.373 |
| Straight crop 50 Hz | .372 / .552 | .314 / .654 | 1.092 / 1.315 | .840 / 1.168 |
| Branched sink 10 Hz | .780 / 1.089 | .620 / 1.082 | 1.804 / 2.117 | 1.416 / 1.818 |
| Branched sink 50 Hz | .608 / .861 | .579 / .981 | 1.507 / 1.862 | 1.174 / 1.397 |
| Nominal | 2.679 / 3.675 | 2.562 / 3.554 | 3.074 / 3.544 | 2.617 / 2.980 |
| Double | 2.568 / 3.682 | 2.511 / 3.579 | 2.825 / 3.165 | 2.551 / 3.042 |
| Sustained tracker, full | 4.578 / 5.319 | 4.421 / 5.036 | 6.265 / 6.835 | 5.987 / 7.053 |
| Fine readable edge | 2.374 / 3.977 | 2.141 / 3.432 | 10.561 / 13.486 | 6.642 / 8.102 |
| Fine private copy | 2.479 / 4.529 | 2.228 / 3.534 | 10.648 / 13.786 | 6.689 / 8.145 |
| Fine tracker | 53.605 / 76.374 | 53.930 / 76.110 | 63.340 / 85.402 | 57.641 / 79.219 |
| Coarse readable edge | 2.978 / 5.306 | 2.642 / 4.708 | incomplete | 8.507 / 10.212 |
| Coarse private copy | 3.073 / 5.928 | 2.738 / 4.922 | incomplete | 8.562 / 10.273 |
| Coarse tracker | 26.592 / 33.920 | 28.905 / 36.380 | incomplete | 31.498 / 37.524 |

The pilot's 10 Hz Path median was 1.80× native. Staged dynamic loans
intentionally change addresses. Earlier direct-loan results cannot represent
this version. No controlled attribution of the whole gap to staging was made.
The two network Path controls use the fixture's ROS executor path. Native
and pilot Path use bundled and standalone CIE respectively. These comparisons
include executor and application differences.

The main pilot crop arm requests views with ordinary publication. At 10 Hz
the [separate ownership trials](results/launches.csv) gave straight crop
medians of .556 ms with CPU storage, .510 with views and .492 with loans
plus views. The branched equivalents were .897, .780 and .739 ms.
On the [road graph](results/road.csv) the edge includes upstream computation.
The independent [input audit](results/road-checks.csv) counted 855 views
per pilot graph versus 855 copies in every CPU control. The CPU-only fine
readable edge rose to 3.476 / 7.210 ms. Fine graph CPU seconds were 19.68
for pilot views, 20.29 for CPU, 21.33 native, 24.47 Cyclone and 23.08 Zenoh.
Avoid inferring middleware-only CPU from these graph totals.

Cyclone coarse delivered 281, 284 and 284 of 285 frames. Fine round 2
delivered 285 but failed the point payload check. The cause remains open.
These are graph-level failures. Neither data corruption in DDS nor a
transport-level loss mechanism has been established.

## Delivery and ownership

* [Pressure](results/delivery.csv) used the explicit keep callback to inject
  stalls. Both pilot runs delivered 24, 27 and 32 of 32 near outputs at
  depths 5, 8 and 16. Far delivered 32 in every case. Rejecting stale samples
  at depth 8 discarded 11 more at entry. The independent two-callback
  saturation workload delivered both branches in full. Under deliberate
  overflow, the pilot, Zenoh and Cyclone paired 123/130, native 57/130 twice.
  No latency ranking is appropriate for different survivor sets.
* All eight sustained tracker runs recorded 600/600 samples in the historical
  SQLite fixture. [Dynamic load/unload](results/churn.csv) passed twice
  each for pilot, Cyclone and Zenoh. Native has no equivalent in this fixture.
* [Component containers](results/composition.csv) ran 126 graphs with 110
  one-MiB clouds each. At 10 Hz the median of the three process-separated
  readable / private-copy medians in µs was 173 / 215 for ordinary pilot,
  139 / 180 for views, 102 / 155 with loans plus views, 55 / 104 native,
  860 / 908 Cyclone and 701 / 725 Zenoh. Co-located ROS IPC gave 59 / 98,
  36 / 82 and 35 / 77 for pilot, Cyclone and Zenoh. ROS IPC flags and both
  pointers were checked. Native co-location still uses native delivery.
  Mixed includes a separate typed recorder and full MCAP verification.
  CPU and largest child RSS repeat per invocation across its reader rows.
* [Payload sweep](results/payload.csv) verified 9,600 messages in 160 graphs.
  At 10 Hz a scalar took 93 versus 62 µs median for one hop and 282 versus
  178 µs for three. The 4 MiB Image view took 107 versus 58 µs. At 16 MiB
  the reservation limit prevented payload identity on every frame, with
  898 versus 60 µs. See total time including preparation in the same file.
* [Gateway](results/gateway.csv) used a manual one-MiB Image route on
  loopback, with Python endpoints. All 3,960 messages arrived. The 12 export
  runs with an independent network recorder verified 1,320 MCAP images.
  At 10 Hz median export without / with recording was 4.27 / 4.82 ms on
  Cyclone and 3.50 / 3.44 ms on Zenoh. Import medians were 4.79 and 3.75 ms.
  These include the endpoints. They do not measure a physical network.

## Reproduction on the provisioned laptop

Experiment be5ff3e7e, standalone 70becca94, fixture checkout a39a35878.
Use the sibling autoware-buffer-clean checkout and existing colcon Release
prefixes. This is a record of a provisioned machine. The local fixture
builds, exported Lyrical filesystem and road data are prerequisites.
The [pilot pins](frozen.json), [Universe manifest](universe.manifest),
[observed maps](results/mapped.csv) and [component libraries](results/component-libraries.csv)
identify the runtime. Driver 2.4.1+rmw.1, srcversion D4B462B6C139F3CCA296C16,
build ID 95b198aac1e5125f4cdf473bc057c3e23b1fede5, deferred history enabled.
The native reference used its historical userspace on that same patched
driver. No stock-driver comparison was made. The composition and sweep
native port uses 72a719315 with pilot client libraries for ROS management.
Universe native uses its historical ROS libraries. Network Universe controls
check the mapped network RMW. The pilot checks the full five-library set.

Run from the transport checkout with fresh output directories. Preserve an
existing run before reusing these paths. The first commands prepare inputs
for the [component harness](../composition/README.md). Use the already
provisioned candidate, disclosure, native and ros overlays in build/composition.
Run the watcher alongside each timing block and stop it after the block.
The Universe replay starts its own watcher.

```bash
q=experiments/rmw-agnocast/qualification-dec
o=build/composition/dec
mkdir -p "$o"
cp "$q/frozen.json" "$q/check.py" "$o"
bash "$q/compose.sh" build
python3 "$q/watch.py" "$o" > "$o/host" &
watcher=$!
bash "$q/series" 0 1 2 3
kill "$watcher"
python3 "$q/prepare.py"
bash "$q/build-path.sh"
bash "$q/replay.sh" matrix
bash "$q/replay.sh" fine:cyclone:3 coarse:cyclone:3
bash "$q/ownership.sh"
bash "$q/extended.sh"
python3 "$q/watch.py" "$o" > "$o/late-host" &
watcher=$!
bash "$q/payload.sh" build
bash "$q/gateway.sh" 0 1 2 3
bash "$q/replay.sh" fine:candidate:cpu1 coarse:candidate:cpu1 coarse:candidate:cpu2 fine:candidate:cpu2
bash "$q/payload.sh" cpp-1 native-1 cyclone-1 zenoh-1 zenoh-2 cyclone-2 native-2 cpp-2 native-3 cpp-3 cpp-4 native-4
DETAIL=cpu bash "$q/replay.sh" branched10:candidate:cpu1 branched50:candidate:cpu1 branched10:candidate:cpu2 branched50:candidate:cpu2
DETAIL=loan bash "$q/replay.sh" branched10:candidate:loan1 branched50:candidate:loan1 branched10:candidate:loan2 branched50:candidate:loan2
kill "$watcher"
python3 "$q/collect.py"
python3 "$q/stats.py"
python3 "$q/verify.py"
```

The final command reconciles this snapshot, including the four failed controls.
A different failure count requires inspecting the new evidence. See
[raw frame summaries](results/frames.csv). Exclude ten startup frames on
short traces, four on synchronization and twenty on sustained. The Universe
summary uses nearest-rank p95. Component, sweep, gateway and road use
interpolated percentiles. Keep failed attempts alongside raw logs.

We excluded 34 fixture attempts before counting workload results. Six involved
the obsolete Path identity assumption, swapped crop arguments or the wrong
native hook. Two selected the wrong CIE overlay. Sixteen used a pilot library
without the stall callback and ten lacked the explicit keep policy required
to install it. Reruns required both stall markers. The command list describes
the corrected cases. The original execution included interleaved preflights
and retries. All changes are in the experiment harness.
