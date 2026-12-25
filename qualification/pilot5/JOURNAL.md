# Pilot 5 verification journal

## 2026-12-23 — Reference and design

Branch `rewrite/pilot5` starts at `v0.1.0-pilot.4`. The release added
documentation to the evaluated implementation `30b1aa2`. Reused its built
Lyrical workspace and CTest binaries for the reference. A private copy
of the matched Pilot 4 guest booted Linux 7.0.0-44-generic with four
vCPUs, 3 GiB, loopback networking and the released 2.4.1 hook. The host
driver was left untouched. This run measured correctness only.

The [inventory](contracts) is frozen independently from the candidate's
CTest registration. In a dedicated guest with the workspace mounted at
its build path and the matching driver already loaded, run from the
workspace root. Use the source ID recorded when building your module.

```bash
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export EXPECTED_DRIVER_ID=A4F95CFDB5923B6F25E2BA4
export AGNOCAST_HOOK=/libagnocast_heaphook.so
export ROS_DOMAIN_ID=173
bash qualification/pilot5/check
```

The diagnostic reported ready, hook registered, deferred history enabled
and the selected RMW. All 31 named contracts passed without skips. The
guest exited cleanly. The wrapper also fails on missing cases, duplicate
names, failed cases and tests that CTest reports as skipped. Gateway and
endurance tests remain separate. See [the plan](../../PILOT5.md).

## Initialization options control

