# Cluster clock control on the laptop

**The delivery gain survived the clock intervention.** Across six pinned
pairs the candidate reduced publish-to-callback median and p95 each time.
The full graph showed no consistent gain under normal power management.
Keep the current worker default while evaluating the candidate separately.

## Constrained frequency policy

The [four additional launches](fixed.txt) completed on December 15. All
1,140 frames passed live and MCAP checks. Cloud widths, cluster counts
and tracker counts matched across [all eight runs](counts.csv). Both
CPU policies returned to 1,492,514–5,386,028 kHz. Recomputing the tables
from the raw logs reproduced the host-generated CSVs byte for byte.

The Fixed label denotes a requested 3.2 GHz limit on CPUs 4 and 20.
Only 2 of 1,140 observations fell within 2% of that target. Each run's
median was 2,914.6 MHz. The intervention still improved comparability.
[Same-frame clock readings](matched.csv) were within 5% in 559/570
pairs (98.1%), up from 419/570 (73.5%) under automatic control.

| Full minus Base | Pair 1 | Pair 2 |
|---|---:|---:|
| Publish entry to callback median | −16.0 µs | −18.3 µs |
| Publish entry to callback p95 | −33.4 µs | −15.6 µs |
| Send to tracker p95 | −9.7 µs | +3.6 µs |
| Total p95 including preparation | −0.888 ms | −0.029 ms |
| Graph CPU | −51 ms | −82 ms |
| Cluster main-thread CPU outside clustering | +2.79 ms | +1.15 ms |
| Cluster main-thread voluntary switches | +241 | +240 |

The extra switches persisted without the previous large CPU penalty.
The send-to-tracker p95 differences were under 10 µs in magnitude.
The first total p95 improvement includes input preparation. Aggregate
CPU savings include lower Python process time, particularly in pair 2.
The two clock policies ran in separate blocks. Clock readings follow
the work, and only the cluster core was constrained. These data cannot
identify the cause of the original regression or justify a laptop power
setting for deployment.

## Original frequency policy

Four runs in Full, Base, Base, Full order delivered 1,140 frames. All
four passed MCAP checks and had matching cloud widths, cluster counts
and tracker counts, with 6,211 tracked objects each. Minimum host memory
available during these runs was 14,952 MiB.

| Full minus Base | Pair 1 | Pair 2 |
|---|---:|---:|
| Publish entry to callback median | −15.5 µs | −9.2 µs |
| Publish entry to callback p95 | −50.2 µs | −26.4 µs |
| Total p95 | +0.55 ms | −0.25 ms |
| Graph CPU | +114 ms | +75 ms |
| Cluster main-thread CPU outside the cluster call | +3.70 ms | +3.57 ms |

There were 186 and 204 same-frame pairs with sampled frequencies within
1%. In these subsets delivery p95 improved by 40 and 65 µs, but total
p95 increased by 0.30 and 0.35 ms. Conditioning on a sample taken after
the work does not reproduce a fixed-clock intervention. The delivery
gain alone does not justify changing the production default.

### Across both sessions

[Four pinned pairs](pinned.csv) using automatic frequency control cover the
previous placement experiment and this one. Candidate delivery median
improved in all four by 6.9–15.5 µs, and p95 by 26.4–72.2 µs. Total p95
improved twice and worsened twice. Aggregate graph CPU increased in every
pair by 67–117 ms, about 1% of the approximately 10 CPU seconds per replay.

[Process estimates](process.csv) group surviving threads by the process
leader name. The graph row uses the measured cgroup total. The residual
includes short-lived tasks and different measurement boundaries. The
cluster process, stop filter and tracker each used more CPU in all four
pairs. The stop filter and tracker together accounted for about 13–35 ms
extra per run. A clock control targeting the cluster core alone cannot
resolve these other costs. Python includes the adapter. Summing medians
across rows does not give the median of the graph.

## Method

Reuse the exact RMW and Clang 21 Release cluster binaries from the
[placement study](../placement-990eb5c/README.md). Pin the cluster main
thread to CPU 4, the other cluster threads to 5 and the adapter main
thread to 6. Keep the publisher and worker clock policies unchanged.
Only the core running cluster computation and its SMT sibling (4 and 20)
are targeted by the temporary frequency request.

Auto uses the original 1,492,514–5,386,028 kHz policy with AMD P-state
EPP. Fixed requests both limits at 3,200,000 kHz. A limit request alone
does not demonstrate clock control. [Clock samples](clocks.csv) report
how many observations fall within 2% of 3.2 GHz. The probe reads
scaling_cur_freq after output publication. It cannot observe frequency
throughout a callback. A separate process-only utilization clamp screen
did not hold frequency constant.

[Runs](runs.csv) report ms except for CPU seconds, frequency in MHz and
counts. [Paired results](pairs.csv) subtract Base from Full within each
block. Delivery starts at Python publish entry and ends at C++ callback
entry. Computation covers only the clustering call. Total starts before
edge preparation and ends at tracker reception. The
[frame comparison](frames.csv) uses the median of per-frame differences
for d50 and the difference of p95s on the selected frames for d95.
Within1pct selects frames with matching point counts and frequency
samples within 1% of Base. This is a descriptive subset selected after
the measurement. See the previous report for clock and probe limitations.

## Reproduction

Use the same host topology, stock 2.4.1 driver, Lyrical Docker environment
and prepared placement scratch tree. Copy these scripts to a fresh
build/early/generic/frequency-990eb5c in the colcon checkout. Run from
the root as the normal login user.

```bash
y=build/early/generic/frequency-990eb5c
bash "$y/setup.sh"
bash "$y/block.sh" Auto
```

Once the four Auto runs finish, start the watcher in one terminal.
It waits up to roughly seven minutes for the requested limits.

```bash
bash build/early/generic/frequency-990eb5c/watch.sh
```

In another terminal, review the host-specific script before running it.
It uses sudo for the temporary clock change. Keep the terminal open.
The helper saves the limits and restores them after 240 seconds or
on normal error, interrupt, hangup or termination. Forced termination
can bypass cleanup. Verify both policies after the run.

```bash
bash build/early/generic/frequency-990eb5c/hold-clock.sh
cat /sys/devices/system/cpu/cpufreq/policy{4,20}/scaling_{min,max}_freq
```

After both blocks run the analysis in the scratch directory.

```bash
cd build/early/generic/frequency-990eb5c
python3 clocks.py
python3 counts.py
python3 stages.py
python3 combined.py
python3 cpu.py
```

For a checkout where Auto already completed and the initial watcher
exited, use the following command instead of launching both scripts
separately. It starts the watcher, runs the host helper and regenerates
the tables. It needs a local terminal for sudo. The integrated resume
wrapper has been syntax checked. The rollback logic was tested against
temporary files on success, failure and SIGTERM.

```bash
bash ~/workspace/autoware-buffer-clean/build/early/generic/frequency-990eb5c/resume.sh
```
