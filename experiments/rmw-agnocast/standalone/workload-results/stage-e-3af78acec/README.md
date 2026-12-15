# Stage E regression on the Lyrical laptop

The experiment subject is 3af78acec. Standalone 9bc83d1 contains the same
rmw_agnocast tree. The preceding build is Stage D at 25e5f136c. The
experiment ran the existing Clang 21 Release binaries in sequential
Lyrical Docker containers on one host. It used the 2.4.1 hook and
driver. The native RMW runs used the stripped environment. Network
comparisons used loopback. GPU IPC and communication between physical
hosts were outside this run.

## Reading the results

[Universe](universe.csv) contains one row per launch. The status column
reports the live and bag verifier. Failed launches stay in the file
with timing fields blank. The separate signature comparison counts
frames with missing or different cloud width, detection count or track
count after aligning timestamps. A nonzero count requires investigation
even when the recorder and live graph passed.

- `native` uses native Agnocast and bundled CIE for the three LiDARs
  through the cloud handoff. The rest of this graph uses Cyclone DDS.
- `d` and `e` use the respective rmw_agnocast versions with standalone
  CIE. `old` reruns the archived generic Buffer option B installation.
  `cyclone` and `zenoh` use their network RMWs with standalone CIE on
  the synchronizer. These four configurations keep their RMW after the handoff.
- `dpoll` and `epoll` select direct polling on /perception/cloud in the
  replay environment. Other Universe runs use ordinary reception.
- Read and copy start just before the first of three input publications.
  Read ends when the handoff can access the bytes. Copy ends when a new
  private cloud is populated. Live cloud and tracker latencies start
  before input preparation. Native and RMW applications do different
  work before publication. Compare each metric on its own clock.
- CPU is cgroup CPU time over the replay interval. Temperatures are sampled
  host Tctl values. The first sample follows launch by about one second.
  Memory is host MemAvailable sampled during the launch. Runs share a
  laptop with other activity. There was no CPU pinning.

[Path](path.csv) uses 60 messages per cell with 64 poses and an 80-byte
frame ID per pose. Timing runs from the writer immediately before
publication to callback entry. The native reader uses bundled CIE,
the Agnocast RMW readers use standalone CIE, and the network readers
use the original single-threaded ROS fixture. For Path only, the polling
arms select /path_latency. The sender and reader verify sequence,
nested data and retained contents. The shared arms additionally require
identical message and nested allocation addresses. Path and Universe
measure different operations.

[Wait and RPC](micro.csv) reports individual launch statistics in
microseconds. The wait probe uses two threads in one process, an
acknowledged Int32 and a guard condition. The RPC probe uses two
processes, SetBool and an 8-byte or 64 KiB reply. The wait probe
reports process CPU including the sender. Neither probe measures
the complete Autoware graph.

## Three-LiDAR results

Each launch replayed 285 triples and 825 reference paths while recording
locally to MCAP. The coarse grid is 0.50 m. The optional Buffer backend
was enabled on the RMW synchronizer and handoff. Each verified Agnocast
synchronizer run used 855 input views. The table pools frame timings
from runs that passed the live and bag checks and averages CPU seconds per
launch. Each timing cell is median / p95 in milliseconds.

| Coarse graph | Passed / launched | Readable | Private copy complete | Tracker | CPU s |
|---|---:|---:|---:|---:|---:|
| Native + bundled CIE | 2/3 | 2.78 / 6.32 | 2.89 / 6.47 | 29.00 / 38.21 | 11.83 |
| Stage D + standalone CIE | 2/2 | 5.23 / 7.03 | 5.35 / 7.65 | 28.72 / 35.98 | 11.92 |
| Stage E + standalone CIE | 3/3 | 5.22 / 7.01 | 5.35 / 7.77 | 28.59 / 35.85 | 11.77 |
| Cyclone DDS | 2/3 | 12.85 / 17.50 | 12.97 / 17.79 | 34.97 / 47.00 | 14.85 |
| Zenoh | 2/2 | 8.31 / 10.42 | 8.36 / 10.48 | 31.31 / 38.31 | 13.27 |
| Archived generic Buffer | 2/2 | 4.03 / 6.71 | 4.25 / 7.23 | 27.30 / 35.82 | 11.69 |

