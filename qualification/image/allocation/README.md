# Publisher page reuse and a receive failure

Run from the Image worktree with the earlier gaps/fault probe built.
The observer records publisher-side driver releases. It changes the measurement
path, so use these runs only for allocation behavior. From build/image run
`bash ../../qualification/image/allocation/prepare`, then
`python3 -Bu ../../qualification/image/allocation/run.py alloc` with a fresh
output name. The launcher pins the original driver identity. A test of another
module needs its own checked identity. Limit log output through a pipe. A process-wide
file-size limit also prevents the shared memory pool from growing.

The original counts.csv contains nine complete launches of 60 frames each.
Run `python3 qualification/image/allocation/analyze.py` from the worktree
with build/image/traffic-{auto,fixed} present. It checks all releases against
the initial history plus reader retention, then rescores earlier quiet data.

| Depth | Keep previous | Outstanding after publish | Distinct payload pages, native / C | Last burst frame, native / C |
|---:|:---:|---:|---:|---:|
| 1 | no | 1 | 3073 / 4097 | 2 / 5 |
| 1 | yes | 2 | 5121 / 7169 | 4 / 7 |
| 4 | yes | 4 | 8193 / 11266 | 8 / 11 |
| 8 | yes | 8 | 14337 / 19459 | 16 / 19 |

Each matched pair had identical release indices. Pages count the union of
4 KiB virtual pages covering received 4 MiB payloads, not RSS. Bursts mean at
least 512 publisher thread minor faults across borrow, fill and publish.
Frame indices start at zero. In C at depth four, frames 10 and 11 each had
one fault during borrow, 1023 in fill and zero in publish. More retained
frames cannot explain the extra regions in these pairs. Allocator placement
and allocation order remain hypotheses. Depth four without retention
completed only on native. The final repeat did not run.

## Earlier quiet timings

sensitivity.csv takes the median of three paired ratios at each setting,
with pinning and two verification scans. Each cut uses the same final frame
59. These are retrospective cuts of the same records. At automatic frequency,
starting at frame 24 instead of 10 changes 50 Hz total p95 from 2.187 to
1.051 but delivery p95 from 1.404 to 1.364. At 10 Hz delivery median/p95
changes from 1.666/1.729 to 1.572/1.591. Faults were measured separately.
Do not attribute individual quiet-run outliers to faults from another run.
Keep cold-start data. For the next test reserve 24 warmup frames and at
least 50 measured frames, checking for later faults independently.

## Driver and error propagation

At 11:02 JST on Dec 24, the tenth launch failed in receive on
2.4.1+rmw.2 (A4F95CFDB5923B6F25E2BA4). Host MemAvailable was 17906 MiB
before launch. The kernel logged an order-4 allocation failure in
receive_msg_cmd+0x116/0x220. With 1024 slots of 40 bytes the driver asks
for 40 KiB, requiring a physically contiguous 64 KiB allocation here.
This is publisher mapping scratch space, independent of payload size.
The caller supplies the maximum even for one publisher. The failure occurs
before the receive operation. It does not establish general memory exhaustion.

Reader::fail stores the first exception. ready keeps reporting a failed
reader and before_take skips acquisition. report_failure rethrows that
exception. The log contained 994639 matching error lines over roughly
14 seconds. This is repeated reporting, not evidence of that many kernel
allocation attempts. Keep the transport's incomplete mapping safeguard.
Test reader failure notification separately, including multiple waiters,
draining queued samples, explicit subsequent takes and shutdown.

pilot-kvcalloc.patch lets both receive and take use virtually contiguous
fallback storage and pairs all exits with kvfree. Allocation is in sleepable
ioctl context before locking. This preserves zeroing, bounds and the ABI.
It can still fail under memory pressure and may add latency on fallback.
From the worktree run
`TARGET=agnocast_ioctl.o bash qualification/image/allocation/build-kmod`.
Both objects built against 7.0.0-44-generic. In objdump -dr the baseline
receive allocation returns at +0x116. Both patched functions call
__kvmalloc_node_noprof and kvfree. The full baseline build (omit TARGET)
failed at link with missing agnocast_main.o, as previously seen in PILOT4.md.
The same missing object affected fresh candidate builds. A normal incremental
Kbuild retry succeeded. This does not qualify a clean module installation.

## Guest validation, Dec 24

The experiments below use disposable 7.0.0-44-generic guests. The host
retained A4F95CFDB5923B6F25E2BA4. The original Image changes are separate
from the reader fix. Build the patched driver from the Image worktree
agnocast_kmod directory with Kbuild, one job, in a clean output copy.
The scratch-array change is already in that source. The patch file is for
the standalone baseline used by build-kmod only.

Build rmw_agnocast with colcon, Clang 21, Release and BUILD_TESTING=ON on
the Pilot 5 Lyrical overlay. Run qualification/pilot5/check inside the
guest with EXPECTED_DRIVER_ID set from modinfo and AGNOCAST_HOOK set to
the guest hook. All 43 contracts passed with the reader fix on the
original driver and on 87B998E64119975CFE16348. The expanded queued-sample
and held-loan checks passed on the latter, both alone and with Image C.

A terminal failure wakes wait sets until a take reports it. The reader
then stops advertising readiness and skips native routes. Explicit takes
continue reporting the original error. Previously unreachable queued
samples are released. Application loans remain returnable. Admission
errors permit a new reader. Uncertain process-wide mappings can still
require a restart. The fix does not retry ambiguous receive failures.

For both mapping paths copy qualification/transport/{CMakeLists.txt,probe.cpp}
into a scratch colcon package. In the retry fixture enlarge infos and
pub_shm_info_size from 2 to 1024. Build with colcon and pass
-DTRANSPORT pointing to src/agnocast_transport. Run
`bash check-storage KERNEL STATIC_PROBE CANDIDATE_KO FORCED_KO`.
For the test-only forced module include linux/vmalloc.h and replace both
new scratch allocations with vzalloc of the same bounded byte count.
Both modules passed receive and take, including 32 EMFILE retries each,
no descriptor leak and both original samples. Forced virtual storage
(5C3EFD39022448A1697669D) tests use and release of that storage. It does
not reproduce physical fragmentation or force the kernel allocator's
internal choice.

For an independent failure test use a disposable module copy only. Return
-ENOMEM before allocating in receive_msg_cmd when topic_name_buf contains
/active/. Boot that module (8FE3B48D2375A8A4EE2C35E here) with check-enomem
as the guest run script. Put the previous C library at /librmw_agnocast.so
only for the control. The admission probe should exit 1 after the callback
timeout and executor cancellation, since delivery was deliberately blocked.
Count matching errors in a pipe to avoid storing a large log.

| Executor | Prior C | C plus reader fix |
|---|---:|---:|
| SingleThreadedExecutor | 321001 | 1 |
| MultiThreadedExecutor | 140968 | 1 |

These counts demonstrate repeated reporting, not throughput. No timing
qualification was attempted. No test-only module is suitable for deployment.
