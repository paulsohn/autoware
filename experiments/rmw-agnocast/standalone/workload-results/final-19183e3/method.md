# How to reproduce the laptop run

Reference source is standalone `19183e39f60d594ddc4e6a6b1b6426d9595ef52b`.
Experiment `a1714e594` has the same rmw_agnocast package tree,
`68e649449ac9ca9c1ea475cf4061cd854593e555`. This run reused the
[qualified Release library](../review-990eb5c/README.md) after comparing
its source and installed bytes. See [hashes](artifacts.sha256).
Use the native 2.4.1 module and hook, Clang 21, Release -O3, sequential
colcon builds and the preprovisioned Lyrical Docker environment. All
measurements here were on one laptop. Keep the benchmark alone on the
machine. The timing graphs have private IPC and loopback network namespaces,
a 1,900 MiB cgroup memory cap and no container swap. The builds use a
3,600 MiB cap. No CPU frequency changes were made for these runs.

## Workspace

These scripts extend the [earlier suite](../four-stack-990eb5c/README.md)
and require its cached overlays, launcher scripts and input dataset.
They are not a clean installation recipe. Use autoware-buffer-clean
at a39a35878 with build/early/generic containing full-990eb5c,
review-990eb5c, qualify-990eb5c, select-wait, broad-629a9d6,
compareB and the existing probe fixtures. Start with a fresh output
directory. Do not mix old .ok files, CSVs or recordings into a new trial.

From that checkout, with the evidence directory available in the
neighboring experiment worktree, the equivalent serial commands are below.
The individual stages were exercised here. The replay commands incorporate
the two corrected payload harness checks described below.

```bash
cd ~/workspace/autoware-buffer-clean
src=../autoware-rmw-transport/experiments/rmw-agnocast/standalone/workload-results/final-19183e3
g=build/early/generic
u=$g/final-19183e3
mkdir -m775 "$u"
mkdir -m775 "$u"/{paths,crop,sync,pressure,preloan}
cp "$g/review-990eb5c/fixed.so" "$u/"
cp -r "$src/scripts/." "$u/"
python3 "$u/prepare.py"
bash "$u/plain.sh"
bash "$u/check.sh" >"$u/check.log" 2>&1
bash "$u/extra.sh" >"$u/extra.log" 2>&1
bash "$u/run.sh" >"$u/progress.log" 2>&1
bash "$u/after.sh" >"$u/after.log" 2>&1
bash "$u/repeat-fine.sh" >"$u/repeat-fine.log" 2>&1
bash "$u/native-image.sh"
cd "$u"
python3 summarize.py small sync road >signatures.txt
python3 analyze.py images sweep compare
python3 audit.py
python3 finalize.py
python3 refresh.py
```

The standalone CIE benchmark shim bounds the executor's thread
announcements to KeepLast(16). Sample topics use KeepLast(4) in the
payload probe. The network arms use ROS allocator fallback and no
publisher loans. Native uses bundled CIE, and the RMW uses standalone
CIE. The original Path comparison kept single-threaded network readers.
The added sweep uses standalone CIE on all three ROS implementations.
The two Path fixtures use different binaries and startup paths.
Their latency samples should stay separate.

## Scoring

Use per-launch inclusive percentiles, then give each launch statistic
equal weight by taking its median. Exclude the first ten of 60 frames
from the small graph and payload distributions. Keep all 285 road frames.
Three-LiDAR latency covers complete three-sensor groups. Partial groups
wait on missing inputs by design. Small sample sizes make p99 exploratory.
The payload sweep compares processes using the same host monotonic clock.
Time delivery from immediately before publication to callback entry.
Preparation starts before borrowing and filling. Total also includes
preparation. Verification and retained-sample checks follow the callback
timestamp. A three-hop trial republishes the scalar at two intermediate
processes and times it directly across all three hops. CPU seconds in
the sweep include startup and teardown of every child in a launch.

The comparison tables use (network − RMW) / (network − native) for
retained savings only when the denominator is positive. Near zero this
ratio is unstable. Use absolute differences for those cases.
The road table's view column means first readable data, including CPU
materialization on ordinary readers. Copy means completion of a separate
private copy. The tracker column begins at send. Total begins at input
preparation. Native hands off downstream to Cyclone DDS. Graph CPU time
covers the replay interval. The separate CPU arm uses the same RMW,
edge and Universe binaries without requesting Agnocast Buffer views.
The fixture still has application adaptations. The synchronizer logs
establish whether it read views or copies.

## Harness corrections

- The new payload build needed the agnocast_buffer CMake config path
  and its exported interface target for the Image probe.
- The first native Image reader exited with SIGSEGV at all six sizes.
  It attempted a virtual Buffer size query and an implementation downcast
  on a foreign publisher's Buffer. Those operations can depend on
  process-local virtual tables. We did not capture a faulting instruction.
  The corrected reader accesses known CPU vector storage like the native
  road adapter, avoiding both operations. Only the native Image target
  was rebuilt for the repeat. Its runs are a separate timing block.
  This does not qualify arbitrary cross-process Buffer implementations.
- The initial RMW view verifier incorrectly required a matching payload
  address after warm-up even for 16 MiB. The publisher's speculative
  reservation budget is 8 MiB. The corrected assertion requires different
  addresses on the first frame and on every 16 MiB transfer. It requires
  equal addresses for the remaining fixed-size transfers within budget.
  The corrected first round was run separately. The second round already
  used the corrected rule. Failed attempts are preserved in failures.txt.