The local readable median is 1.88 times native on Stage E. Its p95
is 1.11 times native. For copy completion the ratios are 1.85 and 1.20.
The median gap also appears on Stage D. The archived version gave 5.23
and 3.12 ms in separate launches. This does not identify why earlier
measurements were faster. CPU, scheduling, and launch differences need
a controlled investigation before attributing that difference to code.

### Exceptions retained

- Native run 2 missed live group 279 after handoff. All 285 clouds
  were present in the edge trace and MCAP. The first missing stage
  downstream of the handoff was not isolated.
- Cyclone run 2 produced 285 outputs but group 271 had 24,212 points
  instead of 160,046. Its CRC matched the right and left cropped clouds
  in that order. The top cloud's 135,834 points were missing. Readable
  latency was 81.71 ms with an 80 ms synchronizer timeout. The trace
  cannot distinguish late input, transport loss or scheduling delay.
- Native and Cyclone each passed an unchanged third launch. The two
  failed runs above are excluded from pooled timing.
- Stage D coarse run 2 passed coverage and payload checks. Track counts
  differed from native run 1 on ten frames. All three Stage E coarse
  runs matched the reference signatures.
- With direct polling on /perception/cloud the Stage D recorder aborted
  before input started. The subscription rejected new-message callback
  registration. Stage E accepted the callback and completed the fine
  graph with 285 clouds and 825 paths in the bag. Its tracker p95 was
  76.13 ms. No timing comparison exists for this failed Stage D case.

With ordinary reception on the 0.25 m grid, D and E both passed.
All three complete fine runs agreed on the per-frame signatures.
D and E readable medians were 4.03 and 4.09 ms. Tracker p95 was 76.21
and 77.44 ms. One launch per configuration is insufficient to rank them.

## Focused regression

All 20 RMW tests, the IPC test, mixed-language Buffer checks, production
dependency checks and idle-reader probe passed. A Python client completed
96 pipelined calls across 12 client lifetimes plus a C++ parameter lookup.
A C++ client checked 1,100 Python responses. The separate service matrix
ran four launches per version and reply size. The median of launch
medians for D and E was 30.57 and 30.08 µs at 8 bytes, 36.99 and 31.18 µs
at 64 KiB. The service benchmark uses ordinary reception, so these timings
cannot establish a direct-wait optimization.

Across six launches each, Stage E reduced the median empty poll from
3.25 to 0.69 µs against the Stage D default. Loaded wait-and-take
median / p95 went from 12.46 / 15.28 to 10.68 / 13.42 µs.
The D drain configuration measured 10.91 / 13.62 µs under load.

Both gateway CTests, policy and five framing cases passed. Eight
network routes delivered 20/20 each and four grouped deployments
delivered 60/60 each. Both normal ownership tests delivered 40/40.
Twelve startup elections passed across Cyclone DDS and Zenoh.
Forced owner loss recovered in 400.5 ms with 225/240 delivered,
ordered and unique. The 15 missing samples were not replayed.

## Path results

All 24 launches passed. Each cell pools 120 validated messages from
two launches in opposite orders. Values are median / p95 in µs.

| Reader | 10 Hz | 50 Hz |
|---|---:|---:|
| Native + bundled CIE | 41.26 / 54.86 | 38.33 / 44.17 |
| D direct + standalone CIE | 51.95 / 78.02 | 44.89 / 57.33 |
| E direct + standalone CIE | 47.94 / 90.50 | 41.95 / 54.49 |
| E ordinary + standalone CIE | 71.98 / 104.99 | 49.59 / 73.43 |
| Cyclone DDS | 140.89 / 200.90 | 100.26 / 139.46 |
| Zenoh | 173.34 / 243.23 | 147.28 / 195.07 |

Direct Stage E reached 1.16 and 1.09 times native median at 10 and
50 Hz. Its p95 ratios were 1.65 and 1.23. At 10 Hz, D and E reversed
their p95 ranking between rounds. With only two repetitions, neither
the pooled p95 difference nor its cause is established as repeatable.
The direct reader still relies on publishers staying alive until sample
acquisition. The ordinary mode is the deployment default.

The memory guard reported a minimum of 15,901 MiB available across
the sequential runs. See the [experiment journal](../../../../buffer/JOURNAL.md#stage-e-regression-and-comparisons-after-adoption)
for fixture selection and replay order.