Added a direct check linked to the selected RMW. Built the unchanged
Pilot 4 implementation with the new probe using Clang 21, Release, one
colcon job and testing enabled against the frozen Lyrical overlay.
The [driverless command](../../src/rmw_agnocast/test/README.md#tests-without-a-driver)
passed without preload or device access. All three copy allocation
positions were exercised. This establishes a preservation test, not a
reproduction of a Pilot 4 defect.

## Stage 2 started — Initialization options

Moved init, copy and finalization to `src/rmw_agnocast/src/init_options.cpp`.
Build a private options value with the caller's allocator. Publish it only
on success. After discovery is owned, error paths use the same field cleanup
as finalization without temporarily labeling an incomplete handle valid.
Preserve the original discovery error precedence when both cleanups fail.

With the Lyrical underlay and the frozen Pilot 4 dependency install sourced,
use a private workspace at /ws. Keep the same Release compiler and flags.

```bash
export CC=clang-21
export CXX=clang++-21
export CMAKE_BUILD_PARALLEL_LEVEL=1
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
colcon build --paths src/rmw_agnocast --executor sequential --cmake-args -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_POLICY_VERSION_MINIMUM=3.5
ctest --test-dir build/rmw_agnocast -L driverless --no-tests=error -V
```

The direct test passed again. Repeating the guest procedure above passed
32/32 including every reference scenario. The built and installed libraries
had matching ELF build IDs and identical .text sections. The 97 exported
rmw_ names were unchanged. This checks symbol presence only. The rest of
stage 2 begins with context startup rollback, including failure to acquire
a configured gateway, and controlled shutdown of blocked wait sets.

## Stage 2 control — Context lifecycle

Repeated the Release build and guest check above before replacing the
lifecycle code. All 33 tests passed. The new context_lifecycle scenario
uses a missing configuration to exercise optional gateway startup failure.
It checks descriptor balance, retries the same handle, rejects premature
finalization and observes two registered waits under the context and signal
locks before shutdown. The runner timeout bounds a missed wakeup. Each
probe repeats the sequence twice. The retirement tests separately cover
finalization from inside a notification.

## Stage 2 — Context ownership and shutdown

The lifecycle implementation resolves the process domain and probes history
support before copying options. The context and the allocator-owned copy
roll back independently until the final handle assignment. Constructor
exceptions now return RMW errors. A GatewayMembership owns the stop event,
monitor thread and lease. Recovery receives just the lease reference and
stop descriptor. Destruction joins before accessing the replaceable lease.
Finalization checks shutdown under the context lock and releases it before
draining workers. The wait algorithm and acquisition paths are unchanged.

The Release build and two fresh guest checks passed 33/33 each. The
exported rmw_ symbol names still match Pilot 4. The check now requires
the two new tests in addition to the frozen 31. In an isolated guest with
the gateway installed and the same environment, also run

```bash
RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD="$AGNOCAST_HOOK" python3 qualification/pilot5/gateway_lifecycle.py
```

Both Pilot 4 and the candidate recovered the automatic Cyclone DDS export
on the first retry after SIGTERM, shared the replacement with a second
context and exited after finalization. This checks lease lifetime only.
No traffic was sent. Failure to create the monitor thread remains a fault
injection case for stage 8.

## Stage 3 control — Bounded reader admission

With the test runner setting RMW_AGNOCAST_TRANSIENT_HISTORY_LIMIT to 2,
queue_expiry fills a transient KEEP_ALL reader from a KEEP_LAST writer.
It changes only the oldest local header under the context lock to simulate
expiry. The third arrival must replace the expired entry without reporting
loss. Typed takes must return 2 then 3 and then an empty queue. This isolates
front expiry from scheduler timing. It makes no assertion about expired
entries behind a live front.

The same probe passed in a fresh guest with the Pilot 4 install selected
and in the candidate suite (34/34, followed by automatic gateway recovery).
For the reference use the same private layout as Pilot 4 and run from the
frozen overlay with AGNOCAST_HOOK exported.

```bash
python3 run.py /ws/queue_check queue_expiry /ws/install/rmw_agnocast/lib
```

No admission or loan path has changed yet.

## Quiet baseline preparation

The six-round Pilot 4 attribution campaign run-20261222-020456 includes
untraced RMW traffic. The installed RMW hash matches the frozen install.
The host recorded 127124 swap-ins and 11227 swap-outs in pages. Its callback
arrival timestamps cannot supply the completed private copy comparison.
Keep it for diagnostics. Before rewriting sample handling collect the
missing measurements in a quiet window.

Use the experiment repository at b763134de64b33019eb978c07eb82ec4496263a5,
under experiments/rmw-agnocast. Copy its frozen attribution workspace
install and hook into a separate ws directory as install and
libagnocast_heaphook.so. The Pilot 4 installed librmw_agnocast.so SHA256 is
6ac50d271908d49fa2d49a6abc2cd70af7eb3b24e90d265f5c4471569f8ff05e.
Use composition/probe as ws/src/probe with probe.cpp from
pilot4/common/composition. Build only that package with the same colcon
settings as stage 2, C++20 and ENABLE_AGNOCAST unset. Copy
pilot4/bench/compose.py and [baseline.py](baseline.py) to ws, and
attribution/watch.py and [run-baseline](run-baseline) beside ws.
Set LYRICAL_ROOT and LYRICAL_IMAGE for the local Docker environment.
Freeze once before the rehearsal and reuse the same manifest.

```bash
find ws/install -type f -print0 | sort -z | xargs -0 sha256sum >inputs.sha256
sha256sum ws/{baseline.py,compose.py,libagnocast_heaphook.so} watch.py run-baseline >>inputs.sha256
bash run-baseline --check
```

The local prepared directory is build/pilot5/timing. From this repository
use the local wrapper below once the host is quiet and on AC with display on.

```bash
bash build/pilot5/timing/host --run
```

Clang 21 Release (-O3) built the probe. The loader and host checks passed.
In the isolated guest with /logs writable and the frozen workspace at /ws,
RMW_IMPLEMENTATION=rmw_agnocast python3 /ws/baseline.py --smoke passed
eight six-frame scenarios. These are functional results only.

The full capture uses standalone CIE with 1 MiB clouds at 10 and 50 Hz,
six alternating rounds of four cases. Plain CPU delivery, a shared reader
view and publisher loan plus shared view use separate processes. IPC is
the composable control. Each graph verifies 60 frames and excludes the
first ten from timing. Both delays start immediately before publication.
Ready means the consumer can read the bytes. Copy means the explicit
private vector copy has finished. CPU seconds include process startup,
loader and verification. Retain rounds.csv, raw frames, process maps and
host log in the timestamped directory. Check swap activity and competing
workloads before accepting a COMPLETE run. A paired comparison still
needs both builds after the rewrite.

## 2026-12-23 — Frozen Pilot 4 cloud reference

Ran the prepared host command above on Linux with the matched Pilot 4
module, source ID A4F95CFDB5923B6F25E2BA4. Both manifest checks passed.
Raw frames, topology, CPU model, kernel, image, loaded library hashes and
host samples remain in build/pilot5/timing/rounds-20261223-005826.
All 48 graphs delivered 60/60 frames (2,880 total). Host monitoring covered
220 seconds with at least 9,376 MiB available, no swap traffic, AC online,
screen on and no detected suspend.

Recheck with python3 qualification/pilot5/report_baseline.py followed by
the raw directory. Each latency column is the median across six per-graph
quantiles in microseconds. CPU seconds include the loader and teardown.

| Hz | Mode | Ready p50 | Ready p95 | Copy p50 | Copy p95 | CPU s |
|---|---|---|---|---|---|---|
| 10 | plain | 195.25 | 307.03 | 235.34 | 389.88 | 0.54 |
| 10 | view | 135.68 | 187.45 | 178.39 | 259.98 | 0.53 |
| 10 | loan | 79.90 | 117.35 | 124.40 | 186.86 | 0.53 |
| 10 | ipc | 50.40 | 69.06 | 94.44 | 146.45 | 0.43 |
| 50 | plain | 142.62 | 218.71 | 172.19 | 256.62 | 0.51 |
| 50 | view | 104.05 | 164.60 | 140.29 | 208.11 | 0.51 |
| 50 | loan | 45.92 | 71.66 | 78.40 | 122.34 | 0.50 |
| 50 | ipc | 42.75 | 54.60 | 82.19 | 121.02 | 0.41 |

At 50 Hz the loan plus shared view had similar completed-copy times to
composition. At 10 Hz the gap remained visible at both observation points.
This is a reference for the rewrite. It does not establish candidate performance.

## Stage 3 correction — Different publisher lifespans

Two publishers share a two-slot reader. The first sample stays live, the
second expires after 500 ms, then the first publisher sends again. Pilot 4
only discarded expired entries from the front. KEEP_ALL refused the third
arrival and signalled loss. KEEP_LAST evicted the first live sample.
Reproduced both with internal observations and again using only public
callbacks and takes. The released transport delivers the inputs correctly.
The correction belongs to the RMW reader queue.

Run the same guest procedure with queue_expiry, queue_all, queue_last and
queue_loans through run.py. The final probe uses real lifespans for both
expiry orders and replaces the earlier header mutation. Both builds passed
front expiry and out-of-order loan return with a foreign reader rejection.
Only the corrected build passed the two mixed cases. The full guest check
passed 37/37 plus gateway recovery.

Remember the earliest possible expiry. Only scan a full queue when that
time has arrived. Stable compaction retains the order of live samples.
A take can leave a stale lower bound and cause an extra scan. With no
finite lifespan there is no scan. The worst case is linear in the bounded
queue size under the context lock. This preserves the existing overflow
policies when all entries are live.

## Stage 3 — Reader sample ownership

SampleQueue owns the pending deque, reception sequence, expiry hint and
outstanding return table. A reader stops its transport worker before
destruction. Member order then releases the queue before registrations.
The context lock spans selection through conversion and commit. A failed
conversion leaves the sample queued. A failed loan insertion does not
publish the pointer or metadata. A duplicate outstanding pointer fails
explicitly. RPC extracts the loan before unlocking to decode the envelope.
The queue adds no worker or lock. Retained views still pin registrations
independently of reader lifetime.

The Release build, all 37 guest contracts and automatic gateway lifecycle
passed. No fault injection for map allocation or duplicate pointers was
performed. Both remain separate from the tested foreign-reader rejection.

## Stage 3 — Conversion and delivery

Message conversion and fixed-field copy plans now live in message_codec.
Publication and take entry points have their own files. A loaned take
passes through the same queue commit as a successful copy and bypasses
conversion. The subscription handle records loan eligibility at creation.
Retired Buffer backends are still released after the context lock.
No type-specific path was added. The Release build and guest checks passed
37/37 and automatic gateway recovery.

## Stage 3 — Publisher loan ownership

Writer now owns its loan mutex, fixed and staged loan maps and reservation
accounting privately. The C functions validate handles and delegate. A
fixed loan closes the transport allocation scope on the completing thread.
A staged loan leaves the table before conversion. Its capacity remains
charged while a backend can reenter application code. Completion destroys
the local message before locking to release the charge.

The Release build passed all 37 contracts plus automatic gateway recovery.
This includes cross-thread handoff, loan cancellation, Buffer fallback,
retained views and pressure. The 97 exported rmw_ names match Pilot 4.
The migration has not changed the driver, hook, native transport, native
client, rcl or rclcpp. No performance claim follows from the guest checks.

## Stage 3 timing checkpoint prepared

Compare e09194f to the frozen reference before changing waiter scheduling.
This separates the cost of the ownership and conversion changes from any
later wakeup effects. Keep the original baseline directory unchanged.
Make a second copy of the prepared timing workspace with the current
baseline.py and run-baseline. Place only the candidate librmw_agnocast.so
in ws/candidate and include it in inputs.sha256. The local prepared copy
uses SHA256 07ff52c1a179931c8c2013d28e1f93ffb45c0ed7c29fba6506aa72b7cfce1be9.
The runner detects the second library, alternates the first arm by round
and checks the selected library path and hash in both endpoint maps.
Both sides of each graph use the same build.

The paired guest smoke test passed all 16 six-frame graphs. The host
preflight passed without opening the device. The report reproduced the
original baseline and a synthetic check distinguished the median of
paired ratios from a ratio of medians. No host comparison has run yet.

```bash
bash build/pilot5/paired/host --run
```

Pass the printed output directory to qualification/pilot5/report_baseline.py
with Python 3. Retain the raw rounds whether the timing goal is met or missed.

## 2026-12-23 — Stage 3 paired host result

Ran the preceding command with harness 33efe0d and candidate e09194f
against Pilot 4. Raw directory build/pilot5/paired/rounds-20261223-011226
contains the library maps, timing traces and host logs. The [round summaries](stage3-rounds.csv)
retain the two arms separately. The first round ran Pilot 4 first and
subsequent rounds alternated the first arm and reversed case order.
All 96 graphs passed delivery checks (5,760 frames including warmup).
Both arms ran standalone CIE with the same 1 MiB clouds. The monitor
recorded 430 seconds, at least 9,356 MiB available, zero swap traffic,
AC and display on, matching driver and no detected suspend.

Each column is the median of six candidate/reference ratios for the same
round, mode and frequency. CPU covers the whole graph including startup.
| Hz | Mode | Ready p50 | Ready p95 | Copy p50 | Copy p95 | CPU s |
|---|---|---|---|---|---|---|
| 10 | plain | 1.038 | 0.991 | 1.008 | 0.985 | 0.985 |
| 10 | view | 0.975 | 1.018 | 0.984 | 0.918 | 1.009 |
| 10 | loan | 1.075 | 1.064 | 1.018 | 1.040 | 1.008 |
| 10 | ipc | 0.976 | 0.947 | 1.025 | 0.897 | 1.008 |
| 50 | plain | 0.981 | 1.042 | 0.996 | 1.025 | 1.002 |
| 50 | view | 0.994 | 1.146 | 1.048 | 1.073 | 1.019 |
| 50 | loan | 0.974 | 1.091 | 0.938 | 0.983 | 0.997 |
| 50 | ipc | 1.110 | 0.971 | 1.069 | 1.012 | 1.008 |

The 1.05 target was missed on 5 of 24 interprocess latency comparisons.
Plain delivery passed at both rates. At 10 Hz the loan plus view missed
ready median and p95 by comparison with Pilot 4 (+5.98 and +7.69 µs
paired median differences). The p95 ratio exceeded 1.05 in all three
reference-first pairs and none of the candidate-first pairs. Case order
also reversed, so this cannot isolate a launch order effect.

At 50 Hz the loan ready p95 difference was +6.40 µs. The shared view
without a publisher loan deserves the first repeat. Its ready p95 ratios
were 0.755, 1.029, 1.340, 1.246, 1.148 and 1.144. Both orders contributed
to the four misses. Its paired p95 differences were +24.15 µs ready
and +16.64 µs copied. Computing per-graph inclusive p95 from the 50
post-warmup frames using reader begin_ns minus source ready_ns gives
+24.02 µs at callback entry. Reader ready_ns minus reader begin_ns gives
+0.03 µs. These quantiles are not additive. The difference is already
visible before application access. Publishing, scheduling, take and
conversion remain possible causes.

The 50 Hz IPC control missed both medians, with ready ratios ranging
from 0.677 to 1.400. This shows variability even when bypassing the RMW
payload path. Preserve the candidate and repeat the 50 Hz shared-view
case in isolation with counterbalanced order before attributing the
difference to the rewrite or changing wait behavior.

## Stage 3 repeat — 50 Hz shared view

The earlier 1.146× ready p95 did not reproduce in isolation. Keep the
Stage 3 implementation for Stage 4. Retain both results for the later
mixed-workload comparison. The repeat does not establish equivalence or
explain the original miss.

Copied the verified paired setup to build/pilot5/view50. Kept the frozen
binaries, probe, CIE, 1 MiB payload and 60 frames per graph. In baseline.py
set cases to [('view', 50)] and the full block count to 24. In run-baseline
require 25 CSV lines per arm. Update just these two hashes in inputs.sha256.
Ran bash build/pilot5/view50/host --run. The [round summaries](stage3-view50.csv)
come from rounds-20261223-012136. Reference ran first in even numbered
rounds starting at zero. All 2,880 frames arrived in order. Recomputed
each quantile from the final 50 frames per graph and confirmed every
reader used the Agnocast backend. Host checks covered 105 seconds with
9,352 MiB minimum available and zero swap traffic.

| Metric | Median paired ratio | Median paired difference | Pilot 4 first | Pilot 5 first | Pairs over 1.05 |
|---|---:|---:|---:|---:|---:|
| Ready p50 | 0.997 | −0.37 µs | 0.965 | 1.040 | 10/24 |
| Ready p95 | 0.983 | −2.67 µs | 0.907 | 1.059 | 10/24 |
| Copy p50 | 0.975 | −3.41 µs | 0.947 | 1.027 | 8/24 |
| Copy p95 | 0.974 | −5.32 µs | 0.887 | 1.008 | 7/24 |
| CPU per graph | 1.003 | +0.0016 s | 1.015 | 0.998 | 6/24 |

The launch order columns are medians of 12 paired ratios each. As a
sensitivity check, take the geometric mean of each consecutive pair of
ratios with opposite orders. The median across those 12 blocks is 0.979
for ready p95 and 0.973 for copy p95. Resampling 12 pairs with replacement
within each launch order 10,000 times gives a descriptive 95% percentile
interval of 0.915–1.061 for median ready p95. It crosses 1.05. Adjacent
runs may be correlated and the order split alone cannot establish causation.

## Stage 4 control — Independent acquisition

The admission probes block the first subscription callback on a promise,
publish a second sample and require it to become ready before releasing
the callback. A second wait set watches an idle and an active ordinary
reader. This excludes the single-reader opportunistic acquisition path.
The active slot must survive and the idle one must be cleared. Both
callbacks must finish in order. The default mutually exclusive group
keeps that constraint under two executor workers as well.

The same admission_check executable passed admission_single,
admission_multi and admission_events against the frozen Pilot 4 install
via run.py in the guest. The Stage 3 Release control passed 40/40
contracts and automatic gateway recovery.

## Stage 4 — Admission, waiting and notification

Moved wait argument inspection and filtering to wait.cpp. WaitRegistry
owns registration lifetimes and targeted notifications. Register under
the context lock, never reacquire it under the registry lock, and
unregister before modifying the borrowed arrays. Direct readers retain
the poll signal until wait-set destruction. Graph changes, missed
deadlines and lost samples share Event::dispatch after committing state.
Retained independent workers and the opportunistic path. A single inline
receiver would leave the second sample unclaimed during a blocked callback.

The Release guest passed all 40 required scenarios, automatic gateway
replacement and finalization. The host used the Stage 3 protocol with
candidate SHA256 a2aa3577a2c3df72b220f7c811fc781c7b936989f37d84fd7673c8724389dda6.
Each arm ran 60 frames, dropping ten warmups for latency. Checked all 60
sequence numbers on both ends, the backend, loaded hashes and actual
rate. Recomputed callback entry, ready and copy quantiles from the raw
timestamps. Every host run retained power, display and driver identity
with zero swap traffic. All tables use median paired ratios. CPU includes
startup. Each CSV uses reference first on even rounds starting at zero.

[Initial sweep](stage4-rounds.csv), rounds-20261223-013457, took 430 s
with 10,642 MiB minimum available. IPC is the intra-process control.

| Hz | Mode | Ready p50 | Ready p95 | Copy p50 | Copy p95 | CPU |
|---|---|---:|---:|---:|---:|---:|
| 10 | plain | 1.038 | 0.991 | 1.071 | 0.972 | 1.046 |
| 10 | view | 1.027 | 1.034 | 1.025 | 1.061 | 0.989 |
| 10 | loan | 1.139 | 1.137 | 1.126 | 1.210 | 1.006 |
| 10 | ipc | 0.957 | 1.124 | 0.959 | 1.094 | 1.007 |
| 50 | plain | 0.971 | 1.044 | 0.964 | 1.052 | 1.000 |
| 50 | view | 0.972 | 0.910 | 0.979 | 0.915 | 1.025 |
| 50 | loan | 1.064 | 0.939 | 1.093 | 0.939 | 1.003 |
| 50 | ipc | 0.873 | 0.952 | 0.923 | 0.985 | 0.992 |

[Repeat](stage4-repeat.csv), rounds-20261223-014223, took 604 s
with 10,723 MiB minimum available. Repeated every interprocess case with
a latency miss. Follow the Stage 3 repeat recipe with 12 blocks, the
following case order and 61 CSV lines per arm.

| Hz | Mode | Ready p50 | Ready p95 | Copy p50 | Copy p95 | CPU |
|---|---|---:|---:|---:|---:|---:|
| 10 | loan | 0.997 | 0.995 | 1.006 | 1.084 | 1.020 |
| 50 | plain | 0.992 | 1.043 | 0.987 | 1.049 | 1.006 |
| 10 | view | 0.987 | 0.915 | 0.992 | 0.918 | 1.008 |
| 50 | loan | 1.073 | 1.117 | 1.042 | 1.052 | 0.995 |
| 10 | plain | 1.040 | 0.969 | 1.016 | 0.950 | 0.998 |

[Loan-only run](stage4-loans.csv), rounds-20261223-015246, took 438 s
with 10,836 MiB minimum available. Used 24 blocks with loan at 10 then
50 Hz and 49 CSV lines per arm. The last two rows include the first six
pairs and twelve repeats, so all 18,720 delivered frames across the
three experiments contribute to the record.

| Pairs | Hz | Ready p50 | Ready p95 | Copy p50 | Copy p95 | CPU |
|---|---|---:|---:|---:|---:|---:|
| 24 | 10 | 1.014 | 0.973 | 0.964 | 0.950 | 1.013 |
| 24 | 50 | 1.001 | 1.070 | 1.020 | 0.994 | 1.002 |
| 42 | 10 | 1.021 | 1.006 | 0.998 | 1.031 | 1.014 |
| 42 | 50 | 1.014 | 1.078 | 1.020 | 1.004 | 1.001 |

The original 10 Hz copy p95 miss reversed on the isolated test. At 50 Hz
ready p95 missed in 22/42 pairs. The focused 24 pairs differed by +4.83 µs
at ready and +4.93 µs at callback entry. The pooled ratio was 0.986 with
Pilot 4 first and 1.105 with Pilot 5 first. Pairing opposite orders as
in Stage 3 gives 1.047. Resampling 21 observations per order 10,000 times
(seed 20261223) gives a descriptive 95% interval of 0.951–1.169. This
leaves uncertainty about a small regression. Keep this metric in Stage 9.

[Direct comparison](stage4-direct.csv), rounds-20261223-020025, used
Stage 3 (07ff52c1a179931c8c2013d28e1f93ffb45c0ed7c29fba6506aa72b7cfce1be9)
as reference. Updated its manifest entry and ran 24 pairs of 50 Hz
loans, 25 CSV lines per arm. All 2,880 frames arrived in 106 s with
10,880 MiB minimum available. Ready and copy p95 ratios were 1.001
and 1.030. Ready and copy medians were 1.068 and 1.075 (+3.03 and
+5.65 µs), with ratios 0.930 and 0.968 when Stage 3 ran first, 1.147
and 1.088 in reverse order. CPU was 1.008. The ready tail did not
reproduce against Stage 3 and neither median consistently regressed
against Pilot 4. Accept Stage 4 for continued development. Revisit both
medians and the ready tail in qualification. This is not a claim of
equivalence within 5%.

## Stages 5 and 6 controls

Built the three new scenarios before changing graph, QoS or service
implementation. In the reference guest with the Pilot 4 library first
on LD_LIBRARY_PATH, ran unsupported_check directly and passed churn_check
and service_check through run.py with graph_churn and late_reply.
All three passed, as did 43/43 on the Stage 4 build with the same probes.
Cancellation here removes rclcpp pending state. It cannot recall an
already delivered request or stop the server executing it.

## Stage 5 — Graph registry and QoS

Moved directory watches, cache refresh, live service checks and lease
ownership into graph_registry.cpp. A noncopyable Lease lends its
descriptor to the service heartbeat. Graph queries hold an immutable
snapshot while allocating user outputs. The cache mutex is already
released at that point. Kept the targeted endpoint index for graph
events to avoid rebuilding the whole graph on every notification.

qos.cpp owns default resolution, validation and compatibility checks.
Events use the same reliability, durability and deadline comparisons.
The public query reports every mismatch. Events retain one policy,
with deadline taking precedence over durability and reliability.
Kept the locked file format and recovery rules. A central graph daemon
would require a new deployment and recovery contract.

The graph5 Release guest passed 43/43 contracts and automatic gateway
replacement. This includes graph_churn, topic_domain, lease (stop, resume
and process death), topics, best_available, deadline and queue_expiry.

## Stage 6 — RPC ownership and API inventory

Private request and reply routes now have unique owners with the
node-aware public retirement calls as deleters. Declaration order
stops the heartbeat before retiring the reader, writers and lease.
A response cache miss builds the writer before insertion. A failed
allocation unwinds without a placeholder. Kept per-client routes and
serialized lookup through send. A shared reply topic would also send
unrelated traffic to each client and require new filtering guarantees.

The rpc6 guest passed 43/43 and automatic gateway replacement. Checked
concurrent_clients, late_reply, lease and the driverless unsupported
diagnostics. Compared sorted names from nm -D --defined-only filtered
to rmw_ symbols on the Pilot 4 library, installed candidate and Lyrical
librmw_implementation.so. All three export the same 97 names. This
checks symbol coverage only. The five unconditional stubs remain in
unsupported.cpp. Reviewed conditional limits separately in the tutorial.
The context still rejects incompatible process domains and enforced
security. No new network runtime appeared in the shared library's
direct dependencies.

## Stage 7 — Optional gateway

Reviewed local startup and lease recovery in gateway_start.cpp, supervisor
ownership and route locks in gateway.py, and endpoint reconciliation in
gateway_discovery.py. Kept process separation. The local node selects
rmw_agnocast and only the network worker needs the requested network
RMW. Embedding that worker would mix two middleware selections and hook
environments in one process. Static routes remain useful for remapping
and predictable recording. Discovery requires compatible peers and
reconciles route withdrawals, so allow time for convergence.

Build rmw_agnocast_gateway with BUILD_TESTING=ON in the same Release
workspace. In the Stage 0 guest with loopback up, the examples installed
and the same AGNOCAST_HOOK and EXPECTED_DRIVER_ID, run from /ws with
writable CTest Testing directories and no global preload.

```bash
bash qualification/pilot5/check
bash qualification/pilot5/check_gateway
```

The original owner-only test could pass without forwarding a message.
Now a local writer must deliver a fresh random value to a Cyclone reader
both before and after supervisor replacement. A second context joins
the replacement and leaves while the original writer remains active.
The first test revision held Python references while expecting the
last lease to close and timed out. Releasing references with collection
passed. Letting the node and writer leave scope passed without forced
collection. Check release after context finalization. The shutdown
signal alone does not destroy every handle.

The manual discovery test first delivers a local sample without a
network node or gateway and checks the selected middleware and loaded
libraries. It then starts the gateway, sends a unique string through a
discovered import and gets it back via a discovered export. Removing
the network reader must withdraw the export. Recreating the reader
must deliver a second token. The manual fixed-route check uses a
remapped export alongside local MCAP recording, readback of the bounded
recording interval, peer replacement and concurrent endpoint churn.

The gateway7c guest passed all four named gateway CTests without skips
and all of the above checks. It delivered 177/177 live samples with 85
churn iterations and verified 147 recorded messages. Two intentional
peer deaths recovered. These tests exercise Cyclone DDS on loopback.
The one-cycle recording test does not establish endurance, a physical
two-host deployment or Zenoh behavior.


The final integrated7 guest ran both commands in sequence. All 43 RMW
and four gateway cases passed without skips. Delivery before and after
supervisor replacement, offline local delivery and both discovered
directions passed. The cycle delivered 179/179 messages, verified 148
MCAP messages, completed 87 churn iterations and recovered both peers.
The endurance runner removes each temporary bag after readback.

## 2026-12-23 — Stage 9 and Stage 8 endurance preparation

The [overnight runner](overnight/README.md) reuses the Stage 3 Pilot 4
reference and Stage 7 candidate at c74f71e. The respective RMW library
hashes begin with 6ac50d271908 and 8b2558f42b64. The guest uses the same
candidate. All three Agnocast prefixes match on the transport, heaphook,
rcl and rclcpp libraries. Use the loaded 2.4.1+rmw.2 module with source
ID A4F95CFDB5923B6F25E2BA4. The native arm comes from native4/B and
uses the split client. Reassembling the benchmark under a temporary
directory reproduced the complete input manifest.

Plan 186 blocks and 792 launches. Pilot 4 and Pilot 5 each run 186.
The split client runs 132. Cyclone DDS and Zenoh each run 144. Common
cases include scalar, Path, image, separate processes, composition,
fanout, recording, straight and branched crops, three LiDARs and a slow
sink. The slow sink exercises the same pressure mechanism across all
arms. The earlier stall injection depended on the native build. Keep
Buffer view and publisher loan checks specific to the two RMW versions.
The road graph has no matched split-native handoff, so use only the two
RMWs and the two network controls for both clustering grids. Native
performance on that graph remains open.

Both RMWs exhausted the desktop user's inotify allowance on the road
graph. Running all arms as UID 65534 inside their containers with a
group-writable log directory let both complete without changing host
limits. The first rehearsal completed all graph checks but the report
included raw road metadata where it expected metric triples. Separate
the raw result from the metric accumulator. Reanalysis produced 221 rows.

The guest passes through read-only Lyrical and workspace trees, boots
its own matching module and runs native peers alongside the RMW traffic.
The first 60-second guest check delivered 1,200/1,200 messages, read
back 147 recorded samples, completed 572 churn iterations and recovered
both deliberately stopped peers. For the full test require 480 cycles,
960 peer crashes, continuous delivery and successful host review.

A second rehearsal stopped in the coarse road control on Cyclone DDS.
Frames 1 and 2 arrived after 83.32 and 82.96 ms with 20,723 and 21,066
points. Their CRCs match input segments 1 then 0 exactly. Segment 2
was absent, consistent with the 80 ms synchronizer timeout. Both pilot
arms delivered all three segments. This isolates the symptom, without
establishing the reason for the missing input. Preserve the failed bag
and keep the original deadline and payload checks. The runner now
withholds failed blocks, continues independent blocks and requires a
complete campaign before the automatic handoff. Both runner unit tests
passed, covering the planned arm counts and complete-block retry.

The final `bash build/pilot5/stage9/launch rehearse soak` run at 02:45 JST
completed 48 launches in 11 blocks, including a complete Cyclone DDS
road replay, and emitted 221 comparison rows. Minimum observed available
host memory during the benchmark rehearsal was 10,691 MiB. The automatic
handoff launched the KVM guest at 02:48 JST. It delivered 1,201/1,201,
read back 152 recordings, completed 573 churn iterations, exercised one
route and recovered both peers. The guest powered off cleanly and host
review passed. These are preparation checks only. The six-round timings
and eight-hour endurance run remain outstanding.

## 2026-12-24 — Targeted Stage 9 completion

From build/pilot5/stage9, run overnight/complete.py from the qualification
sources with run-20261224-014726 and a fresh relative output directory as
arguments. Use the same guarded desktop session as the main comparison.
The original 171 passing blocks were preserved. Two native default
probes reproduced 19.83 Hz. The 10 and 1 ms mixed executor waits both
sustained 50 Hz in four trials each. Median per-trial p95 time to reader
readiness was 59.7 and 46.1 us respectively. The runner selected 1 ms
for the 12 single-threaded 50 Hz cloud blocks because the longer wait
exceeded 1.20 times the lower p95. These trials use a tuned native baseline.

The completion-20261224-084647 run finished all attempts. 185 blocks
passed every arm. In 3-road-fine Cyclone missed frame 0. Frame 2 arrived
after 83.78 ms with 21,066 points matching the left and right CRC only.
All other returned frames matched complete inputs. Keep the strict report
incomplete. Pilot 4, Pilot 5 and Zenoh passed that block individually.

Run python3 ../../../qualification/pilot5/overnight/pairwise.py completion-latest
to include validated pairs from the last attempt without imputing missing
observations. Ratios are medians of per-round ratios. Of 92 endpoint
metrics against Pilot 4, 76 met 1.05 for median, 68 for p95 and 59 for
both. These correlated metrics are not independent trials. Investigate
the 24-round 50 Hz CIE loan copy median (+10.85 us, 1.128x) separately.
The plain cloud cases include private payload copies on the RMW arms,
so their ratios against shared native delivery do not isolate RMW overhead.

## 2026-12-24 — Stage 9 CIE loan timing investigation

Use the unchanged Stage 9 manifests and run cloud-cie-50-loan for 60
frames per launch. The source stamps its 1 MiB image-sized cloud after
filling it, immediately before publication. The reader stamps callback
entry, view readiness and completion of a private vector copy. Subtract
within each frame before taking medians. The three median differences
need not sum to the median end-to-end difference. Only the initial ten
frames are excluded from timing.

The original six rounds interspersed with the broader matrix gave
1.163× at completed-copy median. The following 18 isolated pairs gave
1.067×. Both orders showed a penalty across the original 24 pairs.
Host temperature near launch had similar medians (76.56 and 76.19 °C)
and CPU pressure avg10 was zero at the sampled starts. These host
samples do not identify the core or frequency of the callback.

The repeat uses four groups of four quartets. With random.Random(20261224),
shuffle each group of 4554, 5445, another 4554 and 4455, replacing the
last two with 5445 and 5544 for odd zero-based groups. Each digit is a
fresh launch of that pilot. This gives 24 cross-version pairs, plus
four same-version pairs per pilot. Compare the two launches of each
version averaged within each crossover quartet to reduce order effects.
From build/pilot5/stage9 run the following analysis.

```bash
python3 ../../../qualification/pilot5/overnight/loan_segments.py run-20261224-014726 loan-check-20261224-090013
```

All 64 launches passed (3,840 frames). The 24 repeated pairs gave
1.015× completed-copy median (+1.23 µs), 0.994× p95 (−0.58 µs) and
1.004× CPU. Callback entry changed by −0.06 µs and acquiring the
view by +0.027 µs. Within the 12 balanced quartets, completion ratios
were 1.026 and 1.028. Ready ratios were 1.079 and 1.068. Resampling
quartets 10,000 times gives descriptive 95% intervals of 0.936–1.084
and 0.894–1.216 for the two completion ratios. Same-version completion
medians ranged from 0.815× to 1.115×. The original 1.128× median
penalty did not repeat. Keep readiness under observation. The data
neither prove 5% equivalence nor isolate a middleware defect.

## 2026-12-24 — Native road handoff and payload attribution

The [paired replay](overnight/README.md#paired-road-replay-and-dynamic-payloads)
uses the Pilot 4 split client, the Pilot 5 ROS installation and the frozen
driver. Adapt the experiment's standalone/road/edge.cpp to the current
agnocast_buffer backend and its public try_share interface. Build both
edges with colcon, Clang 21, C++20 and Release, one job at a time,
4 GiB per container. Explicitly select Cyclone for build-time discovery.
The initial CMake configure selected the installed Fast DDS default.
Reconfigure both with the cache cleared and Cyclone selected before
validation. The runtime uses native plus Cyclone on the native side and
rmw_agnocast on the Pilot 5 side. No gateway participates.

Both use a private C++ replay source, three crop components in a process,
a synchronizer, and a separate handoff that explicitly makes a private
copy for the ROS consumer. The native crop container uses the Agnocast-only
single-threaded executor. The ROS crop container is the standard rclcpp
one. Handoff uses bundled CIE or standalone CIE. Both 20-frame smoke
graphs passed all recorded and live checks. The delivery timestamp at
the handoff precedes the explicit private copy. It includes any implicit
copy performed upstream. Timing to the tracker starts before preparing
the three clouds, so do not subtract this interval from the tracker result.

The Image comparison requests shared views with the public backend
option in a third arm. Use the same publisher loan in both Pilot 5 arms.
All six order permutations run once per size. Both Path sizes alternate
the starting arm. Each launch checks 60 frames, including the previously
retained sample. Discard frames 0–9 for timing only. The preliminary
reporter treated micro-view as Path and rejected shared storage. The
underlying Image probe and sweep had already checked the callback data
and per-frame identity before writing each CSV. Revalidate the original
CSVs with the Image schema and enforce exactly [0, 1, ..., 1] for view,
all ones for native and all zeros for default Pilot 5. Preserve the
original diagnostic logs. No timed workload changed.

[Paired results](stage9-native.csv), run-20261224-091423. All 24 road
graphs passed live checks and MCAP readback, 2,880 frames in total.
Each fine replay produced 2,861 objects and each coarse replay 2,588.
Paired tracker median/p95 ratios were 1.053/1.066 fine and 1.064/1.123
coarse. The earlier synchronized-cloud readiness ratios were 2.974/1.687
and 2.812/1.795. The 1.20 target was met at the tracker but missed
on the LiDAR segment. Downstream CPU work and differences in downstream
transport make the tracker result insufficient evidence for LiDAR parity.
Whole-launch CPU ratios were 0.980 fine and 0.960 coarse.

All six matched rounds for both Image sizes and both Path lengths are
present. The previously rejected views transferred the same payload on
708/720 frames and all post-warmup frames. Negative checks relabeling
these results as private failed as expected. At 4 MiB, Pilot 5's median
delivery interval fell from 262 to 97 µs with an explicit shared view.
Native measured 40 µs. Total p50/p95 ratios fell from 1.86/1.89 to
1.28/1.24. At 64 KiB the view did not improve median latency. Both Path
cases also missed the milestone. These synthetic poses use an 80-byte
frame identifier per pose to exercise dynamic string allocations.
Ratios use matched pairs and can differ from dividing reported medians.
Keep the default ROS and explicit view results separate.

[Diagnostic traces](stage9-arrival.csv), trace-20261224-091650. All 30
graphs completed. Every Pilot 5 graph had a unique rcl_wait marker for
all 50 timed frames. Compare medians of three per-graph medians in µs.
For 4 MiB Image, driver return to callback took 233.36 with private
storage, 34.43 with a view and 2.58 for native. The ordinary subscription
restores a private vector in message_codec.cpp. The 218.56 µs wait-return
to callback interval fell to 23.59 with a shared view. The remaining
publish-to-ioctl cost was 18.27 vs 1.40 native. Investigate metadata
conversion, take and dispatch before modifying the driver. For Path with
512 poses, publication before ioctl took 42.27 vs 0.41 native. The writer
stages a dynamic loan and copies into shared storage at publish time.
These are interval measurements, not direct timings of individual
functions. Preserve cross-thread loan safety when testing alternatives.
Do not use traced results for acceptance.

### 2026-12-24 — Receive scratch storage and terminal reader readiness

Adopted 883a987 and b75c3b6 independently of Image candidate C. A 1024-slot
publisher mapping array required an order-4 allocation on x86-64. Use kvcalloc
and kvfree for both receive and take. Preserve the first terminal exception,
acknowledge wait readiness on take, discard unreachable pending samples and
keep application-held loans returnable. Explicit takes still report failure.
An uncertain process-wide mapping can still require restart.

The Pilot 5 guest check passed all 43 contracts with the reader change on
the original module, with both fixes, and separately with candidate C.
With a guest-only ENOMEM injection on /active, the previous C library logged
321001 and 140968 errors during the admission timeout with single and multi
executors respectively. Each reported one with the reader fix.

For a fresh driver, extract agnocast_kmod from git archive b75c3b6 and run
`make -j1 -C /lib/modules/$(uname -r)/build M="$PWD/agnocast_kmod" modules`.
On 7.0.0-44-generic the initial link missed agnocast_main.o. Repeating that
command succeeded in the same directory. This was a fresh source export,
not a successful first-pass build. The new module is still 2.4.1+rmw.2.
Check srcversion 87B998E64119975CFE16348, distinct from A4F95CFDB5923B6F25E2BA4.
The fresh module passed both retry and retry_take in disposable KVM using
qualification/transport/probe.cpp with the retry buffer and capacity enlarged
to 1024. Both returned original samples after 32 EMFILE retries without
descriptor leaks. The host remained on the old module. No timing data taken.
