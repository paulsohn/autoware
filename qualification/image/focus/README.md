# Pilot 5 reliability replay preparation

Prepared on 2026-12-24 in the Image worktree at b75c3b6. The older Stage 9
and Image runs still use their original driver checks and 60-frame probes.
Use build/image/focus for the new comparison. No host changes are made by
the build or offline checks.

## Rebuild in the existing Image fixture

From the Image repository root, start with an unused build/image/focus.
The parent directory supplies the previous fixture, the C patch, the
allocation observer and the traffic harness. Keep the native4 common
payload source and Lyrical Docker root used by this laptop available.

```bash
bash qualification/image/focus/build
bash qualification/image/focus/probes
bash qualification/image/focus/stage
cd build/image/focus
python3 -B ../../../qualification/image/focus/offline.py
```

Build takes the committed RMW package twice and applies only the saved
Image changes to C. Both builds use Clang 21 and Release -O3 with one
compile job, one CPU and a 4 GiB container limit. The minimum sampled
host MemAvailable across the builds was 12329 MiB. C matched the earlier
combined guest library byte for byte. Native, p5 and C have identical
transport and heap hook hashes. The native client is the refactored client
on the shared transport. This is not the coupled 2.4.1 driver comparison.

The stage script verified both module checksums and the new module's
kernel release. All six arm/probe combinations passed their Lyrical
dynamic link checks without the device. Offline tests checked 105 unique
launches, balanced order, sample counts, bad input rejection, and reproduced
540 historical allocation observations. The preflight refused the old
host module before starting a workload. Live delivery remains unverified
for these rebuilt probes.

## During the reserved quiet window only

Use the prepared driver-b75c3b6-7.0.0-44-generic directory in the Pilot 5
worktree. With all Agnocast applications stopped, verify the checksums
and zero module reference count before replacing the module. The new
agnocast.ko has source ID 87B998E64119975CFE16348. The rollback.ko copy
has A4F95CFDB5923B6F25E2BA4. Both report 2.4.1+rmw.2.

In build/image/focus, with AC connected, display on and swap disabled,
use a fresh result name. The runner refuses a busy or mismatched driver.
It takes the shared qualification lock. Creating results/STOP allows the
active launch to finish and prevents another launch.

```bash
python3 -B run.py results
```

The first 15 launches observe allocations at depth four with the preceding
frame retained. Compare 4 MiB, one page below, 64 bytes either side and
6220800 bytes. Images are mono8 and the last size matches the byte count
of 1080p RGB. Review counts.json for publisher faults by phase, distinct
pages and releases. Check late faults separately. These launches do not
contribute to timing ratios.

Six balanced rounds then compare native, p5 and C. Each runs 4 MiB Image
at 10 and 50 Hz, Path with 64 and 512 poses at 10 Hz, and nominal three-LiDAR
synchronization. Both RMW arms explicitly request the shared Image view.
Path uses its ordinary callback. Report preparation, delivery and total
separately. Each microbenchmark retains frames 0–23 as startup and 24–73
as steady state. The LiDAR control keeps its 24-cloud verifier and existing
two-cloud warmup. Only compare complete matched rounds. Each metric lists
count, median and p95 in microseconds. CPU is whole-launch child CPU seconds.
Require the COMPLETE marker before summarizing the full suite.

## Quiet run, 2026-12-25

Ran `python3 -Bu run.py quiet25` with the patched module. All 105
launches completed. Minimum sampled MemAvailable was 13547 MiB. The
manifest still matched after the run. No receive ENOMEM appeared in the
launch or sweep logs. This comparison uses the patched driver throughout,
so it cannot isolate the cost of either reliability fix.

Recreate quiet25.csv with `python3 report.py quiet25` from this directory
using the full results directory as the argument. quiet25.jsonl retains
the launch summaries. Times are medians of six within-run statistics.
Ratios are medians of six same-round ratios. C beat p5 on Image delivery
median and p95 in every round at both rates. C/p5 median and p95 ratios
were 0.843/0.861 at 10 Hz and 0.818/0.800 at 50 Hz. Neither reached
1.20 times native for delivery. Total latency includes preparation and is
less sensitive to this difference. The 512-pose Path was the largest
remaining delivery gap. All three arms had similar fully synchronized
LiDAR timings. Timeout-driven partial clouds are reported separately.

All 15 allocation runs held four samples after publication and recorded
zero publisher minor faults from frame 24 onward. At 4 MiB the union of
payload pages was 8193 native, 6145 p5 and 11266 C. At 64 bytes below
4 MiB the counts were 5121, 5122 and 5122. These are unique virtual pages,
not RSS. Keep C experimental pending the allocation layout investigation.
