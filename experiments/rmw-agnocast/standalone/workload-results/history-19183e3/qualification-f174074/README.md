# Publisher history performance qualification at f17407482

> Compatibility results only. Use the [integrated host replay](../integrated-6c36e37/README.md) for the deferred history candidate.

This is a paired reliability-candidate comparison against production
63b5ad9. Native Agnocast is an additional reference. See the
[method](method.md) and [preceding deployment soak](../deployment-soak/README.md).
Values are medians of independent run medians and run p95s.
The small number of trials limits tail estimates, especially for the
12 complete synchronized groups per launch.

## Host, stock driver

The 2.4.1 host cannot exercise deferred reclamation. The candidate
warned and took the legacy path. The measurements compare the deployable
userspace changes on this laptop. Neither the full driver combination
nor a deployment-wide latency bound follows from them.

| Fixture | Runs per RMW / native | Production p50 / p95 | Candidate p50 / p95 | Native p50 / p95 |
|---|---:|---:|---:|---:|
| Path 10 Hz, µs | 4 / 2 | 56.70 / 74.96 | 63.88 / 96.22 | 44.53 / 49.98 |
| Path 50 Hz, µs | 6 / 2 | 28.71 / 52.30 | 38.75 / 58.46 | 28.76 / 38.12 |
| Straight crop 50 Hz, µs | 2 / 2 | 357.74 / 439.19 | 353.70 / 454.61 | 276.28 / 438.36 |
| Three LiDAR nominal, ms | 2 / 2 | 2.520 / 9.945 | 2.658 / 10.196 | 3.120 / 11.721 |
| Three LiDAR double, ms | 2 / 2 | 2.680 / 9.538 | 2.759 / 10.604 | 2.626 / 10.470 |

## Isolated guests

The complete candidate returned to zero live pool bytes at each of nine
post-phase checkpoints. Both stock arms retained 128,000 bytes after
the small phase and 67,286,016 after the large phase on every boot.
The paired driver matters for lifecycle stability.

| Guest metric | Production + stock | Candidate + stock | Candidate + patched |
|---|---:|---:|---:|
| Empty publisher create / close p50, µs | 22.12 / 8.69 | 22.20 / 8.54 | 22.23 / 8.60 |
| 8 B publisher create / close p50, µs | 22.65 / 8.80 | 21.44 / 8.39 | 23.25 / 8.93 |
| 256 KiB publisher create / close p50, µs | 25.52 / 10.77 | 24.55 / 9.92 | 24.93 / 9.89 |
| 256 KiB churn CPU per iteration, µs | 186.87 | 178.65 | 49.27 |
| 8 B publish to take p50 / p95, µs | 5.96 / 10.32 | 6.08 / 8.19 | 6.00 / 6.47 |
| 512 KiB publish to take p50 / p95, µs | 30.18 / 35.91 | 32.72 / 38.61 | 31.81 / 36.09 |

The churn CPU saving includes allocation and publication as well as
destruction. Reuse is possible only after history is released. The
512 KiB single-outstanding exchange corresponds to 16.33 versus 15.38
GiB/s for production and the complete candidate, using the median of
run mean exchange durations. That is payload divided by timed exchange
time, not a network throughput measurement.

The driver-only comparison used the same candidate transport library.
One-reader local delivery was 2.029 µs on both modules. Four readers were
5.656 µs on both. Paced cross-process p95 moved from 22.40 to 25.50 µs
with one reader and from 31.91 to 30.83 µs with four. These four blocks
do not establish a uniform driver speedup. See [raw guest data](driver-data).

## Road replay and interpretation

| Grid | Arm | View / copy p50 ms | Start to tracker p50 / p95 ms | CPU s |
|---|---|---:|---:|---:|
| Fine | Production | 2.586 / 2.694 | 56.76 / 82.91 | 18.58 |
| Fine | Candidate | 2.548 / 2.660 | 56.63 / 78.98 | 18.12 |
| Fine | Native | 2.292 / 2.399 | 58.57 / 86.16 | 20.20 |
| Coarse | Production | 2.884 / 3.001 | 25.91 / 33.72 | 9.86 |
| Coarse | Candidate | 2.885 / 2.985 | 26.71 / 35.92 | 9.94 |
| Coarse | Native | 2.495 / 2.608 | 27.56 / 36.41 | 11.54 |

[All 12 completed runs](road.csv) delivered, recorded and tracked 285
groups each. Fine candidate used attempts 1 and 3. Cloud widths and
tracked counts agreed at every aligned stamp within each grid.
At coarse group 174, production run 1 yielded 16 detections instead
of 17, with 85,436 points and 17 tracked objects in every run.
The different column compares each run with the first production run.

**One of 13 road attempts failed.** At candidate fine group 160 the
verifier rejected a duplicate timestamp. The [source log](source.csv)
shows up to 229 ms in preparation before publish and two publication
starts just 0.384 ms apart. The [MCAP reconstruction](mixed.txt)
matched both payloads byte for byte. The top and right clouds from
160 were paired with left 161, and vice versa. All six cropped inputs
were present exactly once. The naive matcher chooses by arrival time
among collectors missing that topic. This is a mixed-frame failure,
not evidence of duplicated transport bytes. The source stall remains
unexplained. Test timestamp-based grouping under controlled bursts
before relying on the graph for frame identity. Keep this failure
visible even though the unchanged replay passed.

## Decision

The complete guest combination addresses the retention problem with
similar steady-state medians. On stock, both road grids and the
three-LiDAR runs were within the 1.2× native milestone for median and
p95. Straight crop median was 1.28× native. Synchronization CPU rose
from 1.36 to 1.56 s nominal and from 1.34 to 1.64 s double, driven by
one higher candidate observation in each pair. Inspect [sync.csv](sync.csv).

The candidate's unpinned Path median exceeded production in five of
six 50 Hz pairs. CPU was 0.152 versus 0.149 s. With reader and writer
affinity fixed, median / p95 became 39.19 / 80.31 µs versus production
37.92 / 76.25 µs across four pairs. The gap narrowed mainly because
production slowed. Pinning worsened tails and is not a recommended
fix. The candidate median remained higher in all four pinned pairs.
See [per-run data](host.csv). The stock driver never started the
history worker. A direct cost attribution to deferred cleanup would
therefore be unwarranted. Keep the reliability candidate for further
qualification. Do not claim universal latency parity or full patched
driver qualification on Universe.
