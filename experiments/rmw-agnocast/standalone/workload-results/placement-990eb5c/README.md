# Cluster callback timing and CPU placement

**Keep the worker default.** The competing executor reduced the median
time from Python publish entry to cluster callback entry in all four pairs.
End-to-end p95 did not consistently improve. CPU time inside clustering
varied substantially with the sampled clock. The earlier large penalty is
not a reliable estimate of direct receive cost.

## Results

[Eight coarse replays](launches.txt) passed live and MCAP checks for 2,280
frames. [Output counts](counts.csv) matched at every timestamp. Minimum
host MemAvailable during launches was 15,030 MiB. See [hashes and flags](build.txt).

[Paired deltas](pairs.csv) use Full minus Base. Negative favors Full.

| Pair | Delivery median / p95 µs | Cluster thread CPU ms | CPU inside cluster call ms | Send to tracker p95 ms | Total p95 ms |
|---|---:|---:|---:|---:|---:|
| Pinned 1 | −6.9 / −29.7 | +67.45 | +66.26 | +1.16 | +0.76 |
| Pinned 2 | −11.2 / −72.2 | +46.13 | +45.83 | −0.73 | −2.19 |
| Free 1 | −16.1 / −0.1 | −12.24 | −23.75 | +1.06 | +1.35 |
| Free 2 | −19.1 / +3.9 | −269.19 | −271.71 | −0.88 | +2.85 |

Extra voluntary switches ranged from 73 to 234 per replay. Main-thread
CPU outside clustering changed by +0.3 to +11.5 ms over 285 frames.
This residual includes conversion and publication. It cannot isolate
middleware overhead or rule out an indirect clock or cache effect.
In Free 2, [the 15 slowest total frames](road_stages.csv) spent 6.48 ms
on average in preparation versus 0.80 ms for Base. Separate p95s do not add.

[Match by frame and point count](matched.csv), then group by the ratio
of post-compute frequency samples. The exploratory [sensitivity check](sensitivity.txt)
also excludes pairs with a CPU change between callback entry and computation
exit. Median differences in clustering thread CPU time per frame follow.

| Candidate sampled frequency | Pinned | Unrestricted |
|---|---:|---:|
| Within 5% | −0.007 ms (402) | +0.010 ms (228) |
| More than 5% lower | +2.289 ms (110) | +2.646 ms (38) |
| More than 5% higher | −2.371 ms (58) | −2.263 ms (123) |

The association remains with fixed placement. Conditioning on a measurement
taken after the work cannot tell whether wakeups affect boost or whether
other machine activity drove the difference. Two pairs per placement do
not support a production affinity recommendation. A controlled clock
comparison would address that remaining uncertainty.

## Design

Follow the [worker competition experiment](../road-wake-990eb5c/README.md).
Reuse the identical installed worker (Base) and unrestricted competing
executor (Full) libraries. Only a copied cluster fixture and replay driver
carry timestamps. No driver or production changes. Use one Docker launch at
a time on the Ryzen 9 8940HX laptop. Both placement policies reverse the
order in their second pair. The pinned pairs bracket the unrestricted pairs.

After discovery, pin the Python adapter main thread to logical CPU 6, the
cluster main thread to 4 and its existing other threads to 5. These are
separate physical cores on one L3. Check thread masks and callback CPUs.
Other processes remain unrestricted. Free runs retain the 32-CPU mask.
Leave AMD P-state EPP and the powersave governor unchanged.

[Per-launch data](runs.csv) use all 285 frames, median and inclusive p95
in ms. [Per-frame samples](samples.csv) contain these intervals.

- Publish measures Python publish call duration. Delivery starts immediately
  before that call and ends at C++ callback entry. This includes publication,
  deserialization, scheduling and dispatch. The two intervals overlap.
- Computation measures the call to cluster_->cluster using the monotonic
  clock. CPU covers the same call on the thread CPU clock. Both exclude
  ROS to PCL conversion and output construction. Response ends at Python
  reception of cluster results and starts with the same publish call.
- View and send-to-tracker use the upstream edge timestamp, as in previous
  qualification. Total includes preparation. These use the fixture's
  original wall-clock timestamps. No subtraction mixes clock domains.
- Main CPU and runnable delay are Linux schedstat deltas in ms. compute_ms
  sums the per-frame CPU intervals. The residual covers all other main
  thread work and differences between accounting methods. cpu_s covers
  the graph cgroup during source replay.

The probe samples scaling_cur_freq for the CPU observed at computation
exit after publishing output. It writes one record per callback. These
operations add work outside the measured cluster call and may perturb
other intervals. A sample is neither an interval average nor a cycle
counter. CPU changes during computation can go undetected if the thread
returns to its original CPU. No claim of frequency causality follows.

## How to repeat

Use the prepared colcon workspace and overlays from the worker competition
experiment. Copy these shell and Python scripts into a new
build/early/generic/placement-990eb5c directory under autoware-buffer-clean.
The copied node comes from the Universe snapshot there. Run from that
checkout root with the Lyrical Docker environment, Agnocast driver 2.4.1
and at least 12 GiB of free disk. Verify CPU IDs and topology first.

```bash
bash build/early/generic/placement-990eb5c/replay.sh
```

The wrapper combines the separately run stages and received a syntax
check. The build uses colcon with Clang 21 Release -O3 and a single job.
Launches are sequential. The driver checks the loaded cluster library,
the launcher checks the mounted RMW, and the road checker verifies recorded
MCAP data and permissible input CRCs. The frame-count check compares
with pinBase1. Equal sensor timestamps can change concatenation order.
