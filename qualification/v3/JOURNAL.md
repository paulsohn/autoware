# December 25, 2026 — unmodified Agnocast 3.0.0

## Checkpoint

The previous pilot is preserved at b75c3b6. Local commits 62b7156 and
cc2dff9 retain the overnight evidence and the experimental packed Buffer
work respectively. Neither is in the new native baseline. No timing or
endurance run was started. The host module stayed at 2.4.1+rmw.2,
srcversion 87B998E64119975CFE16348. Installing DKMS did not switch it.

Follow [the build and guest procedure](README.md). The 12 packages from
the pinned tag built in 12 min 42 s with Clang 21, Release (-O3), testing
enabled and one job. No tools or sources from the previous ROS overlays
were sourced. The additional probe was built separately. The tag and
the DKMS kernel source files match, excluding packaging metadata.
The installed 3.0.0 DKMS module was decompressed for the guest. The PPA
hook was downloaded with apt and extracted with dpkg-deb, without
changing the host hook.

| Input | Identity |
| --- | --- |
| Guest | 7.0.0-44-generic, 4 vCPUs, 3072 MiB, no network card |
| agnocast.ko | 68EDBA4928111204704F2F3, SHA256 fe2dc9f1e7539af68ed25dad78a6fe960f664960d4a6688ad02f735ccbdcb6d3 |
| Hook | 3.0.0-1~bpo24.04.1~ppa1, library SHA256 2f3238e076266a3e498373fbf8ad1fcea10fd03c49fb31c27d20c3a32bc343e8 |
| Native library | SHA256 d0fe4052dbec592f5d0dbc25b5f0ad204a8bd7c64e71758d2bde351217562291 |

## Native controls

The sample listener received ID 0. The service client received 5050 and
4950. Both checks passed twice, with the native bridge disabled. The
second guest cleared its application pools after one second.

The lifetime control delivered and validated all 128 samples in each
arm. RssShmem figures below are KiB from the second guest. The first
guest showed the same trend. This deliberately tests allocation and
lifetime, with no timing inference.

| Publisher | Sample 32 | 64 | 96 | 128 | Unique payload addresses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reused | 2944 | 2944 | 2944 | 2944 | 5 |
| Recreated after release | 16776 | 33168 | 49560 | 65952 | 128 |
| Recreated with loan held | 16776 | 33168 | 49560 | 65952 | 128 |

Stock publish returns payload addresses for deletion. PublisherBase
destruction uses REMOVE_PUBLISHER, which deletes unreferenced kernel
entries without returning their payload addresses. The growth is present
even when the reader releases before destruction. Freeing all outstanding
messages in the destructor would invalidate the held-reader case.

In a separate guest the first 15,935 reader creations succeeded while
one publisher kept the topic alive. Registration 15,936 failed with
AGNOCAST_ADD_SUBSCRIBER_CMD and ENOSPC. The publisher consumes the
first ID. The limit is cumulative while the topic exists. The fixture
expects a nonzero exit on this baseline. Retain its exact failure
signature and require completion of all 16,000 on a proposed fix.

These are pre-existing limitations in the new native baseline. Test
independent 3.0.0 ports of the previous subscriber slot and publisher
reclamation designs before choosing the lower layers. Retain an
unmodified split control for native parity. The measurements alone
provide no basis to require memfd or a modified heap hook.

## Native library suite

Both completed-workspace CTest runs passed 21 executables. Each had
750 completed GoogleTest cases and five upstream CIE timer skips
(EpollUpdateTest/2, AWF #1263). The final guest passed the application
pool check after one second. The monitor checks agnocast@PID only.
Two agnocast_heaphook_test@PID mock objects and the type registry were
still visible at guest shutdown. This is not proof of a clean long-term
shared memory footprint.

A preliminary run sourced only the generated dependency prefix before
the sample build finished. Its Agnocast-only CIE callback group test
timed out waiting for three messages. Adding a loopback peer alone
did not resolve it. The isolated executable and CTest passed with the
completed install, as did both full runs. No root cause established.
Use only the complete workspace as the reference. The earlier fixed
three-second pool check could fail after a passing CIE test. A diagnostic
guest showed the named pool at three seconds and gone by six. The
runner polls for up to 15 seconds and reports the actual wait.

This covers agnocastlib and the listed probes. The separate e2e launch
matrix, transport extraction, RMW tests and performance qualification
remain open.

## 3.0.0 component trials

The controls use isolated copies of the native workspace and the same
guest kernel, stock 3.0.0 heap hook, domain and toolchain. Do not use
the package version alone to distinguish the locally built modules.
To reproduce a kernel variant, check out the indicated Agnocast revision
in its own worktree. Dereference the ABI header symlink when staging
the module outside the checkout.

```bash
cp -aL "$AWF/agnocast_kmod" module
make -j1 -C /lib/modules/7.0.0-44-generic/build M="$PWD/module" modules
modinfo -F srcversion module/agnocast.ko
sha256sum module/agnocast.ko
```

Put the resulting agnocast.ko alongside the matching guest modules,
set DRIVER_ID to the measured value and run the [guest controls](README.md).
Use a fresh output directory for every boot. The host module stays untouched.
Run `python3 "$HERE/report.py" output-directory` to summarize the VM result.
The churn baseline must exit nonzero. Confirm both the last registration
and ENOSPC in the console.

### Subscriber slots

AWF fork 4891a8eb, driver 518AEB63D02273840A9BFCC. Reused the unmodified
library (same SHA256 as the control) and rebuilt the changed publisher
counts target with colcon. The module separates a live reader's bitmap
index from its external ID and looks up that ID on release. Keep the
3.0.0 receive loop and its per-publisher delivery order. The earlier
patch predated that loop.

The churn guest reached 16,000 registrations. The suite completed
751 cases with five upstream skips. The new test validated each replacement
reader's delivery while a different reader held its original payload
through 15,936 replacements. Endpoint IDs still have a signed integer
limit. Measure the added lookup on the release path before promotion.

### Wrapper dependency

AWF fork 2a5b9cf9. In an empty workspace containing only
agnocast_ioctl_wrapper, use the native toolchain flags plus
`-DCMAKE_DISABLE_FIND_PACKAGE_rclcpp=TRUE -DCMAKE_DISABLE_FIND_PACKAGE_rcl=TRUE`.
CMake reported both variables unused because there was no lookup.
Compare the defined text symbols with `nm -D --defined-only` and direct
library dependencies with `readelf -d`. On this linker the count fell
from 72 to four with all 15 entry points preserved. The stock driver guest
loaded the edited library via ctypes without loading librclcpp, read and
freed the version 20 times and found /my_topic in domain 173 while
no_rclcpp_talker was running. This removes the need to copy the ABI
header or introduce another package for the transport.

### Returning unreferenced publisher history

AWF fork 8d30d7c6, driver 72C7BF02AFD7A3E3A35EE33. Rebuilt all 12 native
packages and the lifetime probe. Use the guest and tests scenarios.
The original pilot patch's ioctl ordinal conflicted with the new bridge
routing allocation. Use 38 and keep the old unregister operation.
Unreferenced entries are returned to the owning publisher for destruction
in bounded batches. The kernel must deliver each result before removing
the records. A failed output copy followed by a writable retry recovered
all four samples. All 21 test executables passed with 753 completed cases
and five upstream skips. Topic and service samples passed.

| Publisher | Sample 32, KiB | Sample 128, KiB | Unique payload addresses |
| --- | ---: | ---: | ---: |
| Reused | 2944 | 2944 | 5 |
| Recreated after release | 1344 | 1344 | 2 |
| Recreated with loan held | 16712 | 65888 | 128 |

This is a partial fix. The held case shows the same 49,176 KiB increase as
stock. A component that only provides a deleter at publish time cannot
assume that the deleter or its type library will outlive the publisher.

### Named mapping descriptors

AWF fork 6caf76d9, stock module and hook. Add just the CMake test entry
and test_pool_mapping.cpp to the baseline first. Rebuild the
test_integration_agnocastlib target with colcon. Run it without preload
with `--gtest_filter=PoolMapping.*` in a guest. Repeat after applying
the implementation change and staging the rebuilt library. The test
process started with four descriptors. Creating the writable and
read-only views raised the count to five then six on stock. Both checks
failed. Closing the descriptor immediately after mmap kept both counts
at four and the views shared data after unlink. The full agnocastlib
suite then completed 751 cases with five upstream skips. This saves
descriptors, not virtual mappings. The initial open can still fail.

### Scope

These trials use independent changes from the upstream tag. They do
not qualify a combined runtime. Run the complete assembly after the
transport split and before timing. Keep the named shared memory control
separate from any work on stable pool identity, publisher exit during
mapping or retry on resource failure.

### Opt-in retirement

Local Agnocast experiment 84f8f576 on top of 8d30d7c6, driver
584B87BDEEACB783FC8D902. The first prototype (9294CA2D8991EBA74767A6C)
excluded every removed publisher from future takes. It passed eight
initial tests. Adding native_teardown_keeps_a_referenced_last_sample_deliverable
caught a compatibility regression. A second native reader could take the
last message while another reader held it on stock 3.0.0, but received
nothing on the first prototype. The final version preserves ordinary
removal and adds a separate opt-in retirement command, ordinal 39.

Build the matching driver with make. Build the ioctl wrapper and agnocastlib target
test_integration_agnocast_publisher_counts_agnocastlib with colcon.
Stage the rebuilt libagnocast.so in its isolated install prefix. In the
guest, source Lyrical and that workspace, select rmw_cyclonedds_cpp and run

```bash
export AGNOCAST_NO_DISCOVERY_AGENT=1
export AGNOCAST_BRIDGE_MODE=off
LD_PRELOAD=/libagnocast_heaphook.so build/agnocastlib/test_integration_agnocast_publisher_counts_agnocastlib
```

All ten cases passed. In 128 iterations, two readers held the same
512 KiB string. After explicit retirement, an idle third reader could
not take it. Returning the first loan and retrying destroyed nothing.
The second reader still saw the payload. Returning the last loan and
retrying ran exactly one finalizer per iteration. A failed first result
copy left delivery open for a successful take and later cleanup. The
ordinary last-sample case passed both here and separately against the
unmodified 3.0.0 library and driver.

This is a protocol experiment, not an automatic native cleanup service.
The caller explicitly retains the publisher and deleter and invokes
retire_and_release again. The RMW worker has not been connected yet.
There is no evidence here for cross-process delayed returns, worker
shutdown, type-library unload, owner crash, the entire native suite on
this extension, or bounded memory with arbitrary native publishers.
Keep the extension local while testing those ownership boundaries.

## Shared 3.0.0 transport and RMW attachment

The release import at 45da1ca matches all twelve AWF package trees plus
agnocast_kmod and agnocast_heaphook at cf62796f. The separate d03f2cc
commit combines reusable subscriber slots (4891a8eb), immediate history
return (8d30d7c6) and opt-in retirement (84f8f576). Ordinal 40 probes
retirement support because both modules report version 3.0.0. Native
ordinary removal uses 38. The RMW can retry 39 with a retained deleter
while loans are outstanding. No 2.x memfd commands were carried over.

The extraction uses the dependency cleanup from 2a5b9cf9 and the mapping
descriptor fix from 6caf76d9. The hook loads libagnocast.so, which now
owns the device, mapped ranges, process lock, unlink worker, borrow
counter, tracepoint definitions and shared pointer releases. The native
client supplies the optional process-start symbol that handles the
bridge and discovery agent. Its executor, type registration, bridge
pause flag and service routing stay in the client. RMW endpoints use
their existing routes and do not register native type metadata. No RMW
implementation change was needed. The change to how it talks to the
driver is confined to agnocast_transport and the shared ABI.

Follow [the split procedure](README.md#shared-transport). For this run we
reused the installed rcl, rclcpp, agnocast_buffer and discovery messages
from the Pilot 5 overlay. Their source directories match 62b7156. We built
the wrapper, transport and RMW before installing the native client. We
then built the native packages, consolidated endpoint registration and
rebuilt all affected packages. The clean build script records the equivalent
sequence including the ROS overlay step. That full script has not been
replayed from an empty install. The first module link failed after
agnocast_main.o disappeared. Repeating the same make invocation rebuilt
the object and linked the module. No host driver switch was involved.

The dependency check in qualification/transport/links.bash resolved
both clients to the same transport. Neither client loaded the other.
The transport had no rcl or rclcpp dependency. The native callback header
needed an explicit agnocast_utils.hpp include for its logger after the
smart pointer stopped including client utilities.

| Final guest input | Identity |
| --- | --- |
| Pilot driver | EC5AE9753A89A370697274E, SHA256 b0dad893fc4a0fd16e9e55339416a90db58dba885503069a12ad4ca3ed7f8965 |
| Stock driver and heap hook | Same as the unmodified 3.0.0 control above |
| libagnocast.so | 66a6c5824c49a3e25b45254b2ff533f5b867dbe8ba6272bcd7aab5af6511995e |
| librmw_agnocast.so | 98fb7fa292beb542d0e166679c027d279cd145e7c21ebac2a55d48ca15a5d1a3 |
| libagnocast_client.so | 38b0cfd742b2e74ae37196a6a4baeb43efc41fa109f19955a96bd8754f2252c5 |

### Lifetime and churn

The native listener saw sample 0. The service client received 5050 and
4950. All three lifetime cases validated 128 messages. Between samples
32 and 128, RssShmem stayed flat with one writer and when the reader
released each loan before writer destruction. Destroying a native
writer with a loan outstanding still grew by 49,176 KiB, the same
as the coupled control. Ordinary native teardown preserves the last
sample for other readers. It cannot automatically reclaim that held
payload. In the separate transport probe, explicit retirement returned
12 of 13 payloads over multiple batches, kept the last loan readable,
then returned that payload once after reset. This tests the primitive
used by the RMW. It does not measure long-running RMW memory usage.

The original churn command reached 16,000 but its guest logged a soft
lockup on swapper/3. The harness rejected that run even though the
application completed. Its serial console carried 16,007 preload
warnings. Two new guests using the upstream CTest trailing colon in
LD_PRELOAD passed all 16,000 registrations without a watchdog report.
A third guest kept the original preload and redirected stderr to a
guest file. It retained all 16,007 warnings and also passed. Serial
traffic is a plausible contributor. The watchdog cause is unproven.
The guest kernel log check remains enabled.

### Functional result at f4a66eb

The final builds passed all 43 required RMW contracts on each module.
The two guests used identical hashes for the transport, RMW, rcl and
rclcpp. Strict deferred history succeeded on the extended driver.
The stock driver reported compatibility and rejected the strict check.
The final native suite on the extended driver completed 758 cases in
21 executables with the five known upstream #1263 timer skips excluded.
The control had 750 passes and the same skips. The eight additional
cases cover pool descriptors, reader churn and publisher history.

From build/split, the final summary command was

```bash
python3 ../../qualification/v3/report.py stock-v1 rmw-v1 tests-v1 guest-v1 churn-v2 churn-v3 churn-redirect
```

This is a functional attachment checkpoint. The RMW gateway, recorder,
full native launch matrix, owner-death stress, endurance and latency
still require separate 3.0.0 qualification.

## 2026-12-25 — Reliability before timing

Baseline e70c41f, extended 3.0.0 driver EC5AE9753A89A370697274E,
released 3.0.0 hook, kernel 7.0.0-44-generic, Lyrical. Follow
[the reliability procedure](README.md#reliability-qualification).
All module changes were confined to 3 GiB guests. Builds used sequential
colcon, Clang 21 Release, one job and a 4 GiB container limit with swap
disabled. A clean split build reproduced identical shared library hashes
for rcl, rclcpp, transport, native client and RMW. The native client
and RMW link to the same transport. The RMW still builds first.

### Loan and process lifetime

With a persistent RMW reader and the extended driver, shared RSS was
5,188 KiB at writers 256 and 2,048. The same checks with both userspace
candidates measured 5,248 to 5,252 KiB. Each iteration destroyed the
publisher while holding the loan, verified its size and boundary bytes,
then returned it. The separate-process reader could read and return a
mapped loan 1.2 seconds after SIGKILL of its owner. Killing the reader
instead also allowed cleanup. Hiding the pool before first mapping
returned a take error with no loan. Each case waited for pool unlink.
The native held-loan limitation above remains outside the RMW claim.

### Scratch allocation and fault isolation

In each pressure run the guest held 1,536 MiB while running three pairs
of 2,048 RMW replacements and 128 native fixed-writer deliveries. The
unchanged extended module, kvcalloc variant (910F9F143C0F09413B37320)
and forced virtual allocation (253E28FE702124FB1363B6C) all passed.
For the forced check, replace the two kvcalloc calls in the optional
variant with vzalloc of the same byte count and retain kvfree. Both
variants also passed the native lifetime smoke. The 3.0.0 scratch array
is 1,024 times 24 bytes, rounded to 32 KiB here. Reserving guest RAM
does not reproduce physical fragmentation. Defer the kernel patch.

The guest lacks CONFIG_FAULT_INJECTION. The test module
E86BD1A5F362FF0DD91C3DE instead injects ENOMEM immediately before
receive scratch allocation. This demonstrates consequences, not
frequency. The unchanged transport left its process-wide incomplete
flag set. A different topic then failed with EIO. The single-threaded
and multithreaded executors each surfaced one error. EventsCBGExecutor
surfaced none. All three admission programs exited 1.

Two changes tested together in an isolated build are parked under
candidates for review. Neither is active in the checkout.

* agnocast_subscription.patch clears the incomplete flag only for
  ENOMEM. In the audited 3.0.0 receive and take handlers this occurs
  before cursor advance or mapping grants. Recheck that assumption on
  any driver update. Injection exercised receive only. Other failures
  still block reception if mapping completeness is unknown.
* reader.patch logs the first terminal failure for callback-driven
  readers. It creates no synthetic message event. An explicit take can
  still return that error. The failed reader needs replacement.

With these changes the unrelated transfer succeeded and all three
executor probes emitted exactly one diagnostic. Retrying automatically
would need a policy for persistent pressure and notification rearming.
Clearing the flag on every ioctl error could hide a lost mapping record.

### Regression evidence

The candidate passed the 43 RMW contracts, including graph churn, loans,
admission under three executors and shutdown checks. The native suite
passed 758 cases across 21 executables with the same five upstream
issue #1263 exclusions. The ordinary pressure run also passed.
The four gateway tests and a loopback lifecycle and discovery exercise
passed. The candidate delivered 171 of 171 local messages and verified
138 recorded messages in the recording window. Its final one-minute
rehearsal delivered 1,203 of 1,203 with 577 churn operations, 149
recorded messages, two peer crashes, one route cycle and continuing
native traffic. The recorder validates its own window independently.
The RSS parser now recognizes named 3.0.0 pools and legacy memfd pools.
The rehearsal requires nonzero pool observations for all three roles.

The pinned payload probe completed the 12-frame functional checks for
scalar, IMU, Path with 512 poses and 4 MiB Image. Coupled 3.0.0 ran
with stock and extended drivers. Split native, RMW, Cyclone DDS and
Zenoh ran on the extended guest. Coupled uses the distribution ROS
libraries and split uses the overlay. Match these before attributing
a timing difference to extraction alone. Payload preparation covers
one hop, not the previous Universe workload or a performance result.

The independent clean control passed 43 RMW contracts and 758 native
cases with the same five skips. Use the fresh native-final run for
evidence. An earlier native run launched twice into the same directory
while the host wrapper was being edited and was excluded. Clean shared
RSS rose from 5,252 to 5,508 KiB. Gateway delivery was 175/175 with
144 recorded. The clean rehearsal delivered 1,201/1,201 with 573 churn
operations and 149 verified records. Pointing the clean overnight
launcher at the candidate rehearsal rejected the mismatch before boot.
Both userspace patch outputs matched the tested source files byte for
byte. No host module switch, latency benchmark or eight-hour run here.

Local evidence under build, summarized from the checkout root

```bash
python3 qualification/v3/report.py build/clean/rmw-clean build/clean/native-final
python3 qualification/v3/report.py build/trial/rmw2 build/trial/native-trial
cat build/{split,trial}/fault-final/console
tail -n 1 build/clean/rehearsal-clean/logs/result/events.jsonl
tail -n 1 build/trial/rehearsal-final/logs/result/events.jsonl
```

### Adoption of the receive fixes

Both userspace changes above are active. Revision a50b697 retains the
original patches and failing control. The two adopted source files matched
the trial workspace byte for byte. In each of rmw2, native-trial,
reliability2, gateway-trial, pressure-trial, rehearsal-final and fault-final
under build/trial, the passed marker and `sha256sum --quiet -c inputs.sha256`
were verified again. Repeating the fault procedure with the same guest
module in adopted-fault confirmed unrelated delivery and exactly one error
for each of the three executors. The driver and heap hook are unchanged.
The eight-hour soak and sustained physical fragmentation remain untested.

## 2026-12-26 — Matched payload and endurance preparation

Follow the [campaign procedure](README.md#matched-single-hop-campaign)
on ed557c4 plus these harness changes. The host helper selected extended
3.0.0 EC5AE9753A89A370697274E for this boot. The installed module remains
stock 68EDBA4928111204704F2F3. Both paired prefixes use identical rcl
and rclcpp binaries. The coupled library was rebuilt with the overlay.
The split transport, native client and RMW matched the qualified trial.

The first host smoke incorrectly demanded publisher storage identity on
the first shared-view Image. The writer learns the next reservation from
the preceding publish. The revised check validates every payload and
requires shared addresses after frame zero for the explicit view. The
native check still requires matching addresses on every frame.
The following commands passed. The timed and eight-hour modes were idle.

```bash
qualification/v3/campaign rehearse
qualification/v3/campaign smoke
```

The rehearsal practice-20261226-001758 delivered 1,198/1,198 with 575
churn operations, 150 recorded messages and two peer crashes.
The frozen rehearsal-final remains the overnight input reference.
The host run smoke-20261226-001950 passed both link audits and 21
launches of 12 frames each. The view matched 11/12 addresses, including
all 11 after the first. The six-round schedule and report were checked
with 252 synthetic case files. Each timed launch will also record child
user and system CPU seconds in cpu.csv, excluding the Zenoh router.
Allow 25–30 minutes for this one-hop matrix. The 126 cases per frequency
require about 15 minutes for frame spacing alone. This estimate excludes
Universe replay, composition and a separate stock-driver comparison.

## 2026-12-26 — Four-round payload subset

On this laptop with swap off and extended driver EC5AE9753A89A370697274E,
run the matched campaign smoke and select its printed directory as SMOKE.
Use the following from the checkout root.

```bash
export SMOKE="$PWD/build/smoke-20261226-002537"
qualification/v3/campaign subset
```

The two orders and their reversals balance positions across four rounds.
The 00:26–00:34 JST run used build/subset-20261226-002601. The third
Cyclone block failed on Image at 50 Hz with the probe's combined payload,
ordering or readiness error. No cause was established. We preserved it
in failed-3-cyclone-1798212641 and repeated all four launches in that block
using the same probes. Only the successful block contributes timings.
To repeat this recovery, set RESUME_SUBSET to the absolute incomplete
directory and rerun the subset command with the original SMOKE.

All 84 retained launches verified 60 frames each. Host MemAvailable
stayed above 13 GiB in the samples. The [results](subset-20261226.csv)
use the median of four per-launch statistics and median paired ratios.
Delivery ends at callback entry. Total includes preparation. Each
launch excludes ten warmup frames from timing. Each shared-view run
matched 59/60 storage addresses, all after frame zero. Ordinary Image
matched none. The shared-view 10 Hz paired total median reached 1.18x
native but delivery was 1.83x. Path delivery was 1.92x. Profile both
before the full matrix. Four rounds alone cannot establish an extraction
regression or attribute the gap to the driver. No overnight run here.

## 2026-12-26 — Attribute the three payload gaps

See [procedure and intervals](profile/README.md) and [per-round evidence](profile/results.csv).
On ca1903f, keep the 3.0.0 extended module and both reliability fixes.
All three variants passed all 43 contracts in separate guests. The smoke
directory was build/focus-smoke-20261226-004058. The lock remained held
briefly on the immediate transition to measurement. Relaunching after
release produced build/focus-measure-20261226-004142. All 120 timed
launches verified 7,200 frames. Minimum sampled available RAM was
13.33 GiB with swap off. The source patches reproduced each tested tree.

* Correction: the original direct arm selected /payload_1, while this
  probe publishes on /payload_0. Treat it as a repeat of base. The prior
  inference about direct admission is withdrawn.
  Early readiness improved IMU by 5%/9% but had mixed results elsewhere.
* With 512 poses, removing 80-character frame IDs cut the median from
  call to writer stamp from 40.56 to 13.20 us. The change held in 4/4.
  Empty labels still left 66.61 us delivery versus native 42.57 us.
  The regular publisher transfers nested dynamic data into a new shared
  loan inside publish. Native fills its shared loan during preparation.
* Cached offsets alone showed no consistent gain. Packed metadata improved
  10 Hz shared-view delivery median and p95 in 4/4, paired ratios 0.788
  and 0.827. At 50 Hz median was mixed. Against native, packed shared-view
  total medians were 1.023 and 1.042, delivery medians 1.731 and 1.652.
* Private 10 Hz Image delivery p95 worsened in all four packed rounds.
  Publisher p95 improved from 20.34 to 7.56 us but admission-to-callback
  p95 grew from 275.49 to 389.69 us. This interval includes allocating
  and copying a private payload. Its individual costs are unresolved.

Keep the qualified code. Repeat private Image with allocation and copy
markers before selecting packed. Measure the Path vector and string copy
independently. Do not enable direct reads by default. No soak or full
benchmark was run.

## 2026-12-26 — Private Image copying and nested Path assignment

See [method](copy/README.md) and [per-round observations](copy/results.csv).
Use f1c80a6 with the extended 3.0.0 module. An early launch overlapped
probe installation. The two Path binary hashes changed, so the run was
stopped and discarded. The fresh materialize-smoke-20261226-005721 and
materialize-measure-20261226-005732 used the same completed inputs.
All 32 timed launches verified 1,920 frames. Minimum sampled available
memory was 13.70 GiB, swap off. The qualified implementation is unchanged.

The uninstrumented 4 MiB 10 Hz private Image comparison reversed the
previous p95 direction. Packed won 5/6 this time and 0/4 previously.
It reduced publisher time in all six pairs, from a typical 17.22 us
to 5.05 us. Keep the two campaigns separate. A repeatable private
delivery regression or win has not been established.

Separate traces explicitly reserved space before vector assignment.
Across 200 measured frames per codec, reserve took 0.67 us at the
pooled median in both. Assignment took 186.09 us for base and 169.76 us
for packed. Select the ten highest delivery times per codec across the
four rounds. Their median assignment times were 422.49 and 392.88 us,
and thread CPU over reservation and assignment took 425.80 and 396.01 us.
No minor faults or involuntary switches were observed within those
twenty marked intervals. The copy dominates these tails. The experiment
does not distinguish CPU frequency, cache state and bandwidth.

Path assignment across 512 poses took 15.27 us for 80-byte frame IDs,
4.64 us for nine bytes and 3.17 us for empty IDs (median of four
launch medians). The vector resize medians were 3.04, 5.88 and 6.71 us
respectively. Long labels increase element assignment cost. They do
not account for the whole Path overhead.

Keep the shared view opt-in. Qualify packed separately with ordinary
and shared consumers of the same publication before adoption. Avoid
weakening nested ownership for the sake of a synthetic long-label case.

## 2026-12-26 — Simultaneous private and shared Image subscriptions

On bbb6a5b, reuse the profile binaries and the same extended 3.0.0
driver (EC5AE9753A89A370697274E). Follow the [fanout procedure](fanout/README.md).
The first harness setup looked for /payload_1. Graph inspection showed
that the single-hop publisher uses /payload_0. This exposed a separate
error in the earlier direct selector comparison, corrected above.

Discard mixed-measure-20261226-010548 from timing comparisons. In the
fourth base Cyclone launch both callbacks verified 60 frames and the
gateway exported 60 with zero overwrites. The local and network MCAP
metadata showed 59 and 58. Both rosbag2_cpp logs explicitly reported
cache drops of exactly one and two messages, respectively. This places
the observed losses inside the recording pipeline. It does not identify
the cause of the storage delay. Set each recorder cache to 268435456
bytes and repeat the entire matrix. Retain the same per-byte and frame
sequence checks and the default MCAP storage.

Mixed-smoke-20261226-011057 and mixed-measure-20261226-011122 passed.
See [paired results](fanout/results.csv). The 24 timed launches verified
2,880 local callbacks and 1,920 recorded Images in 32 bags. All 16
exports reported 60 messages, 251661120 bytes at both ends and zero
overwrites. Minimum sampled host MemAvailable was 13.57 GiB, swap off.

Packed/base paired delivery ratios (median and p95) for the shared view
were 0.837 and 0.837 with two readers, 0.685 and 0.648 with simultaneous
local and Cyclone recording, and 0.853 and 0.807 with local and Zenoh
recording. All 12 pairs improved on both statistics. Publish to source
timestamp fell to 28–30% of base at the median. Admission medians were
nearly unchanged without recording and with Zenoh. The ordinary reader
ratios were 0.922/0.907, 0.800/0.778 and 0.986/0.942 respectively.
The Zenoh ordinary median improved in only two pairs. Keep the earlier
mixed private-only results in view. This supports packed for the shared
view workload without establishing a universal speedup or sustained
recording capacity. All network endpoints were local.

## 2026-12-26 — Direct acquisition with verified topic selection

Follow the [corrected probe procedure](profile/README.md). Reproducing
the archived report now labels the affected rows unselected-control.
Direct-smoke-20261226-011549 and direct-measure-20261226-011601 passed
with standalone CIE. The probe checked reader state after spin in all
40 timed launches (20 worker and 20 direct, 2,400 frames). Minimum
sampled available memory was 13.72 GiB. See [results](profile/direct.csv).

Paired direct/base delivery ratios (median and p95) were 0.944/0.874
for IMU, 1.003/0.913 for Path with long labels, 1.023/1.020 with empty
labels, 1.114/1.085 for shared-view Image at 10 Hz and 1.054/0.973
at 50 Hz. Direct shortened median dispatch in all four empty Path pairs
but increased median admission time in three. For 10 Hz Image, admission
was slower in all four pairs and dispatch in three. Keep independent
worker admission. Removing it has no general benefit here and would
change behavior during an occupied executor. These short idle-reader
comparisons do not qualify busy executors or event callbacks.

## 2026-12-26 — Integrate packed metadata and compare to both native clients

Applied profile/packed.patch to 5d9b7e8 and compared the package recursively
with build/profile-packed/ws/src/rmw_agnocast. Follow the [verified workspace
procedure](README.md#packed-metadata-qualification). The sequential Release
rebuild in build/verified produced the same librmw_agnocast.so as the
[mixed-reader test](fanout/README.md), SHA-256
8d26c6ed998b491c59cac3f146f8db148e9fd73053e94d15728035f206c66328.
Reuse that recording evidence. The distinct trial control starts with
1e90ca01422c. Neither the extended module nor the hook changed.

All five check directories passed in build/verified. The 43 RMW contracts
included cross-process strings and primitive fields. The owner, reader
and missing-pool tests passed, as did three pressure pairs with 1536 MiB
reserved. The four gateway contracts, lifecycle and discovery checks and
recording cycle passed. The rehearsal delivered 1201/1201 with 572 churn
operations, 148 recorded and two peer crashes. This was a one-minute check.

Smoke-20261226-012817 and compare-20261226-012835 verified hashes and
payloads. The [Image comparison](compare-20261226.csv) has 72 timed
launches, 4320 frames and six balanced rounds. Packed/control ratios
for shared-view median and p95 were 0.729/0.809 at 10 Hz and 0.704/0.802
at 50 Hz. Both improved in every pair. For ordinary readers the ratios
were 0.939/0.935 and 0.919/0.929. Ordinary p95 at 50 Hz improved in only
three pairs. No repeatable regression was apparent. Proceed to the full
matrix on this build. Shared-view delivery still exceeded the coupled
native reference by 42%/57% at 10 Hz and 23%/34% at 50 Hz. Including
preparation reduced those ratios to 1.082/1.055 and 1.015/1.059.

### Six-round single-hop matrix

The first run benchmark-20261226-013332 stopped in round one at
Cyclone Image 50 Hz. The probe threw its combined payload, order or
readiness exception, as in the earlier subset. This arm uses no
Agnocast preload. The probe does not identify which check failed.
Keep the cause open. Exclude the interrupted run in full. Add a single
whole-block retry for that failure, preserving the failed logs. Leave
QoS depth four, frame rate and byte checks unchanged. Repeat smoke
(smoke-20261226-013638) and start a new matrix because the campaign
script is part of the hash manifest.

Benchmark-20261226-013656 completed all 36 blocks on the first attempt
in that run. All 252 launches verified 60 frames each (15120 total).
Twelve view launches matched 59/60 payload addresses each including
all frames after the first. Minimum sampled host MemAvailable was
13.40 GiB. Swap stayed disabled. No driver switch was needed.

See [matrix](benchmark-20261226.csv), [launches](benchmark-launches-20261226.csv)
and [focused launches](compare-launches-20261226.csv). Relative to the
coupled client, shared-view delivery was 1.677/1.449 at 10 Hz and
1.204/1.265 at 50 Hz (median/p95). With preparation included the same
pairs were 1.127/1.197 and 1.060/1.113. Private Image delivery still
includes a full copy. Path delivery was 2.139/2.409 and 2.790/2.429,
and even total time exceeded 1.4 in all four comparisons. The split
native client also missed its 1.05 target on some cases, notably
10 Hz Path p95 at 1.171. Keep the packed optimization for its matched
shared-view gains. The 1.20 delivery milestone remains open. Treat the
single-hop results separately from Universe, gateway and long-duration
tests. Neither a full Universe replay nor the eight-hour soak ran here.

## 2026-12-26 — Reusing released Path storage

On 0496036 follow the [isolated prototype](path/README.md). The patch
changes the transport and RMW in build/path-reuse only. It does not
change the heap hook, driver, application interface or installed pilot.
The experiment uses extended 3.0.0 EC5AE9753A89A370697274E, swap off.
The 43 RMW contracts passed. Paths-smoke-20261226-015826 and
paths-measure-20261226-015840 passed with 72 timed launches and 4320
frames. Minimum sampled available memory during timing was 13.43 GiB.

[Paired results](path/results.csv) for 512 poses with 80-byte labels
show reuse/base delivery median and p95 of 0.803/0.846 at 10 Hz and
0.629/0.710 at 50 Hz. Publish to writer stamp median ratios were
0.546 and 0.331. The paired median delivery ratio to split native
remained 1.868 at 10 Hz and 1.736 at 50 Hz. Nine-byte labels at
10 Hz yielded 0.945/0.897 versus base and empty labels 1.060/0.950.
Empty-label total median and p95 were 1.069/1.043 versus base.
The application still fills private storage. No copy was eliminated.

Held-smoke-20261226-020453 verified two runs of 60 messages. The
oldest retained loan stayed intact as pose counts and strings changed.
On frame 29 both had one pose. The control retained capacity one and
string capacity 15. Reuse retained capacity 2048 and string capacity
256. This demonstrates retention after shrink, not a measured leak.
A single spare slot cannot bound bytes in the recycled history.
Keep this as a diagnostic patch pending an ownership-safe release API,
a capacity policy and a representative planning workload. A source
search of Autoware f28077182 under src/core and src/universe found
no direct nav_msgs::msg::Path publisher. Trajectory and PathWithLaneId
have different layouts. Do not infer planning performance from this
synthetic case.

## 2026-12-26 — Bound reusable Path storage in userspace

Against f486404, compare matching sequence and string lengths alone
with charging released samples against an 8 MiB spare budget. See
[procedure and patches](recycle/README.md) and [screens](recycle/screens.csv).
Both candidates passed 43 contracts and preserved a held loan through
59 subsequent publications. After shrinking to one pose, both retained
capacity one and string capacity 15. Shape alone left idle bytes
unbounded and slowed the empty-label median by about 22%.

Meter reduced steady allocation charges from 123,360 to 224 bytes
for the repeated 512-pose input. A sample over 8 MiB did not recycle.
The smaller input resumed reuse. Three writers charged 224, 224 and
3,154,400 bytes on repeat. Destroying the first writer let the third
reuse its slot. Eight concurrent batches with four sending threads
passed. The guest reliability, pressure and gateway checks passed.
The short rehearsal delivered 1,202/1,202 with 572 churn operations,
155 recorded messages and two injected crashes. This does not qualify endurance.

The driver stayed at EC5AE9753A89A370697274E, swap off. Smoke
20261226-023035 preceded matrix-benchmark-20261226-023053.
Verified hashes and regenerated the [report](recycle/results.csv)
from [416 launches](recycle/launches.csv) in 64 retained blocks.
All 24,960 frames passed. Minimum sampled available memory was
13.38 GiB. All 32 shared Image launches matched 59/60 addresses.
Three additional Cyclone DDS blocks failed at 4 MiB Image 50 Hz
(round five once, six twice). Keep the failed directories. After
the automatic retry stopped, resume with SMOKE and RESUME_SUBSET set
to the same absolute smoke and benchmark directories. Only complete
blocks enter timings. A diagnostic with 16 launches each at depth 4
and 60 saw no failures. The original cause remains unresolved.

Path delivery median/p95 in microseconds, summarized across launches

| Hz | Packed pilot | Meter | Paired meter/pilot | Paired meter/split native |
|---|---|---|---|---|
| 10 | 94.20/120.43 | 78.25/104.08 | 0.824/0.919 | 1.782/1.898 |
| 50 | 79.83/106.52 | 54.37/76.28 | 0.850/0.789 | 1.914/1.826 |

Ratios take the median of within-round ratios. Delivery median won
7/8 pairs at each rate, p95 won 6/8 and 8/8. Paired total latency
ratios were 0.846/0.934 and 0.872/0.800. CPU ratios were 0.985
and 0.983. The benefit concentrates in repeated nested allocations.
Short and empty labels gave much smaller median gains in the screen.

At 10 Hz shared Image preparation rose to 1.083/1.099 and total
latency to 1.066/1.058. The [repeat](recycle/repeat.csv) with
[32 launches](recycle/repeat-launches.csv) found 0.967/0.991
and 0.973/0.972 respectively. Delivery p95 moved from 0.989 and
0.955 at 10 and 50 Hz to 1.047 and 1.077. No consistent direction.

Both the unmodified 3.0.0 hook and metered source passed 26 debug
tests. Both failed seven invalid or excessive allocation checks in
release. Both passed 26/26 in release when the tests hid the libc
function pointers from the optimizer. Hiding just the zero-sized Rust
function items did not help. Direct runtime symbol calls on both
preloaded release libraries also passed. This points to optimized
test calls. The original release suite remains red.

Keep the experiment isolated. Path still misses 1.20× native. The
extra dependency on an unstable allocator API, reliance on serialized
sends and lack of spare eviction under pressure need design review.
A representative dynamic planning workload should precede adoption.

## 2026-12-26 — Can direct construction remove the Path delivery gap?

See the [isolated procedure](construction/README.md). Keep the
extended 3.0.0 driver EC5AE9753A89A370697274E and released hook
except in the explicit batch arm. Use sequential Release builds.
No deployed source changes. Restricted fixture publishers borrow a
shared root and use an explicit, thread-local allocation guard only
during population. A generic application cannot safely select this
bypass. Passing the 43 normal contracts with the switch off only
protects baseline behavior.

[Historical rescore](construction/history.csv) uses the same warmup
and nearest-rank p95 in each session. The earlier 2.4.1 paired Pilot 5
512-pose 50 Hz delivery median/p95 was 83.15/108.12 µs. The packed
3.0.0 pilot measured 91.73/109.65 and 79.83/106.52. Every pilot copied
the array and native always shared it. Scalar medians at 10 Hz fell
from 90.98 and 108.18 in the earlier Pilot 4 and 5 stage 9 sessions
to about 55 in both v3 runs. Native also sped up. Private Image p95
at 10 Hz was worse than the original stage 9 and better than the
later paired run. These sessions do not isolate a driver effect.

[First six rounds](construction/scope.csv), scope-measure-20261226-085302.
108 launches passed. For long labels, unchecked direct construction
gave paired median/p95 delivery ratios of 0.518/0.521 and 0.627/0.577
to base at 10 and 50 Hz. Against native these were 1.167/1.087 and
1.213/1.134. Total latency ratios to native were 1.253/1.145 and
1.322/1.113. Short labels showed almost no total median gain (0.988
to base). Generated typed assignment gave delivery median ratios of
0.928 and 1.073 to base, with inconsistent direction. Checking every
string through is_in_local_mempool took a separate process identity
check per field and pushed delivery near 280–300 µs.

[Follow-up](construction/span.csv), span-measure-20261226-085925,
56 launches. Checking the outer vector and one covering interval
for the nested strings reduced median publish-to-writer time from
29.39 to 3.13 µs at 10 Hz and 23.56 to 2.17 µs at 50 Hz. Delivery
ratios to base were 0.637/0.695 and 0.616/0.643. To native they were
1.461/1.465 and 1.215/1.276. Total ratios to base were 0.891/0.758
and 0.958/0.909. Different rounds preclude attributing the change
from the unchecked ceiling solely to validation.

Move and grouped frees each improved both delivery statistics versus
span at 10 Hz but lost both at 50 Hz. Single threaded had slightly
lower medians and higher p95s than standalone CIE. One-worker
EventsCBGExecutor was slower on both measures at both rates.
Mixed ownership smoke passed with fallback, cross-thread completion
and cancellation after an exception. This does not prove safety for
arbitrary C++ messages or unrestricted allocation scopes.

[Planning fixtures](construction/planning.csv), planning-measure-20261226-090501.
Autoware internal planning also exports a dependency on perception
messages. Added the generated perception replay package to the isolated
overlay after CMake rejected the tracker-only set. All 72 launches
passed. Paired direct/base delivery and total ratios at 50 Hz follow.

| Message | Points | Delivery median/p95 | Total median/p95 | Delivery vs native |
|---|---:|---|---|---|
| Trajectory | 128 | 1.081/0.882 | 1.100/0.981 | 1.249/1.310 |
| Trajectory | 512 | 0.795/0.768 | 0.917/0.929 | 1.187/1.359 |
| PathWithLaneId | 128 | 0.847/0.867 | 0.909/0.921 | 1.223/1.246 |
| PathWithLaneId | 512 | 0.435/0.616 | 0.597/0.798 | 1.271/1.203 |

The large nested input won 6/6 pairs on both delivery statistics.
Over the three timed experiments, 236 launches verified 14,160
frames. Minimum sampled available memory was 12.67 GiB or higher.
Keep these as diagnostics. Favor a scoped, opt-in typed construction
API with explicit validation and safe fallback for unsupported layouts.
Do not change default publisher loans. The test bypass requires
application cooperation and cannot verify arbitrary allocator ownership.
Performance of a full planning graph and transparent zero-copy support
for general dynamic ROS messages remain open.

## 2026-12-26 — Transparent dynamic loan experiments

Start at e6a649f and follow the [isolated procedure](transparent/README.md).
The driver stayed at EC5AE9753A89A370697274E. Neither prototype requires
an application API change, ROS client patch, custom message plugin or
new preload library. The general trial modifies the transport's hook
counter lookup as well as the RMW. The 43 guest contracts passed.

[Ownership checks](transparent/identity.csv), ownership-smoke-20261226-092210.
Route preserved all recorded addresses on 84 ordinary frames across
seven cases. Two outstanding loans, exception unwind, cancellation on
another thread and return after origin exit passed. A private vector,
one private string, a private empty reserve, a worker-thread fill and
a cleared sequence all took the copy path. Finishing an already filled
loan on another thread preserved the storage. An unrelated 32 KiB
allocation while loans were open also went into the shared pool.
We initially treated this as a blocker for default routing. The counter fixes lifetime
across threads but cannot infer which allocation belongs to the loan.

[Timings](transparent/results.csv), ownership-measure-20261226-092230.
Four balanced rounds, 112 launches, 6,720 verified frames. Minimum
sampled available memory was 15.03 GiB. All 1,680 normal route frames
shared the recorded array. Reserve shared 472/480 Trajectory arrays
after one warmup per launch. Other dynamic cases kept staging in reserve
mode. Median paired delivery ratios for route relative to base follow.

| Message | Hz | Delivery median/p95 | Total median/p95 |
|---|---:|---|---|
| Path 512 long | 10 | 0.899/0.873 | 0.927/0.909 |
| Path 512 long | 50 | 0.944/0.967 | 0.956/0.978 |
| PathWithLaneId 512 | 50 | 0.442/0.779 | 0.526/0.829 |
| Trajectory 512 | 50 | 1.098/1.001 | 1.107/1.019 |

At 512 points, reserve/base Trajectory delivery was 0.944/0.926 and
total 0.971/0.943. Treat these as exploratory. Native delivery varied
considerably even without any middleware change. In the [replay](transparent/replay.csv)
with 24 launches, original native 50 Hz Path launch medians were 88.2
and 43.4 µs. The original ROS application transferred the same array
on 240/240 routed frames and 0/240 control frames. The publish interval
fell from 22.9–23.6 to 13.4–14.1 µs across those launches. End-to-end
delivery went in both directions. No general latency or parity claim.

[Variable-size replay](transparent/variation.csv) found reserve kept
capacity 4,096 after shrinking to one point, then one on the next
frame. A second simultaneous loan skipped speculation. Filling a
primed array on a different thread worked because it had enough
capacity. The ordinary route fell back on the same worker-thread fill.

The [separate flat-sequence patch](transparent/flat.patch) changes
only rmw_agnocast. The transport binary compared byte-for-byte equal
to verified and all 43 contracts passed. The [same replay](transparent/flat.csv)
now copied the first one-point sample into capacity one, then shared
the next one. The cap comparison uses the requested size because
generic introspection lacks a capacity accessor. This follow-up
has no independent timed measurements. Keep it for further work.
Neither experiment establishes zero-copy for all dynamic ROS messages.

### Decision on allocation isolation

Accept [same-thread allocation during an open loan](transparent/README.md#allocation-caveat)
as a documented caveat for further pilot evaluation. This reopens Route
as a candidate. Keeping unrelated allocations private remains a desirable
improvement. The default implementation is unchanged.

## Routed loan reliability

2026-12-26. The [Route prototype](transparent/README.md) on 3cc835e
needs a consumer-side rclcpp fix before further qualification. Keep both
changes experimental. The directory [stress](transparent/stress/README.md)
contains the exact build and guest commands. No production sources changed.

The isolated Clang 21 Release builds used the extended 3.0.0 guest
driver EC5AE9753A89A370697274E, stock 3.0.0 hook, 3 GiB RAM and four
vCPUs. The transport, RMW, rcl and rclcpp shared libraries compared
byte-for-byte equal across the original Route workspace and both stress
arms. The installed header and the rebuilt fixtures differ. Hash checks
passed for the recorded inputs. Minimum sampled host MemAvailable across
the main guest runs was 13.63 GiB. No host driver swap.

### Failure and correction

The first sparse allocator check was inconclusive because an optimized
one-byte allocation did not reliably exercise the hook. Calling through
a volatile function pointer and checking every allocated span made the
failure condition observable. The control then aborted on cancellation,
failed string growth, a failed second borrow and exception unwinding.
A termination backtrace resolved to the LoanedMessage destructor.
Even an unpublished loan with no failed application operation aborted.

The destructor constructed a named Logger before returning the loan.
That construction allocates while routing is still active. An exception
escaping the destructor terminates the process. Moving construction to
the error branch fixed the three original reproducers. The [tested patch](transparent/stress/logger.patch)
uses the named rcutils macro only on error, preserving the severity
guard and error reset. This also removes C++ logger construction on a
failed return. Logging backends may still allocate.

The exact upstream Rolling header from e116786d reproduced all four
aborts in a separate Lyrical overlay. [31d4d1ec](https://github.com/paulsohn/rclcpp/commit/31d4d1ec)
passed all nine guest cases and four existing Rolling loan tests in a
focused colcon build with Cyclone DDS. This was a header comparison,
not a full Rolling qualification.

### Results

* Both fixed runs passed all nine cases with identical input manifests.
  Per run, four threads resolved 4,096 overlapping loans across workers.
  Eight full-pool scenarios each completed 128 cycles with recovery.
  Direct sends preserved payload addresses. Private storage forced a
  clean rejection when copying had no space. Cross-thread completion
  cleared the origin and the next publish succeeded.
* Requiring equal sparse capacity on every iteration initially failed.
  At depth four the first recovery messages filled publisher history.
  In steady state the nested case rotated through a 160-byte range
  every five iterations. At depth one it alternated over 288 bytes.
  This is consistent with allocation placement and history rotation.
  The min/max range repeated over all three 32-cycle windows after
  warmup in each fixed run. No progressive loss was observed.
* Each fixed run retained 2,048 successive 256 KiB loaned messages across
  writer teardown, one at a time, and passed writer death, reader death
  and missing-pool checks. Pool cleanup took zero seconds at the script's
  resolution. With 1,536 MiB reserved inside the guest, three more runs
  of 2,048 writers passed alongside the native lifetime control.
* For surrounding regressions, reuse the Route stage's 43 passed
  contracts. From `build/transparent`, source `./env` and run
  `SOAK_SECONDS=60 ../../qualification/v3/vm "route-$mode" "$mode"`
  separately for reliability, pressure, gateway and soak. All passed.
  The gateway delivered 169/169, including recovery checks. The short
  coexistence rehearsal delivered 1,198/1,198 with 571 churn events,
  152 records and two injected crashes. These original fixtures do
  not establish that every message took the new publisher loan path.

Keep the existing same-thread allocation caveat. This round does not
measure latency or replace the eight-hour endurance test. Rebuild actual
consumers with the fixed header before either.

## Integration and qualification of routed loans

2026-12-26. Adopted the separately verified rclcpp destructor fix in
bf4f2c1. Isolated the transport and RMW candidate in
`experiment/v3-routed-loans` at 76caecb and beab007. No kernel, hook,
gateway protocol or public ROS interface changes.

The transport now owns an allocation scope that can end on any thread.
The RMW stores the scope and shared message in one map entry. Removing
the entry closes the scope before inspection or fallback. The writer
compiles an immutable field walk once and validates the finished object
outside the loan registry lock. The prototype's policy switch, separate
origin map and speculative sequence reservation are absent.

### Verification

Use the [reproduction steps](routing/README.md) with the earlier verified
workspace as a control. A sequential Release build with Clang 21 produced
a byte-identical librclcpp.so. Rebuilding the six ROS publishers and
checking the template dependency in each target was essential. Both ROS
arms use that same application build so their comparison excludes any
benefit of the logger change itself.

* The transport test and all 43 middleware contracts passed. All nine
  routed-loan stress cases passed with the integrated libraries. No
  capacity drift appeared after warmup, including concurrent handoff,
  failed second borrows and recovery from full-pool cancellation.
* The tests retained 2,048 successive loans across writer teardown and
  passed owner death, reader death and missing-pool recovery. With
  1,536 MiB reserved inside the guest, three additional 2,048-writer
  runs passed alongside the native lifetime check.
* The smoke run checked 12 frames per launch. Moving private storage,
  filling on a worker, clearing a sequence or supplying an empty vector
  with private capacity triggered copying. Worker publication of an
  already shared message and shrinking to one live element transferred
  the underlying storage. All checked nested addresses matched for
  ordinary routed planning messages.
* The four gateway contracts and the discovery and recovery cycle passed.
  The cycle delivered 173/173 and recorded 145 messages. A separate
  61-second coexistence rehearsal delivered 1,200/1,200 with the native
  client running, 572 churn events, 149 records and two injected crashes.
  This is a short check and does not qualify eight-hour endurance.

### Six-way comparison

[routing-measure-20261226-100409](routing/results.csv) ran from 10:04
to 10:16 JST after routing-smoke-20261226-100328. The 36 blocks
completed 372 launches and verified 22,320 frames. Minimum host
MemAvailable during timing was 15.21 GiB. Both endpoints ran the same
stack under the extended 3.0.0 module EC5AE9753A89A370697274E and the
stock hook. No host module change. The table uses medians of six
within-round ratios, with the candidate as numerator.

| Message and frequency | Delivery vs staged median / p95 | Total vs staged median / p95 | Delivery vs native median / p95 |
|---|---|---|---|
| Path 512 long, 10 Hz | 0.907 / 0.930 | 0.935 / 0.959 | 1.318 / 1.275 |
| Path 512 long, 50 Hz | 0.773 / 0.865 | 0.812 / 0.898 | 1.607 / 1.387 |
| Path 512 short, 50 Hz | 0.953 / 0.978 | 0.980 / 1.024 | 1.514 / 1.436 |
| PathWithLaneId 128, 50 Hz | 0.755 / 0.905 | 0.824 / 0.916 | 1.294 / 1.246 |
| PathWithLaneId 512, 50 Hz | 0.780 / 0.887 | 0.848 / 0.909 | 1.398 / 1.270 |
| Trajectory 128, 50 Hz | 0.972 / 0.898 | 0.991 / 0.936 | 1.318 / 1.256 |
| Trajectory 512, 50 Hz | 0.957 / 0.978 | 0.971 / 0.994 | 1.326 / 1.351 |

All 2,520 routed planning frames retained the primary array compared
with zero staged frames. Median publish time fell in all 42 comparisons.
For 512-point long Path at 50 Hz the median paired publish saving was
9.5 µs and preparation cost 2.3 µs more. For 512-point PathWithLaneId
the corresponding changes were 15.5 and 4.2 µs. Admission and callback
dispatch also moved, so only part of the delivery difference can be
attributed directly to copy elimination. The planning launch CPU ratios
were 0.989–1.000 versus staged, including startup and teardown.

Routed delivery beat Cyclone DDS and Zenoh on the aggregate median
and p95 for every planning case. The 1.20× native milestone was missed
on both metrics in all seven cases. Even the split native client on
the new transport versus the previous transport varied from 0.72× to
1.45× on planning delivery medians. The experiment cannot resolve a
small native transport penalty. Do not use the faster publish interval
as a claim of native parity.

The 4 MiB image uses a separate path. The ordinary delivery ratios
versus staged were 1.017 / 0.936 and the shared view 1.040 / 1.079.
The view preserved the same storage after its first frame. Ordinary
image delivery remained 3.36× / 3.20× native. The view's median
availability was 107.4 µs, compared with 255.8 µs for ordinary delivery.

### Small-message repeat and decision

The main run showed delivery medians of 1.137× staged on scalar and
1.105× on IMU. The [adjacent repeat](routing/repeat.csv) added 72
launches, alternating the order of 12 pairs at 50 Hz. Scalar delivery
median / p95 was 1.042 / 1.030 and IMU was 1.091 / 0.926. Each won
six median comparisons. The median IMU preparation cost increased by
2.21 µs in paired differences and rose in 11 of 12 pairs. The direction
of the delivery penalty is less certain. Short-string Path improved
publish time in all 12 pairs but total median / p95 was 0.995 / 0.970.
The primary array still transferred in every routed short-string frame.

Keep routing as a candidate. The strongest case is avoiding copies of
many nested allocations. It does not close the native delivery gap.
For layouts containing only strings and fixed fields, shared allocation
may add borrow cost without saving a heap allocation for short strings.
The next comparison should isolate that cost using the same generated
layout with short and long strings, keeping private-storage fallback and
cross-thread cleanup intact. Avoid a message-specific policy.

## 2026-12-26 — Separating shared loan preparation from callback delivery

The [procedure](latency/README.md) and [six-round summary](latency/summary.csv)
use the routed checkout at `dc25ca3`, extended 3.0.0 driver
`EC5AE9753A89A370697274E`, stock hook and serial Release colcon builds.
All source changes for timing were confined to disposable build trees.
The first pass used latency-smoke-20261226-102645 and
latency-measure-20261226-102721. The second used
latency-detail-smoke-20261226-103827 and latency-detail-measure-20261226-103834.
The latter smoke check corrected a probe assumption. A shared loan with
routing disabled still acquires its root on borrow. For a private long
string it also acquires a second root on publish. Both events are checked.

The two passes verified 318 and 72 timed launches, respectively, with all
23,400 messages delivered in order. The subscriber checked contents and
retained the previous message. The probes compared both outer and payload
addresses. Minimum sampled available memory during timing was 15.16 GiB
or more. No swap was enabled. This was a single idle reader on the laptop.
The measured absolute times were sensitive to scheduling. For instance
the untraced routed nine-byte IMU preparation medians ranged from 2.84 to
11.71 µs. Use the alternating publisher to estimate small differences.

### Short strings

Each length had 108 matched triplets across six launches. In every one of
the 36 launch medians preparation took longer with the shared root. These
are signed differences in µs, routed minus staged.

| IMU label bytes | Prepare | Publish to source stamp | Start to source stamp |
| ---: | ---: | ---: | ---: |
| 0 | 2.98 | -1.85 | 1.16 |
| 9 | 2.53 | -1.89 | 0.42 |
| 15 | 2.93 | -1.59 | 0.88 |
| 16 | 3.03 | -1.62 | 0.44 |
| 80 | 2.69 | -1.56 | 0.79 |
| 4096 | 2.00 | -2.01 | -0.05 |

The label stayed inside the IMU through 15 bytes on this build. Moving
from 15 to 16 bytes changed storage with little change to the penalty.
For nine bytes, constructing the shared root and initializing the message
added 1.46 µs. Closing the initial allocation scope and registering the
loan added 0.98 µs. Filling it saved 0.06 µs. With the same shared root,
enabling routing during fill changed preparation by just −0.04 µs.
The medians of separate intervals do not sum to a median of differences.

Staging defers shared allocation until publish. The paired excess to the
source stamp was only 0.42 µs for nine bytes. Total latency differences
changed sign across rounds. Keep the generic routing policy. Disabling
allocation routing did not recover the borrow cost and forced a copy
above the inline limit. A new publisher experiment should target shared
root allocation and outstanding-loan registration together, with a budget
for retained memory and the existing cross-thread lifetime tests.

### Notification and dispatch

The default allows a worker and an eligible waiting executor to compete.
For Path the executor admitted 118 of 300 measured frames. The worker
admitted the other 182. The following are medians in µs from the first
trace pass. Delivery spans publish entry through callback entry.

| Path, 512 poses | Queue to wait return | Wait return to take | Delivery | Delivery p95 |
| --- | ---: | ---: | ---: | ---: |
| Default, standalone CIE | 15.03 | 15.50 | 118.54 | 159.96 |
| Worker alone, CIE | 32.38 | 16.55 | 155.20 | 196.72 |
| Direct polling, CIE | 7.14 | 15.47 | 142.81 | 157.55 |
| Default, single-threaded ROS | 9.31 | 9.22 | 91.86 | 144.77 |

Across scalar, IMU and Path, direct polling shortened the queue-to-wait
interval in 17 of 18 comparisons yet improved delivery median in only
nine. Worker-only had a worse delivery p95 in 17 of 18. The single-thread
control won 12 of 18 delivery medians and 14 of 18 p95s. It also spent less
time before admission on Path. This small idle graph cannot establish an
executor preference under contention. Preserve independent acquisition.

The second trace compares the same transport operations in the split
native client and ROS. Path IPC publication took 16.92 / 16.82 µs
respectively. Entry to that operation through winning poll return took
52.38 / 55.10 µs, including scheduling. Receive and mapping took
16.80 / 15.54 µs. From mapping completion to callback entry the medians
were **1.50 / 42.36 µs** and p95s **1.78 / 57.36 µs**. The median gap in
that last interval also appeared on scalar (1.22 / 38.17 µs) and IMU
(1.32 / 40.02 µs). Earlier intervals can offset part of it. These
instrumented spans are diagnostic and do not replace the untraced results.

For Path, ROS took 14.94 µs from admission to wait return and 15.79 µs
from there to entering the RMW take. The latter included wait-set return
(5.18), guard handling (1.52), executable selection (2.65), starting the
subscription (0.94), setting up the loan path (3.47) and entering via rcl
(1.73). The RMW take itself took 1.60 µs. Establishing the shared owner
after the rcl call took 0.27 µs. Final handler dispatch took 2.49 µs.
The sender also spent 14.30 µs before IPC versus 1.09 µs natively,
including a layout walk that must still reject private storage.

Prioritize the common wait-set and pre-take path, measuring each change
against both ROS executors. Preserve callback group selection, guard and
shutdown handling and retained loan ownership. Keep the publisher layout
walk as a separate target. Neither removing shared ownership nor forcing
a single polling mode is supported by these results.

## 2026-12-26 — CIE and EventsCBGExecutor dispatch

Starting from `66573bd`, the [dispatch procedure](dispatch/README.md)
compares a receiver-only rclcpp candidate over routed Agnocast, Cyclone
DDS and Zenoh. All use the same ROS application at 50 Hz. The second
executor is one-worker EventsCBGExecutor. Standalone CIE uses a wait
set. EventsCBGExecutor goes straight from its scheduler to subscription
execution. Never credit an event-executor gain to a wait-set change.

### Does the ROS improvement transfer?

The ROS candidate avoids locking the executor notify waitable if rcl
cleared every guard, defers diagnostic name lookup, and moves two shared
references during subscription selection. There are no API changes.
rcl only supplied timestamps. Its readiness filtering took 0.58–0.76 µs
in the baseline medians. Keep its validation, timers and error handling.

[Separate binaries and alternating controls](dispatch/results.csv).
For each middleware, take the median of 12 paired differences across two
messages and six rounds. Positive savings in the table mean reduced time
in µs. The columns use different comparisons and must not be added.

| Middleware | CIE wait to take, combined patch | Guard check alone | CIE wait to take, guard only | Name lookup, CIE / EventsCBG |
| --- | ---: | ---: | ---: | ---: |
| rmw_agnocast | 1.23 | 0.73 | 0.41 | 0.07 / 0.05 |
| Cyclone DDS | 1.96 | 0.75 | 0.21 | 0.22 / 0.15 |
| Zenoh | 2.49 | 0.68 | 0.35 | 0.19 / 0.19 |

The combined patch reduced the CIE wait-to-take median in 31/36 pairs.
The stronger control switches the guard and name changes independently
within one process. The guard interval improved in 36/36 launch medians
and the wider wait-to-take interval in 32/36. Selection often took
slightly longer afterward. The name column measures the interval from
subscription execution to entry into rcl. It excludes service and client
performance. Pointer moves were common to the alternating arms.

Host variation can easily overwhelm this saving. For example, the first
Cyclone IMU pair went from 203 to 94 µs in delivery, and its guard interval
changed by only 1.26 µs. The combined patch improved CIE delivery medians
in 22/36 pairs. There is no dependable end-to-end speedup or reason to
change the recommended executor on this basis. Keep the guard change as
a small general candidate. Assess larger sets of guards, active guard
traffic and general ROS executor tests before proposing it upstream.

### Can the worker handoff improve?

Both RMW experiments preserve independent acquisition. They change only
the receiver's wait.cpp. The ordinary CIE results use adjacent launches.
Numbers are paired changes in µs. Negative means faster.

| Change | Message | Admission to wait return | Delivery | Lower delivery median |
| --- | --- | ---: | ---: | ---: |
| Defer token read | IMU | −6.65 | −21.80 | 5/6 |
| Defer token read | Path | +1.91 | +20.33 | 2/6 |
| Cache polling vectors | IMU | +11.19 | +4.55 | 3/6 |
| Cache polling vectors | Path | +0.45 | +24.28 | 2/6 |

Polling buffer reuse had a median delivery change of +11.66 µs across the
12 CIE pairs. The event control, which never ran the modified wait path,
shifted by +11.52 µs. These observations cannot attribute the shift to
the code. Caching also holds the largest vector capacities until wait-set
destruction.

[Two](dispatch/signal.csv) [runs](dispatch/signal-repeat.csv) held the
binary fixed and alternated both wake changes independently. The last
poll showed only the notification descriptor in 370/576 and 418/576
frames. This classification does not identify the writer. Other outcomes
can include time spent receiving from a route. Keep them separate.

For each control, match medians within a launch holding the other bit
fixed, requiring at least two observations per cell. The following
numbers are medians of paired changes for those notification-only
returns in µs. Counts show improvements among the 21 eligible pairs in
each pass. Two pairs can share the same launch.

| Deferring the read | First | Repeat |
| --- | ---: | ---: |
| Last poll to wait return | −4.10 (21) | −4.05 (21) |
| Admission to wait return | −4.20 (20) | −4.34 (20) |
| Admission to callback | −4.32 (17) | −3.61 (19) |
| Publish to callback | −2.24 (11) | −2.82 (11) |

This isolates a real saving on a particular return path. It does not
establish a 4 µs delivery improvement. The optimization moves work off
the callback path by letting the next blocking registration clear the
token, a step it already performs. It also avoids scanning inactive
routes. The contrast cannot separate these two effects. If readiness
is stale, the original read, acquisition and recheck still run. Before
adoption exercise competing readers with stale wakes, guard and timeout
races, bursts, and repeated changes of the wait set. Retain this as the
leading RMW candidate. Reusing the vectors saved only 0.78 and 0.75 µs
after a lone notification and has a memory cost. Set it aside.

### Without internal timing probes

[Uninstrumented delivery](dispatch/clean.csv) compares the integrated
receiver to the ROS changes, plus deferred read on Agnocast. The sender
stays fixed. Each entry is the median of 12 paired delivery changes
across IMU and Path in µs. Counts show how many pairs improved.

| Stack | CIE median | CIE p95 | EventsCBG median | EventsCBG p95 |
| --- | ---: | ---: | ---: | ---: |
| rmw_agnocast | +8.72 (5) | −0.40 (6) | −2.97 (6) | +14.07 (4) |
| Cyclone DDS | −5.48 (8) | −3.81 (8) | +3.55 (6) | +5.70 (5) |
| Zenoh | −4.19 (7) | +2.45 (5) | −7.26 (7) | −7.47 (6) |

The first Agnocast CIE Path result deserves particular attention. Its
median increased by 19.86 µs, close to the traced deferred-read result.
Between source timestamp and queue admission the paired median increased
by 8.28 µs. Admission to callback increased by 3.63 µs. Baseline delivery
medians ranged from 60.6 to 158.0 µs. These intervals need separate
comparisons because a slow admission can change who wakes and when.

The [Agnocast repeat](dispatch/confirm.csv) used the same binary hashes
and a fresh smoke check. The runner gained a selector to skip the other
two stacks. On CIE the Path delivery median increased again (+11.63 µs,
only 2/6 pairs faster in each pass). The source-to-admission interval
increased by 10.71 µs. Admission to callback changed by −0.27 µs.
Delivery p95 changed by −5.43 µs. IMU delivery improved on both passes
(−4.21 and −28.93 µs). The aggregate CIE median therefore reversed sign.
EventsCBGExecutor p95 rose again (+19.27 µs across IMU and Path).
This executor bypasses the changed wait logic.

Do not adopt the combination. The per-wake saving is reproducible, but
the repeated Path slowdown begins before the deferred read can run on
that sample. Scheduling, previous-cycle work and which receiver wins
remain possible explanations. Compare a no-change pair and deferred read
alone on Path with balanced placement, recording the winning thread and
its CPU. Check the event executor independently with the ROS patch alone.

### Validation scope

Release builds used sequential colcon and Clang 21 at `-O3`. Each
uninstrumented variant separately passed 43/43 required contracts in a
fresh guest (129 checks). This covered the combined ROS changes, deferred
read alone and vector reuse alone. No public headers changed. Comparing
`nm -D --defined-only` names for strong text and data symbols (T, D, B)
against the integrated libraries showed no differences.

All 528 timed launches delivered 31,680 ordered messages including warmup,
with payload and retention checks. Only complete campaigns count. An
earlier incomplete reuse campaign was discarded after a report script
named signal.py shadowed Python's signal module. The rerun used
report_signal.py and a fresh smoke check. The host used the extended 3.0.0
driver `EC5AE9753A89A370697274E` and the stock hook. Available memory
remained above 15 GiB in the five-second samples, with swap disabled.

These are single-subscription experiments. They do not qualify a loaded
Autoware graph, replace upstream executor tests or demonstrate native
parity. The patches remain in qualification only.

## 2026-12-26 — Path delivery with fixed CPU placement

The previous two unpinned CIE comparisons showed 19.86 and 11.63 µs
higher median delivery with the combined patch. To investigate, keep
the publisher binary, routed loans, 512 poses, 50 Hz and 60-frame
launches from `b17cdc9`. Use the [placement procedure](dispatch/placement/README.md)
to pin the publisher and receiver, rotate physical cores on two L3 groups,
and compare against a second copy of the same baseline. The first ten
frames warm up each paired launch.

### Paired launches

[Per-launch data](dispatch/placement/results.csv) give the following
median changes in µs across eight rounds per configuration. Negative
means faster. The identical-binary column is the median absolute
difference in delivery between the two baseline launches.

| CIE configuration | Identical binaries | rclcpp only | Deferred read only | Both | Both p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original binaries, CPU 4 publisher | 13.71 | +1.68 | +4.11 | −1.83 | −7.50 |
| Original binaries, CPU 10 publisher | 1.87 | +18.11 | +14.30 | +19.69 | +4.76 |
| Traced, separate receiver cores | 6.70 | +1.59 | −9.28 | −20.69 | −13.37 |
| Traced, one receiver core | 14.48 | +8.28 | −5.58 | +13.19 | −0.50 |

On separate cores, workers won 317/400 baseline admissions and 277/400
with the combined patch. The source-to-admission interval shifted by
−13.60 µs. On one core the worker won 277 and 274 respectively. The
combined patch added 12.33 µs before admission, while a second launch of
the unchanged baseline added 11.06 µs over that interval. The initial
slowdown can recur, but identical binaries also show shifts of that size.
The earlier unpinned runs did not retain CPU assignments. We cannot
reconstruct their cause from pinned launches.

The mirrored uninstrumented run also reproduced the slowdown. With the
publisher on CPU 10, the combined candidate took 15.17 µs longer from
source timestamp to admission but 3.82 µs less from admission to callback.
Median baseline delivery with the publisher and receiver sharing L3
versus crossing L3 was 115.45 versus 147.90 µs on CPU 4, and 123.42
versus 131.46 µs on CPU 10. The traced same-core run reversed this
ordering. Affinity alone does not isolate cache effects.

One clue comes from the unchanged publisher. Writer::send stamps each
message before calling the IPC publisher. Compare paired changes in
publish entry to stamp against changes in stamp to admission, across 32
blocks. Pearson correlation was 0.913 between duplicate baseline launches
and 0.921 comparing both changes to baseline. The receiver cannot delay
that sample's pre-send work by deferring a later read. This pattern is
consistent with varying host conditions, including CPU power state,
which was neither fixed nor measured. It cannot establish a specific
power or scheduler mechanism. Keep all launches in the comparison.

EventsCBGExecutor bypassed rmw_wait. The rclcpp change alone shifted its
delivery median by −1.29 and −0.39 µs in the original and mirrored runs.
The corresponding p95 changes were −2.77 and −5.57 µs. The traced
separate-core and same-core median changes had opposite signs.

### Within the same CIE thread

Use a single diagnostic RMW and change the read policy between frames.
Each of 32 launches covers both policies and all four combinations with
the previous frame's policy. Compare the current frame holding that
previous policy fixed. Repeat on integrated and candidate rclcpp.
The [per-launch contrasts](dispatch/placement/cross.csv) cover 16 launches
per layout. Values are median changes in µs, with faster launches in
parentheses. The last-poll row is conditional. Other rows cover all
selected frames, including those on which no read could be deferred.

| Interval | One receiver core | Separate receiver cores |
| --- | ---: | ---: |
| Last poll to wait return, lone notification | −1.92 (16) | −4.03 (16) |
| Queue to wait return | −1.34 (13) | −3.79 (16) |
| Queue to callback | −1.57 (14) | −3.54 (16) |
| Delivery | −1.65 (9) | −1.74 (11) |
| Delivery p95 | −0.43 (9) | −4.75 (11) |
| Following frame's delivery | −0.83 (9) | +0.65 (6) |

The policy deferred 274/384 reads with both receivers on one core and
306/384 on separate cores. Counts here refer to frames assigned to the
candidate. Each p95 uses just 24 samples per policy, so treat it as
exploratory. Next-frame p95 changed by +1.31 and +1.35 µs. There is no
evidence of a next-frame cost on the scale of the earlier slowdown.
A continuous policy under load could behave differently.

### Decision and checks

Keep the deferred read as a separate candidate for burst, stale
notification, guard and timeout tests. It consistently shortens
dispatch on separate cores. Do not promote the combination or mandate
an affinity policy. The launch-level slowdown is real in some runs
but does not consistently follow the changed wait path.

All five smoke and measurement series passed. The 256 timed launches
delivered 15,360 ordered samples including warmup with payload,
retention and shared-address checks. The lowest sampled available
memory was 15.16 GiB. The driver remained `EC5AE9753A89A370697274E`
with the stock hook. Only disposable colcon builds loaded probes.
No pilot source or public interface changed.

## 2026-12-26 — Deferred notification read under contention

Starting at `799ba6c`, test only the [deferred read](dispatch/wake.patch)
against integrated routed loans. Leave the rclcpp and vector reuse
candidates out. Both builds already passed all 43 required contracts.
The existing poll test selects a direct reader and its shared-reader
check waits on two subscriptions. Neither forces the single ordinary
reader branch. The [new fixture and commands](notification/README.md)
use a registration barrier and observe the eventfd without draining it.

The final qualification used four fresh 3 GiB guests in baseline,
candidate, candidate, baseline order. Each ran three processes with
four, one and four allowed CPUs. Both arms ran the same Clang 21
Release probe. The installed RMW SHA-256 prefixes were `170dc7e39413`
and `bcc4487748ae`. The extended 3.0.0 driver was
`EC5AE9753A89A370697274E` with the stock hook.

| Check, summed across six processes per arm | Baseline | Deferred read |
| --- | ---: | ---: |
| Readable token after a lone guard | 0/384 | 384/384 |
| Wait-set reuse cycles without false readiness | 384 | 384 |
| Unrelated-guard timeout checks | 192 | 192 |
| Two waiters, one successful take | 768 | 768 |
| Contended two-message pairs completed | 768 | 768 |
| Timeout won the publication race | 756/1,536 | 753/1,536 |
| Ordered burst messages received | 24,576 | 24,576 |
| Wait sets retired without descriptor growth | 384 | 384 |
| Indefinitely blocked waits released at shutdown | 12 | 12 |

Each timeout race delivered its sample exactly once. In one immediate
consumer race a successful candidate wait was followed by an empty
take. The other consumer had taken the sample. Retrying delivered the
second sample without another publication. No count or order failures
occurred. All guest manifests and post-exit pool checks passed.

The complete candidate workspace separately passed 2,048 writer
lifetimes, publisher and reader death and missing-pool handling.
With 1,536 MiB reserved, three more 2,048-writer passes and three native
lifetime checks passed. A 61-second rehearsal delivered 1,199/1,199
samples with 571 churn events, 152 records and two injected crashes
while the native pair progressed. Minimum sampled host MemAvailable
during these builds and runs was 13.59 GiB.

The focused reliability checks support accepting the deferred read
independently. The context lock still guards readiness. The next
blocking registration already drains the token and rechecks predicates
before sleeping. Keep that invariant if the wait path changes. No
production code changed here. This does not qualify the combined ROS
candidate, sustained load, or an eight-hour run. For the next quiet
window compare the same pinned binaries under automatic and bounded CPU
frequency policies, recording actual frequencies and idle-state counters
for the publisher and both receiver cores. Do not infer a fixed clock
from requested limits alone.

## 2026-12-26 — Adopt the deferred notification read independently

Apply only [wake.patch](dispatch/wake.patch) from `ed04333` to
`src/rmw_agnocast/src/wait.cpp`. Keep the old integrated workspace as
the before control. The [dispatch](dispatch/README.md) and
[notification](notification/README.md) staging scripts use that earlier
checkout. To reproduce the adoption check, copy `build/integrated/ws`
to `build/adopted-wake/ws` with `cp -a --reflink=auto`. Copy the
`build`, `compile` and `env` files from `build/dispatch-wake` to the
new directory. Replace only the workspace wait.cpp with the adopted
source. From the repository root run these commands.

```bash
q=$PWD/qualification/v3
cd build/adopted-wake
diff -qr ../../src/rmw_agnocast ws/src/rmw_agnocast
bash build
cmp ws/install/rmw_agnocast/lib/librmw_agnocast.so ../dispatch-wake/ws/install/rmw_agnocast/lib/librmw_agnocast.so
source ./env
"$q/vm" contracts rmw
```

The rebuilt Release library matched the qualified binary byte for byte
(SHA-256 prefix `bcc4487748ae`). The installed rcl, rclcpp and transport
trees matched the integrated control. The fresh guest passed the
transport check and 43/43 contracts. No vector caching, executor,
public API, kernel or heap hook changes were included.

## 2026-12-26 — Does CPU frequency explain the Path slowdown?

Use the [power procedure](power/README.md) at `b91bd0e` with the same
integrated and adopted libraries. The [rounds](power/results.csv)
cover four automatic, eight limited and four restored blocks. All
128 timed launches delivered 7,680 samples including warmup. The
minimum sampled host MemAvailable was 15.14 GiB. The driver stayed
at EC5AE9753A89A370697274E. All six CPU policies returned to
1492514–5386028 kHz.

The 3.2 GHz request reduced the median publisher end snapshot from
3.64 to 2.91 GHz and the median active counter ratio from 1.500 to
1.217. Median C3 residency remained above 92% on the publisher. Across
the three constant-rate configurations the median absolute deviation
of launch delivery medians increased from 7.25 to 10.84 µs. This is a
mixed-workload dispersion measure, not a per-arm uncertainty estimate.

| Preceding interval, 35 ms minus 5 ms | Automatic | Limited |
| --- | ---: | ---: |
| Baseline delivery | +46.25 µs | +44.54 µs |
| Adopted delivery | +46.78 µs | +37.22 µs |
| Adopted pre-send | +4.71 µs | +4.59 µs |
| Adopted source to queue | +27.43 µs | +17.02 µs |
| Adopted queue to callback | +11.45 µs | +14.80 µs |

These are medians of within-launch differences. Longer gaps increased
median delivery in 31/32 comparisons. The largest spacing deviation
was 3.23 ms. Slower active clocks alone cannot explain the interval
effect. Aggregate idle residency is insufficient to assign it to C3.

At fixed 50 Hz with untraced CIE the adopted receiver's paired median
delivery changed by +8.53 µs automatic and +6.09 µs limited. Its p95
changed by +0.59 and −5.46 µs. On separate receiver cores the traced
queue-to-wait interval fell by 3.47 and 3.84 µs respectively. Even the
EventsCBG control moved by +4.51 µs in limited-policy median delivery.
Retain the local dispatch finding and avoid claiming a general delivery
improvement.

## 2026-12-26 — Does the interval penalty require C3?

Follow the [idle procedure](power/README.md#isolate-c3-residency) after
the frequency experiment. Keep automatic frequency and use the same
application, libraries, hook, driver and container. Match the eight
[intervention rounds](power/idle.csv) to the [four preceding controls](power/results.csv)
and four recovery rounds by launch order. The preceding controls also
appear in the frequency comparison. Count them only once.

All 96 additional launches delivered 5,760 samples, bringing the combined
total to 13,440 across 224 timed launches. Minimum sampled available
memory during the follow-up was 15.08 GiB. The helper restored C3 on
all six logical CPUs. The driver reference count returned to zero.
The three measured CPUs recorded zero C3 entries and zero C3 time
during all 64 intervention launches. In constant-rate tests the
publisher spent a median 98.14% in C2, up from 5.04%. The receiver
spent 97.81% in C2, up from 4.53%.

| Median paired change in µs | C3 allowed | C3 disabled |
| --- | ---: | ---: |
| Baseline delivery, 35 ms minus 5 ms | +46.44 | +39.66 |
| Adopted delivery, 35 ms minus 5 ms | +47.35 | +47.71 |
| Adopted source to queue, 35 ms minus 5 ms | +26.68 | +24.79 |
| Adopted queue to callback, 35 ms minus 5 ms | +9.45 | +10.63 |
| Fixed 50 Hz CIE delivery, adopted minus baseline | +0.31 | −2.41 |
| Fixed 50 Hz CIE delivery p95, adopted minus baseline | +1.52 | +3.23 |
| Split CIE queue to wait return, adopted minus baseline | −4.06 | −3.96 |

The adopted arm slowed after the longer gap in all 16 comparisons.
The [two-interval check](power/history.csv) shows delivery at 69.32
and 69.62 µs after 5 ms with C3 disabled, depending on the interval
one frame earlier. After 35 ms these values were 117.18 and 116.62 µs.
The largest spacing deviation in this comparison was 2.21 ms.
The observed penalty can occur without C3. The test leaves C2,
hardware power management and scheduling effects unresolved. Launch
snapshots cannot identify a per-message transition.

The local wait improvement persisted. At fixed rate, disabling C3
changed paired median delivery by −6.00 µs for adopted CIE, +6.93 µs
for adopted split CIE and −9.38 µs for the adopted EventsCBG control.
Keep default power policies. Before further middleware changes, separate
sender work, wakeup and acquisition under the alternating schedule.

## 2026-12-26 — Native Path sensitivity to the same 5 and 35 ms gaps

Use the [native interval procedure](power/native/README.md) on
`0ab7e29`. Each round includes coupled Agnocast 3.0.0 and the refactored
client with bundled CIE plus the adopted RMW with standalone CIE and
one-worker EventsCBGExecutor. The same fixture checks all 512 poses,
retained samples, addresses and CPU placement. The sender and receiver
in an arm use the same stack. The RMW now uses the adopted library on
both sides. Keep the extended driver, stock heap hook, automatic CPU
frequency and C3 enabled throughout.

The [first series](power/native/results.csv) used the original coupled
library against the Lyrical underlay. After 5 and 35 ms the medians
were 43.32 and 75.45 µs for native, 41.34 and 73.70 µs for the
refactored client, 64.02 and 113.80 µs for RMW CIE, and 65.13 and
118.99 µs for RMW EventsCBG. The paired interval penalty increased
by 17.87 µs for RMW CIE relative to coupled. The median of their
within-round slowdown ratios was 1.015. The absolute increase was
larger while the proportional increase was similar.

For the [matched repeat](power/native/matched.csv), rebuild the native
Path fixture with the paired-coupled workspace. Verify byte-identical
rcl and rclcpp libraries across all arms. In both series the RMW used
`bcc4487748ae`, the split transport used `53aa8366b3dd` and the
driver stayed at `EC5AE9753A89A370697274E`. All 128 timed launches
passed with 7,680 ordered samples including warmup and 6,144 measured
samples. Minimum observed MemAvailable was 15.05 GiB. Worst start
spacing errors were 1.95 and 2.65 ms respectively. Keep all frames
in the prespecified measurement window.

| Matched delivery in µs | 5 ms median / p95 | 35 ms median / p95 | Paired median change | 35/5 factor |
| --- | ---: | ---: | ---: | ---: |
| Coupled native | 43.44 / 89.88 | 78.38 / 91.60 | +29.50 | 1.683 |
| Refactored native | 43.16 / 88.81 | 73.02 / 90.84 | +28.76 | 1.688 |
| RMW CIE | 67.96 / 134.47 | 113.91 / 138.23 | +49.62 | 1.732 |
| RMW EventsCBG | 66.14 / 136.42 | 119.72 / 141.43 | +55.32 | 1.860 |

Each column takes the median across 16 launches. Compute differences
and ratios within each launch first. With 24 observations per gap, p95
uses the second slowest sample. Treat tail estimates as exploratory.

The coupled client slowed in 15/16 rounds in each series. With identical
ROS libraries, RMW CIE paid a larger interval penalty in 14/16 rounds
with a paired excess of 20.12 µs. Its paired delivery ratios to native
were 1.414 and 1.462 at 5 and 35 ms. The p95 ratios were 1.498 and
1.499. Both missed the 1.20 milestone for this pinned workload.
The paired proportional slowdown relative to native was 1.047. Switching
to EventsCBG did not remove the excess. The refactored native client
on the same split transport as the RMW stayed near coupled delivery
at both intervals (0.985 median ratio at each).

A longer interval hurts native delivery too. These measurements cannot
identify a common cause or assign the additional RMW cost to the OS.
The publisher call itself took 8.07 µs longer on native and 14.41 µs
longer on RMW CIE after the longer interval. The call overlaps receiver
work. Preparation is outside delivery. Separate sender and receiver
events at equivalent transport boundaries before attributing the gap
to acquisition, scheduling or callback dispatch.

## 2026-12-26 — Compare both ROS executors with the refactored native client

Use the [transport timeline procedure](power/transport/README.md) on
`03ef3ad` plus the benchmark changes here. This controls for the transport
implementation, payload, host policy, ROS library overlays and CPU
placement. Use separate untraced launches for each traced stack.
Compare spacing within a process and each client within the same round.
All times below are µs. Preparation precedes publish entry.

In the [full trace](power/transport/results.csv), the adopted ROS CIE
path was slower than native both before entering the IPC publish call
and after mapping in 12/12 paired medians at both gaps. Below are
**arithmetic mean differences** (ROS CIE minus native) over the same
288 measured frames per stack per gap. These spans partition delivery.

| Preceding gap | Before IPC | IPC entry to poll return | Receive setup | Receive and map | Map to callback | Delivery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 ms | +9.57 | −1.38 | −5.51 | −0.38 | +23.18 | +25.48 |
| 35 ms | +12.39 | −0.95 | −8.02 | −0.30 | +31.64 | +34.75 |

The receiver's poll return includes publisher work and scheduler delay.
The public publish call overlaps part of the receive path. Avoid adding
its duration again. Native spends more time preparing the receive before
mapping, partially offsetting ROS overhead elsewhere.

| Full trace, median of launch medians | 5 ms | 35 ms |
| --- | ---: | ---: |
| Native mapping completion to callback | 0.56 | 1.26 |
| CIE mapping completion to callback | 18.69 | 30.62 |
| CIE mapping completion to queue | 2.36 | 5.30 |
| CIE queue to take | 14.51 | 19.77 |
| CIE queue to wait return | 9.86 | 9.47 |
| CIE wait return to take | 3.99 | 15.46 |
| CIE successful take | 0.53 | 1.14 |
| CIE take completion to callback | 0.94 | 3.36 |

The two wait rows are subdivisions of queue to take. Separate medians
do not add. The CIE worker [won acquisition](power/transport/owners.csv)
in 236/288 short-gap frames and 176/288 long-gap frames. With at least
four frames per winner per launch, worker wins had longer queue-to-wait
medians in all 7 and 12 eligible pairs respectively (+9.69 and +12.19).
This is observational. The worker won less often after a long gap, and
the overall queue-to-wait median hardly changed. Forcing direct polling
would remove independent acquisition without addressing the observed
increase between wait return and take.

The full probes shifted paired delivery medians by +0.72/−0.59 on the
native client, +2.83/+2.87 on ROS CIE and +10.03/+6.54 on EventsCBG.
The CIE queue-to-callback shift using ordinary ROS timestamps was only
−0.13/+0.13. Use the untraced baselines to compare overall performance.

The [lighter repeat](power/transport/light.csv) removed RMW instrumentation
while retaining the common IPC probes and the same three untraced arms.
The paired shifts in overall median delivery were −0.05/+2.28 for
native, +1.04/−1.51 for CIE and −2.43/+4.15 for EventsCBG. The shift
in ROS queue-to-callback time stayed within 0.71 µs for both executors
at both gaps. No independent timing of the winning poll is available
on the lighter RMW path.

| Light series, 5 ms / 35 ms | Refactored native | ROS CIE | ROS EventsCBG |
| --- | ---: | ---: | ---: |
| Plain delivery median | 43.25 / 75.14 | 67.36 / 117.02 | 66.14 / 117.84 |
| Plain delivery p95 | 89.43 / 90.83 | 135.97 / 138.85 | 140.10 / 140.66 |
| Traced before IPC | 0.38 / 1.21 | 8.84 / 14.50 | 8.45 / 14.91 |
| Traced receive and map | 7.32 / 13.24 | 7.42 / 12.37 | 7.35 / 12.73 |
| Traced map to callback | 0.55 / 1.29 | 17.97 / 28.53 | 18.16 / 40.76 |
| Plain ROS queue to callback | — | 16.89 / 27.67 | 16.97 / 36.57 |

The paired median excess before IPC was +8.46/+13.38 for CIE. After
mapping it was +17.40/+27.22. EventsCBG also showed both differences.
Each difference was positive in 12/12 rounds per gap on both trace
levels. The common receive operation was within 1 µs of native in
paired medians. For the 35 ms gap the light CIE path also reached
receive earlier relative to IPC entry (−9.34). Keep these offsets when
assessing the potential benefit of an optimization.

Prioritize queue-to-take dispatch and measure the publisher's shared
storage checks separately. The pre-IPC span includes validation, loan
bookkeeping and ROS metadata. This trace does not isolate validation
cost. Keep ownership checks and independent acquisition. Neither a
change in driver nor special host tuning follows from this comparison.

All 144 timed launches passed across the two series. Each series measured
12 rounds × six launches × 48 frames after checking all 60 per launch,
for 8,640 delivered and 6,912 analyzed overall. Maximum schedule errors
were 1.55 and 1.83 ms. Minimum sampled available memory through build
and measurement was 14.83 GiB. The extended 3.0.0 driver remained
`EC5AE9753A89A370697274E`, idle at completion. The traced transport
was `334581ea3e9d` and the full traced RMW was `daa0b8658d23`.
The light series used the adopted RMW `bcc4487748ae` throughout.
The library compiler flags matched their controls. Only the disposable
builds included probes. This is a pinned single-hop Path diagnostic.

## 2026-12-26 — Sequential wait and shared storage validation on Path

Use the [qualification procedure](power/paths/README.md) on `1e7ac75`
with the experimental patches in this entry. Keep the deferred read,
independent acquisition, CPU placement, automatic frequency and idle
settings, and the refactored native client from the previous study.
No public ROS API, driver, heaphook or transport changes. Only isolated
colcon builds contain these candidates.

### Executor dispatch

Pass the three callbacks directly to the protected sequential wait
template and remove the loop that exits on every branch. Keep rebuild
and timeout accounting. These are paired changes in µs from the
[eight-round comparison](power/paths/results.csv). Negative is faster.

| Standalone CIE | Wait result creation, 5 / 35 ms | Wait return to take, 5 / 35 ms | Faster wait-to-take pairs, 5 / 35 ms |
| --- | ---: | ---: | ---: |
| rmw_agnocast | −0.22 / −0.90 | −0.21 / −0.77 | 7/8 and 8/8 |
| Cyclone DDS | −0.49 / −1.03 | −1.06 / −0.93 | 5/8 and 7/8 |
| Zenoh | −0.17 / −0.89 | +0.22 / −0.72 | 4/8 and 8/8 |

The long-gap wait interval improved across the three implementations.
Whole delivery varied even on EventsCBGExecutor, which bypasses the
changed path. The clean RMW CIE wait-only arm improved paired delivery
medians by 3.23 and 3.66 µs, with p95 changes of +1.76 and −2.27 µs.
Do not attribute the entire change to the wait template. Keep this
candidate separate pending broader rclcpp coverage and rebuild testing.

### Publisher

Compile offsets through inline submessages once and avoid a recursive
walk per element when the only remaining check is one scalar string.
This depends on the introspected layout, with no message name checks.
Continue checking each live string and its capacity on every publish.
Never reuse a prior instance's eligibility.

With equal probes on both publishers, validation accounted for 88% and
74% of the median pre-send interval after the two gaps. The paired
validation reduction was 3.57 and 3.85 µs, lower in 8/8 rounds for
both. Independent clean launches saved 4.53 and 3.90 µs before the
source timestamp. In the [same publisher](power/paths/paired.csv)
the paired savings were 3.77 and 4.14 µs for CIE and 3.60 and 4.73 µs
for EventsCBG, lower in all 12 launches for each executor and gap.
Paired delivery improved in 11/12 and 7/12 CIE launches and 8/12 and
9/12 EventsCBG launches. Scheduling still matters downstream.

### Combined check and decision

The [untraced check](power/paths/combined.csv) uses the candidate RMW
at both endpoints and the candidate rclcpp on the receiver. Times
are µs from publish entry to callback. The first three numeric columns
show medians of per-launch delivery medians. Compute each delta and
ratio within a round first, then take its median.

| Executor, gap | Native | Current | Both | Paired change | Both / native | p95 ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CIE, 5 ms | 42.49 | 70.11 | 64.88 | −3.51 | 1.591 | 1.521 |
| CIE, 35 ms | 76.99 | 120.56 | 114.77 | −6.00 | 1.460 | 1.477 |
| EventsCBG, 5 ms | 42.49 | 74.34 | 61.89 | −3.10 | 1.505 | 1.504 |
| EventsCBG, 35 ms | 76.99 | 123.98 | 115.45 | −3.28 | 1.451 | 1.512 |

CIE delivery improved in 9/12 rounds per gap. EventsCBG improved
in 8/12 and 6/12. Mean changes over the same CIE frames break down
as −4.14/+0.29/+0.33 µs after 5 ms and −4.38/−1.70/−0.91 µs after
35 ms for publisher, source timestamp to queue admission and queue
to callback respectively. Most repeatable savings precede send.
Neither executor met 1.20× native on this diagnostic. Revisit the
independent receiver's handoff and ready-entity selection before
broadening the ROS patch. Prioritize the publisher plan for further
qualification on additional layouts. Both remain experiments.

Each clean variant passed all 43 required RMW contracts independently.
Both publisher arms copied all nine private-string frames and returned
to shared root and vector addresses on all three recovery frames.
All eight focused wait tests passed on Cyclone DDS with the fixture
substitution documented in the procedure. These checks do not replace
a complete rclcpp test suite.

The independent, within-publisher and combined studies retained 152,
24 and 60 timed launches respectively. All 14,160 frames passed the
application checks, with 11,328 used for timing. Replace the original
independent rounds 2–4 in full due to a concurrent filesystem search.
Maximum spacing errors were 0.99 ms in the retained independent runs
and 2.92 ms in the combined runs. Only two combined groups exceeded
1 ms, both on EventsCBG. As a sensitivity check, excluding intervals
more than 1 ms from their requested gap left the reported paired
delivery changes and win counts unchanged. Retain every measured
frame in the tables. Minimum sampled host memory available was
14.76 GiB. Extended driver `EC5AE9753A89A370697274E` was idle at exit.
Clean layout library `37f6b41d9532`, clean rclcpp `6538bd2d2654`,
native executable `3799c08114a3`.

### Sequential wait portability check

Reused the clean candidate and the eight focused tests from `434a468`.
In the same Lyrical image with the built `path-wait-check/ws/install`
mounted read-only at `/ws/install`, source the ROS and workspace setups.
Use domain 173, an isolated network, a 2 GiB limit, a local Zenoh router
and the loopback Cyclone configuration from [check-wait](power/paths/check-wait).
Verify the probe resolves `/ws/install/rclcpp/lib/librclcpp.so`.

```bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
timeout 45 /ws/install/wait_check/bin/wait_probe --gtest_repeat=10
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
timeout 45 /ws/install/wait_check/bin/wait_probe --gtest_repeat=10
```

Both passed 10/10 repetitions of all eight tests. This covers ordinary
and static wait-set behavior, including repeated guard triggers after
timeouts. The check does not exercise shutdown races, live executor
graph changes or concurrent callbacks under sustained load.

## 2026-12-26 — Qualify and adopt publisher validation and sequential waiting

Adopt the two changes independently in the v3 pilot. See the
[qualification procedure](power/paths/qualification/README.md).
The pre-send saving is reproducible across the two executors. The
sequential wait benefit is smaller and depends on the interval. Keep
the paired performance results above and their 1.20× miss. These checks
do not claim another performance improvement.

- `9ae6af1` compiles inline offsets and checks single-string sequence
  elements directly. The new required contract uses four generated
  message types. It compares values and root identity on 12 private
  cases and 16 fully shared cases. Both the publisher-only and combined
  guests passed all 44 tests. The bounded range case uses move assignment
  because the generated bounded vector hides the base vector's member swap.
- `8192466` simplifies only the sequential policy. Both the pilot and
  Rolling include a static and dynamic wait-set reuse test. The formatter
  also required one space change on an existing callback declaration.
  There are no public wait API, thread-safe policy or driver changes.

The combined guest verified library hashes `37f6b41d9532` and
`6538bd2d2654` against the untraced comparison. All nine loan stress
modes, owner and reader loss and the intentionally missing pool passed.
Three pressure rounds completed with 1,536 MiB reserved in a 3 GiB guest.
The driver remained `EC5AE9753A89A370697274E`.

In the final three-backend check the original generated test message
was used. All eight wait-set tests passed ten times on each of Cyclone
DDS, Zenoh and rmw_agnocast. Across 96 separate processes, 1,920 live
node add/remove cycles delivered their timer callbacks. All single- and
two-thread executor shutdown trials completed, including shutdown with
a callback running. The previous eight-test run using a substituted
message type is excluded from these counts.

For the upstream port, Rolling rclcpp `e116786d` required
`rcl_timer_set_on_schedule_change_callback`, absent from the Lyrical
rcl headers. Overlaying upstream Rolling rcl `31ece5ef` resolved it.
The Lyrical underlay produced a const-qualification warning in Rolling
rcl's service implementation. All 267 tests from 11 selected executables
passed separately on Cyclone DDS and Zenoh. All six rclcpp lint targets
passed after supplying the XML schema locally. The wrapper skipped
cppcheck 2.19, so a separate explicit check covered both changed files.
This is a Rolling source overlay on a Lyrical underlay, with selected
tests rather than full distribution CI.

The final Lyrical replay ran 25 executables against each network backend.
Per backend, 325 passed, seven skipped explicitly upstream and none
failed. Six warmup cases are enabled only for the legacy EventsExecutor.
Its entity destruction case is disabled unconditionally in the test.
The earlier run before adding the reuse test passed 324 per backend
with the same skips. Minimum sampled host memory available was 13.49 GiB.
The host driver had zero references on completion.

## 2026-12-26 — Qualify client-side type-cache synchronization

The [procedure](client-cache/README.md) records the test environment,
lock boundaries, added probes and timing protocol. Keep this series on
experiment/v3-client-cache for review. It does not modify the driver,
transport, hook or public client API.

### Inputs and decisions

* Previous pilot 4b0e15d. Updated Lyrical sources in 332130e use
  ros2/rcl ca4e2190 (10.4.7) and ros2/rclcpp 53681ba3 (32.0.8 plus the
  busy-wait test fix). Use the upstream typed subscription loan owner
  from #3376 and callback cleanup. Retain the additional context
  lifetime, publisher shutdown, logger and sequential wait changes.
  Rebuild actions, lifecycle, components and consumers with the headers.
* Backport c8f54231 from sudarshan-sridhar/rclcpp to Lyrical. Its
  unchanged stress test uses 12 creators with 200 iterations each,
  executor traffic, service introspection changes and description queries.
  The diagnostic control without either lock lost type registrations.
  The old pilot and the unlocked control also hit a Cyclone DDS
  ddsi_fini type-library assertion. That assertion alone does not
  identify a cache race.
* The proposed deleter lookup returned the same fallback for two nodes.
  The public handle aliases NodeBase. After switching to an address
  registry, the retained-loan check passed, but the ordinary mutex still
  exceeded our 125 s bound on both network backends. Cyclone also
  timed out on a type query before the external termination signal.
  Capping introspection at 2,400 iterations in a diagnostic copy let the
  original guard sites complete on both. Keep the upstream test unchanged
  for qualification. With queued admission in 8f04c57 it passed four
  trials per backend, including three repetitions in a single process.
  The stress durations depend on how many times the unbounded toggler
  runs and are not throughput measurements.
* Agnocast initially rejected introspection. A disposable build omitting
  the error reset at rcl/service_event_publisher.c:75 exposed the actual
  publisher rejection. SystemDefaultsQoS uses KeepLast with the
  RMW_QOS_POLICY_DEPTH_SYSTEM_DEFAULT sentinel. Resolve it to the
  default profile depth for both reader and writer (6446689).
  The diagnostic edit is absent from the candidate.

### Reliability evidence

The Lyrical build used Clang 21 Release, colcon sequential, up to three
compiler jobs, 6 GiB containers without swap, and the matching extended
3.0.0 driver EC5AE9753A89A370697274E. Sampled host MemAvailable stayed
above 12 GiB. The final rcl, rclcpp and RMW library SHA-256 prefixes were
c9b9fa5cb80d, 2608795385e5 and d43693968444. The benchmark and guest
manifests rechecked successfully after the run.

* Run the [contract and isolated guest checks](power/paths/qualification/README.md)
  against the new install. All 44 contracts, nine loan stress modes,
  owner and reader loss, missing mapping and three pressure rounds with
  1,536 MiB reserved passed. No eight-hour soak was run.
* Repeat the eight wait-set tests ten times per backend. All passed.
  The single and multi-threaded executor checks passed 96 processes
  and 1,920 live add/remove cycles including shutdown with callbacks.
* The new node identity test passed five launches of the test case per
  backend. The native bridge wrapper and complete source-copy checks
  passed with 166, 144 and 147 successful lookups out of 300 on Agnocast,
  Cyclone DDS and Zenoh respectively. Each remaining response reported
  the expected absent type. Five Agnocast final releases retained the
  original message address, blocked under the guard and released the
  node on a different thread. Fifteen focused action construction,
  teardown, lifecycle transition and introspection cases passed on Agnocast.
* Each network RMW passed 617 selected tests across 48 executables.
  The seven explicit skips per backend were four executor warmups,
  legacy EventsExecutor entity destruction and two action feedback
  optimizations requiring content filtering. No Fast DDS RMW run.
  The [target list](client-cache/targets.txt) supplements the existing
  [executor launcher](power/paths/qualification/run-executors).
* GCC 15 Release with -g1 -fsanitize=thread -fno-omit-frame-pointer
  on rcl, rclcpp and the original stress test passed on both networks
  with TSAN_OPTIONS=halt_on_error=1:ignore_noninstrumented_modules=1.
  The unrestricted runs reported accesses within uninstrumented
  libddsc.so.11 and libzenohc.so. Their significance is unresolved.
  A preliminary partial build also reported a response handoff across
  uninstrumented C++ code. A writers-only scoped test passed even on
  the unlocked control, so sanitizer silence alone is weak evidence.
  Retry sanitizer startup only for an incompatible address layout
  before the test starts. No host address-layout settings were changed.

### Paired delivery check

The [main comparison](client-cache/paired.csv) contains six counterbalanced
rounds, 72 launches, 60 frames per launch on CPUs 4 and 5. Both arms used
identical 512-pose source and Clang 21 Release flags. Rebuild against the
corresponding pilot headers, use the matching client libraries and CIE,
and check mapped libraries, payload, order and Agnocast pointer identity.
The whole overlay changed between arms. Ratios below are median paired
new/old ratios, with the first number for median delivery and the second
for p95. Treat these as a regression screen on one laptop.

| Backend | Executor | 5 ms | 35 ms |
| --- | --- | --- | --- |
| rmw_agnocast | CIE | 1.019 / 1.013 | 0.992 / 0.982 |
| rmw_agnocast | EventsCBG | 1.001 / 0.987 | 0.957 / 0.980 |
| Cyclone DDS | CIE | 1.009 / 1.017 | 0.960 / 0.961 |
| Cyclone DDS | EventsCBG | 0.996 / 1.003 | 0.996 / 1.070 |
| Zenoh | CIE | 0.990 / 1.001 | 1.017 / 1.008 |
| Zenoh | EventsCBG | 0.988 / 1.003 | 1.000 / 1.000 |

The [ten-pair Cyclone EventsCBG follow-up](client-cache/repeat.csv)
gave 1.008 / 1.015 after 5 ms and 1.001 / 1.003 after 35 ms. Five of
ten 35 ms tails were slower. The earlier increase did not reproduce.
No consistent steady-state delivery regression was evident. This
does not bound CPU cost under simultaneous graph churn. The queue
wakes all waiters, and the registry adds a short global lookup.
[Feedback for the proposal author](client-cache/UPSTREAM.md) is a draft.

## 2026-12-26 — Drop the redundant subscription context capture

Starting from 9e12d74, remove the extra context from the subscription
handle deleter. Lyrical’s NodeBase returns an aliasing shared pointer to
the rcl node. Its owner already holds the context and destroys its node
handle before the context. The upstream typed loan deleter keeps the
subscription handle alive until it has returned the message. Keep the
node cache guard around rcl_subscription_fini.

Run the [private-context probes](client-cache/README.md) on the same
extended 3.0.0 setup as above. Rebuild the rclcpp library and probe
with Clang 21 Release in a separate copy of the qualified workspace.
Check the loaded library before each run. No headers changed.

| Subscription deleter | Normal | Shutdown before return | Weak subscription observer |
| --- | --- | --- | --- |
| Previous pilot, 2608795385e5 | Pass | Pass | Pass |
| Remove the context and node reset, d012cb79c88e | Pass | Pass | Node retained |
| Remove only the extra context, 6e56bad0f5f7 | 20/20 | 20/20 | 20/20 |

A weak observer can keep the control block and its deleter alive after
the C subscription has been finalized. Reset the captured node handle
at the end of the deleter. A separate ordinary subscription test on
unmodified Lyrical rcl ca4e2190 and rclcpp 53681ba3 reproduced the
delayed node release three times on Cyclone DDS. With just the reset,
all 21 subscription cases and ten repeats of the new test passed on
each of Cyclone DDS and Zenoh. This used no Agnocast device or loans.

The [48 client test binaries](client-cache/targets.txt) passed 618 cases
on each network backend, with the same seven explicit skips per backend.
This includes the distinct node lock test previously run separately.
The original retained-loan probe, 15 focused Agnocast cases and bridge
and type-description checks on all three backends passed. The
[executor and guest checks](power/paths/qualification/README.md) passed
the repeated wait-set tests, 96 churn processes, all 44 contracts,
nine loan stress modes, owner and reader loss and missing mapping.
The guest manifests matched after execution. No timing runs or soak
were needed for this ownership change.

## 2026-12-26 — Clean integration of the Lyrical client baseline

The tested source is 65a08ce on experiment/v3-client-cache. Start in an
empty workspace with `git archive 65a08ce src examples qualification`
extracted at the root. Follow [the split build](README.md#shared-transport)
and [reliability procedure](README.md#reliability-qualification), including
the lifetime fixture and offline XML catalog. The only build setting
changed in split-build and extra-build was to allow three compiler jobs
within one package at a time. Use Clang 21 Release, a 6 GiB container
without swap and Cyclone DDS. Build the [cache checks](client-cache/README.md)
against the resulting install. Run the configurator tests with
`ctest --test-dir build/agnocast_cie_thread_configurator --output-on-failure`.

The clean build linked both clients to the same transport. The RMW and
transport loaded without rcl, rclcpp, the native client or Cyclone DDS.
The native client, examples and gateway export worker resolved the new
rcl and rclcpp. Distribution rclpy loaded the overlay's rcl. The rcl,
RMW, transport and native client binaries matched the prior qualification.
All 91 rclcpp objects and the build-tree library matched as well. The
clean install removed the build RUNPATH, yielding bd9dff3ca9d9 for
librclcpp.so. Use the installed library for every integration check.

Use the extended 3.0.0 guest module EC5AE9753A89A370697274E and released
3.0.0 hook for all runs. The [guest runner](vm) modes were rmw, guest,
churn, tests, reliability, pressure, notification, gateway and a 60-second
soak. Build the [notification fixture](notification/README.md) in the
workspace as notification with notification-arm set to wake. In another
guest run the nine modes from [the routed stress fixture](transparent/stress/reliability.bash)
and the four cache checks. Compile stress.cpp as the route_tests stress
target following [the fixture build](transparent/stress/stage), using
the installed headers as shipped. Use the regular reliability guest for
crash.py. Keep each guest's input manifest and check the install tree
against a single SHA-256 manifest before and after the series.

* All 44 RMW contracts and 152 CIE configurator cases passed. The
  native suite passed 758 cases in 21 executables with the same five
  upstream #1263 timer skips. Native topics, both service responses and
  16,000 reader registrations passed. Destroying a native publisher
  with a loan held still grew shared RSS by 49,176 KiB between samples
  32 and 128, identical to the earlier split build. Neither native
  control without outstanding loans grew during that interval.
* The RMW's persistent reader used 5,252 KiB of shared RSS at writers
  256 and 2,048. Owner loss, reader loss and a missing pool passed.
  Three additional runs reserving 1,536 MiB in the guest grew by 4,
  256 and 4 KiB respectively over the same interval. Three notification
  rounds, nine stress modes, the three retained-loan cases and concurrent
  type lookup passed.
* Four gateway contracts, lifecycle, import, export, removal and
  rediscovery passed on Cyclone DDS loopback. The local stream delivered
  177/177. The independently checked MCAP window held 146 messages.
* The 61-second coexistence rehearsal delivered 1,199/1,199, completed
  569 churn operations, verified 161 MCAP records, recovered from two
  peer crashes and completed one route cycle. The native listener count
  advanced on every sample. All ten guest runs reported VM_PASS and
  all input and install checksums verified. Minimum sampled host
  MemAvailable was 13.22 GiB.

Adopt this overlay on rewrite/pilot5-v3. Evidence is under
`build/client-adoption`. These are functional checks on one laptop.
The full performance comparison and eight-hour endurance run remain
separate qualification steps.

## 2026-12-26 — Pilot 5 comprehensive replay at c798abf

All attempts finished at 17:17 JST. **Pilot 5 passed its functional checks.
The full cross-stack matrix had eight invalid road runs. The pilot did
not meet the 1.20× latency objective consistently.** Keep the current
revision as the comparison baseline. The eight-hour soak remains deferred.

### Scope and verification

The [per-round data](comprehensive-c798abf.csv) cover the Lyrical Release
build on one laptop with extended Agnocast 3.0.0 driver
`EC5AE9753A89A370697274E`. Both native clients used this same driver.
`coupled` is the upstream client and `native` the refactored one.
`route` is the CIE pilot in payload tests, `events` its one-worker
EventsCBG control and `p5` the pilot in graph tests. All graph arms used
the rebuilt crop and sync fixtures. The downstream road applications
used the existing common replay binaries. AC and display stayed on at
block checks, swap was off and minimum sampled MemAvailable was 13.46 GiB.

| Timed phase | Validated | Planned |
| --- | ---: | ---: |
| Payload launches | 528 | 528 |
| Recording trials | 24 | 24 |
| Pilot 5 graph blocks | 132 | 132 |
| Coupled native | 107 | 108 |
| Refactored native | 108 | 108 |
| Cyclone DDS | 101 | 108 |
| Zenoh | 108 | 108 |

The payload harness initially reused its round index in a driver check.
Exclude that attempt. The corrected run repeated the six smoke arms and
all six timed rounds. The graph campaign passed 32 smoke blocks. Its
original runner stopped at five failed controls. The queued continuation
ran the 272 untouched blocks. The combined log matches all 564 planned
jobs in order, once each. Verified the three input manifests again after
completion. Failed jobs have blank cells. CSV round numbers start at 1,
while graph directories and failure indices below start at 0.

To inspect the archived run in `build/bench-c798abf` use
`python3 -B report.py --status`, `graph/measure/failures.json` and
`graph/measure/completion.json`. The existing `rounds.csv` and
`summary.csv` hold full precision results. Compute each ratio using the
same round and take the median over available pairs. Keep the pair count
with every incomplete comparison. The imageView control is image and
the cloud view and loan controls are separate plain deliveries at the
same rate. The p50 and p95 columns below refer to per-launch latency
statistics. CPU and peak child RSS are whole-launch values. Payload CPU
covers the sender and receiver, excluding the Zenoh router.

### Latency against coupled native Agnocast

| Workload | Median ratio | p95 ratio |
| --- | ---: | ---: |
| Trajectory 512, 50 Hz | 1.05 | 1.06 |
| Path 512, 10 Hz | 1.40 | 1.41 |
| Path 512, 50 Hz | 1.27 | 1.45 |
| Image 4 MiB shared view, 10 Hz | 1.49 | 1.39 |
| Image 4 MiB shared view, 50 Hz | 1.31 | 1.36 |
| Image 4 MiB private CPU, 10 Hz | 3.73 | 3.37 |
| Cloud 1 MiB loan and view, 10 Hz, ready | 1.69 | 1.63 |
| Cloud 1 MiB loan and view, 10 Hz, private copy complete | 1.52 | 1.30 |
| CIE mixed local reader, 10 Hz, ready | 1.09 | 0.99 |
| CIE mixed recorder, 10 Hz, ready | 3.65 | 8.23 |
| Straight crop, 10 Hz | 1.43 | 1.12 |
| Straight crop, 50 Hz | 1.10 | 1.04 |
| Branched crop, 10 Hz | 1.28 | 1.00 |
| Branched crop, 50 Hz | 0.98 | 0.99 |

Payload delivery runs from publish entry to callback entry. Total adds
preparation. CIE beat Cyclone DDS and Zenoh on both statistics for all
16 payload configurations, including two extra shared-view cases. Only
Trajectory 512 met both native objectives. CIE had lower paired delivery
medians than EventsCBG in 15/16 cases and lower p95 in 16/16.

All four three-LiDAR modes were within 1.02× on both statistics.
The separate mixed recorder receives a CPU cloud. Its readiness precedes
the explicit private copy and bag write. The independent 20 Hz Image
recording experiment used 1 MiB messages, a Python observer and either
no recorder, a local recorder or a manual export via Cyclone DDS or Zenoh
on loopback. All 18 recorded trials validated 60 messages each. The
observer median spanned 2.76–2.82 ms. Child CPU per launch including
startup and shutdown was 0.66, 0.94, 1.56 and 1.82 s respectively.

### Road caveat and control failures

The road synchronizer requested the obsolete `agnocast_host_view`
backend. The pilot accepts `agnocast`. The native adapter constructs the
legacy view and selects a bulk XYZIRC conversion. The pilot takes the
ordinary conversion path at that input. The later handoff does request
the current backend. These results describe the tested applications.
Avoid attributing the road gap to middleware alone. Against the refactored
client, readable delivery took 2.56×/1.53× on fine and 2.52×/1.57× on
coarse grids. Tracker ratios were 1.03×/1.04× and 1.06×/1.14× respectively
over six pairs each. Zenoh had slightly lower tracker p95 on both grids.

| Round and grid | Failed arm | Missing or incomplete frame indices | UDP receive-buffer errors |
| --- | --- | --- | ---: |
| 0 fine | Cyclone | Missing 0, partial 2 | unobserved |
| 1 fine | Cyclone | Partial 119 | unobserved |
| 2 fine | Coupled | 30 reached the handoff, absent live and in MCAP | 55 |
| 2 coarse | Cyclone | Missing 0, partial 2 | 29 |
| 3 fine | Cyclone | Missing 0, partial 2 | 13 |
| 4 fine | Cyclone | Partial 0, 1, 2, 4 | 111 |
| 5 coarse | Cyclone | 17 missing live, present in MCAP | 28 |
| 5 fine | Cyclone | Missing 0, partial 2 | 38 |

All nine partial outputs matched the right and left input bytes exactly,
without the top sensor. They reached the handoff 82.1–85.8 ms after
publication with an 80 ms synchronizer timeout. All six monitored failures
had UDP receive-buffer errors and none of the 34 monitored successes did.
The coupled control hands off to Cyclone DDS downstream. The aggregate
counters cannot identify the lost topic. Keep the failed evidence and
original deadlines. First align conversion logic and verify Buffer identity
at the synchronizer, then repeat the road comparison. Evaluate receive
buffer pressure independently. The single-hop findings remain applicable.

## 2026-12-26 — Road synchronizer Buffer correction

The [road fixture](road/README.md) now requests `agnocast_buffer::backend`
and retains the owner returned by `try_share` until conversion finishes.
Both native clients wrap their loans in the same Buffer implementation.
All current arms use the bulk XYZIRC converter. The legacy control reuses
the original Pilot 5 binaries. The CPU control uses the same rebuilt
binaries as the shared Pilot 5 arm, with CPU input at the synchronizer.
The downstream handoff still makes a private copy. No RMW, transport,
kernel, crop, QoS or deadline changes were made.

Ran the [six-round replay](road/rounds.csv) in `build/road-c798abf`
using the archived c798abf inputs and extended 3.0.0 driver
`EC5AE9753A89A370697274E`. Rebuilt only the synchronizer and road edge
with colcon in Release mode. The 84 timed launches ran once each in
the planned order from 17:27:58 to 17:54:26 JST. The input hashes
matched again afterwards. Minimum available memory was 13.93 GiB.

All 12 shared Pilot 5 trials passed. Each verified 120 three-LiDAR
groups through tracker and MCAP readback. The synchronizer saw 4,320
shared inputs and zero CPU inputs. The CPU control logged the reverse.
In the 20-frame smoke test, each shared arm held three of its 60
owners at the converter thread's final snapshot. Both native adapters
reported all owners released at shutdown. The Pilot 5 snapshot alone
does not establish final release.

### Matched timings

Each cell uses the median of within-round ratios for valid pairs.
The two numbers are p50 and p95. Values below one favor the numerator.
Readable latency ends at handoff entry, before the private copy.
Tracker latency also includes input preparation and downstream work.

| Numerator / denominator | Grid | Pairs | Readable | Tracker | Child CPU |
| --- | --- | ---: | ---: | ---: | ---: |
| CPU / legacy | Fine | 5 | 0.74 / 0.88 | 0.97 / 0.98 | 0.99 |
| CPU / legacy | Coarse | 5 | 0.87 / 0.78 | 0.98 / 0.93 | 0.99 |
| Shared / legacy | Fine | 5 | 0.83 / 0.81 | 0.99 / 0.98 | 0.99 |
| Shared / legacy | Coarse | 6 | 0.74 / 0.87 | 0.95 / 0.96 | 0.99 |
| Shared / CPU | Fine | 6 | 1.13 / 0.96 | 1.01 / 1.00 | 1.00 |
| Shared / CPU | Coarse | 5 | 1.09 / 1.02 | 1.02 / 1.03 | 1.01 |
| Shared / refactored native | Fine | 6 | 1.79 / 1.35 | 1.01 / 1.03 | 0.97 |
| Shared / refactored native | Coarse | 5 | 2.07 / 1.37 | 1.04 / 1.09 | 0.96 |
| Shared / coupled native | Fine | 6 | 2.20 / 1.38 | 1.02 / 1.03 | 0.97 |
| Shared / coupled native | Coarse | 6 | 2.06 / 1.50 | 1.04 / 1.11 | 0.97 |
| Shared / Zenoh | Fine | 6 | 0.89 / 1.16 | 1.00 / 1.01 | 0.92 |
| Shared / Zenoh | Coarse | 5 | 0.84 / 1.19 | 0.99 / 1.06 | 0.89 |
| Shared / Cyclone DDS | Fine | 5 | 0.46 / 0.68 | 0.87 / 0.89 | 0.85 |
| Shared / Cyclone DDS | Coarse | 5 | 0.42 / 0.66 | 0.73 / 0.80 | 0.78 |

The conversion change improved p95 on all ten CPU versus legacy pairs.
Sharing beat CPU storage at the median on only three of eleven pairs.
The storage change alone cannot explain the gain over legacy. Shared
Pilot 5 readable latency was 4.93/8.33 ms on fine and 5.97/10.69 ms on
coarse, taking medians of the individual run statistics. The road
handoff remains above the 1.20× native milestone on both grids, even
though the tracker is within it. Zenoh had lower readable p95 on every
valid pair.

The raw edge timestamps put the largest remaining gap between the last
publish return and readable handoff. Median intervals were 4.68 vs
2.04 ms on fine and 5.76 vs 2.69 ms on coarse for shared Pilot 5 and
refactored native respectively. The three publish calls together took
0.18–0.22 ms. These are separate interval medians. Trace crop receipt,
synchronizer dispatch, conversion and output publication before assigning
the gap to a layer. Keep the CPU control.

### Exclusions and sampler check

78 of 84 timed launches validated. Frame indices below start at zero.
Rounds follow the one-based CSV. Keep all six exclusions and their
original bags. No follow-up run contributes a replacement timing.

- Refactored native, round 1 coarse, delivered all 120 outputs at the
  handoff and in MCAP. The live DDS consumer missed frame 35. The
  container reported 21 UDP receive-buffer errors.
- Cyclone DDS, round 2 coarse and round 5 fine, lost frame 0 and produced
  partial frame 2 after 81.87 and 82.10 ms. Both had 358 of 360 inputs.
  The partial payload CRC matched right then left, without top.
  UDP receive-buffer errors were 43 and 31. The Cyclone smoke run
  showed the same frame pattern. No other timed container reported
  receive-buffer errors. Aggregate counters cannot identify the topic.
- Legacy round 2 fine, Zenoh round 5 coarse and CPU round 5 coarse
  delivered and recorded all frames. Their first process snapshots
  contained the RMW but missed the synchronizer library. The sampler
  cached each PID too early. Replaying those snapshots with simulated
  late loads reproduced the miss. The [sampler correction](road/sampler.patch)
  waits for the component and still rejects an absent library. Four
  separate 20-frame smoke tests passed with the correction on legacy,
  Zenoh, shared Pilot 5 and refactored native. The timed data used the
  original sampler.

## 2026-12-26 — Share the crop input and transform the converted cloud in place

The previous comparison shared the synchronizer input, but the crop
component still requested CPU storage. Its explicit Buffer matrix was
disabled at compile time. The native crop already read a shared loan.
The synchronizer also copied each freshly converted cloud before
transforming it. Both differences matter when comparing full pipelines.

### Isolation

The [exploratory measurements](road/optimized/screens.csv) include
42 validated launches and one failed native recording. Keep these
separate from the qualification. The [replay notes](road/optimized/README.md)
describe the variants and paths.

- The first coarse Pilot 5 trace took 2.30 ms between the second and
  third synchronizer callbacks and 2.79 ms from the third callback to
  starting publication, using medians over 120 frames. The three
  publish calls at the source took 0.19 ms together.
- Changing allocator retention on either process alone left high minor
  fault counts on the other. A native synchronizer also reached 160,386
  minor faults. The diagnostic setting on both processes cut the fine
  Pilot 5 median from 4.83 to 2.63 ms in one pair. This suggested testing
  the large temporary buffers directly. The counters cannot distinguish
  allocator churn from first access to mapped payloads.
- Shared crop input with ordinary output took 5.46 ms coarse and 4.18 ms
  fine before the transform fix. Adding publisher loans gave 5.41 and
  4.13 ms in this screen. That difference is too small to justify
  carrying the loan variant. The shared input alone reduced crop faults
  to about 6,500 per run. The copying synchronizer still incurred about
  162,000 minor faults.
- Adapted the in-place transform from the Universe branch at
  `0e22a8a573` to the frozen XYZIRC fixture on every stack. Transform only
  the private converted cloud. Keep the received Buffer and its owner
  read-only. The combined screen passed two reversed pairs per grid
  with default allocation and a separate pair per grid with allocator
  overrides. Retained default allocation and ordinary publication.

### Clean qualification

Follow the [optimized fixture procedure](road/optimized/README.md) with
`build/road-candidate`. Rebuilt the affected colcon targets in Release
mode. The same extended 3.0.0 driver, heaphook, transport, RMW, rcl and
rclcpp binaries were used throughout. No frequency policy, affinity,
allocator or executor changes. All six smoke tests passed. From 18:23:07
through 18:40:20 JST, 51 of 54 timed launches validated. Minimum available
memory across build and replay was 13.71 GiB.

All 12 Pilot 5 runs validated all 1,440 groups through tracker and MCAP.
The crop and synchronizer each confirmed 4,320 shared inputs with no
fallback. The six CPU crop controls confirmed 2,160 CPU crop inputs and
2,160 shared synchronizer inputs. Median minor faults at the crop dropped
from 87,298 to 6,761. The synchronizer medians were 13,197 and 13,198
respectively. This isolates the crop change with a common transform.
There is no unconfounded estimate of the transform benefit alone in
these qualification data.

[Per-launch results](road/optimized/rounds.csv) include validation status,
input storage, CPU, memory and the UDP counters. The ratios below divide
Pilot 5 by the control in the same grid and round, then take the median
across valid pairs. Each latency entry is p50 / p95. Private measures
completion of the handoff copy. Tracker includes preparation.

| Grid | Control | Pairs | Readable | Private | Tracker | CPU | Peak child RSS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fine | Refactored native | 5 | 1.124 / 0.995 | 1.114 / 1.086 | 0.979 / 0.989 | 0.949 | 0.871 |
| Fine | Coupled native | 6 | 1.127 / 1.042 | 1.115 / 1.119 | 0.976 / 0.986 | 0.948 | 0.875 |
| Fine | CPU crop | 3 | 0.818 / 0.767 | 0.833 / 0.785 | 0.984 / 0.961 | 0.984 | 0.991 |
| Fine | Cyclone DDS | 3 | 0.248 / 0.533 | 0.254 / 0.590 | 0.840 / 0.858 | 0.830 | 1.229 |
| Fine | Zenoh | 3 | 0.441 / 0.897 | 0.453 / 0.985 | 0.951 / 0.972 | 0.885 | 1.117 |
| Coarse | Refactored native | 5 | 1.106 / 1.042 | 1.102 / 1.018 | 0.919 / 0.991 | 0.914 | 0.874 |
| Coarse | Coupled native | 5 | 1.103 / 1.108 | 1.093 / 1.027 | 0.917 / 1.012 | 0.918 | 0.872 |
| Coarse | CPU crop | 3 | 0.889 / 0.630 | 0.892 / 0.708 | 0.948 / 0.836 | 0.979 | 0.995 |
| Coarse | Cyclone DDS | 3 | 0.244 / 0.407 | 0.250 / 0.467 | 0.673 / 0.691 | 0.765 | 1.233 |
| Coarse | Zenoh | 3 | 0.435 / 0.757 | 0.444 / 0.868 | 0.879 / 0.903 | 0.860 | 1.112 |

Across the 21 valid native pairs, the largest individual readable
ratios were 1.142× median and 1.174× p95. Private copy completion peaked
at 1.143× and 1.187×. No startup frames were discarded. Of the six
slowest deliveries per Pilot 5 launch, 71 of 72 came from the first
seven frames. The short replay gives considerable weight to startup.

Three controls failed downstream despite complete shared delivery to
the handoff. In round 1 coarse, the coupled live subscriber missed
frame 27 and the refactored recorder missed frame 40. In round 3 fine,
the refactored recorder missed frame 112. Their container UDP receive
buffer error counts were 11, 29 and 2. All other timed launches had
zero such errors. These counters cannot identify a lost topic.

### DDS receive control and recommendation

Repeated the two grids in reverse orders with the same binaries under
`build/road-udp`. The only network change was an explicit 8 MiB Cyclone
DDS socket receive buffer for Cyclone and the native graphs' DDS stages.
No host settings changed. All [16 launches](road/optimized/udp.csv)
validated with zero container UDP receive buffer errors. Across the eight
native pairs, the largest individual readable ratios were 1.115× median
and 1.095× p95. Private p95 reached 1.197×. This is consistent with
receive pressure contributing to the original losses. Two rounds per
grid cannot establish a fix. Keep all three original failures visible.

Adopted the [Buffer-aware road profile](road/README.md) as the default
for preparation and reporting. The CPU crop control isolates input
storage at the crop. Use `--historical` on both commands to reproduce
the previous synchronizer-only comparison. Keep plain ROS applications
in compatibility testing.

The pilot uses read-only shared inputs at crop and synchronization.
Every stack transforms its own converted cloud in place. Relative to the prior
synchronizer-only replay, Pilot 5 readable p50 / p95 changed from
4.93 / 8.33 to 2.41 / 6.17 ms on fine and from 5.97 / 10.69 to
3.08 / 6.90 ms on coarse. These are medians of launch percentiles across
separate campaigns. The matched comparisons above support adoption for
this graph. Other point layouts and motion compensation still need
their own checks before generalizing the application change.

Verified the default staging against the measured source, launch files
and runner. Historical staging matched the earlier inputs after reversing
the sampler patch as documented. Checked both new input manifests and
regenerated the 54 primary, 84 historical and 16 DDS control rows byte
for byte. The default reporter rejected the historical schedule. Changing
the default required no new timing runs.

## December 26, 2026 — nested loan fallback on Autoware messages

The earlier Path checks did not cover optional empty sequences in
perception. Measured publisher loan transfer against the original and
split Agnocast 3.0.0 clients. See the [method and reproduction steps](nested/README.md)
and [per-source results](nested/results.csv). All three used the same
extended driver, heap hook and rclcpp. No pilot code changed.

Both runs checked 2,039 messages per stack in opposite stack orders.
All 12,234 deliveries matched the source values. The two reports were
identical. Every observed address changed together or stayed shared
together. Minimum sampled host MemAvailable was 15,117 MiB.

| Input | Pilot 5 extra copies | Coupled native | Split native |
| --- | ---: | ---: | ---: |
| Universe tracker bag, DetectedObjects | 36/36 | 0/36 | 0/36 |
| Tracker run on TF-covered bag frames, TrackedObjects | 32/32 | 0/32 | 0/32 |
| Planning snapshots, PredictedObjects | 10/10 | 0/10 | 0/10 |
| Road replay, DetectedObjects | 0/240 | 0/240 | 0/240 |
| Road replay, TrackedObjects | 2/240 | 0/240 | 0/240 |
| GNSS reference, Trajectory | 0/692 | 0/692 | 0/692 |
| Derived Path | 0/692 | 0/692 | 0/692 |

The bag contained 4,361 empty footprints among 4,589 detections.
Every nonempty tracker output had one or more empty footprints, as
did all ten planning snapshots. Filling just these sequences in
diagnostic copies changed 77/77 nonempty cases to direct transfer.
The remaining tracker output was empty at the top level. The two
road tracker fallbacks were also empty startup outputs. The road
fixture populates every polygon footprint, so its high sharing rate
does not generalize to box-heavy perception traffic.

One empty classification or footprint on the last of 100 objects
caused the entire loan to be copied. One empty predicted path list
or one empty pose sequence did the same. Empty strings in a nonempty
Path did not trigger a fallback. The current [storage check](../../src/rmw_agnocast/src/shared_layout.hpp)
rejects any zero-length sequence because introspection cannot establish
whether it has private reserved capacity. This is a real migration cost
for some message shapes. These observations do not quantify latency,
RSS or frequency in a deployed fleet.

Prioritize a generic way for generated C++ accessors to prove an empty
sequence owns no storage. Keep copying when storage is private or
unknown. Retain the reserved-private-vector tests and add these paired
inputs before considering a change. No dummy points, type-specific
middleware branches or unconditional acceptance of empty sequences.

## December 26, 2026 — private and shared storage in publisher loans

The [allocation study](nested/PATTERNS.md) extends the nested replay
at 8a3ac80 with ten construction patterns. Pilot 5 at 8064a21, coupled
Agnocast 3.0.0 and the split native client each sent 1,000 samples per
pass across processes. After an initial pass we added explicit pre-loan
mapping and shared sibling checks. Both passes of the final probe, in
opposite stack orders, reproduced the initial counts in all 150 rows.
The extended driver stayed loaded. Minimum sampled host MemAvailable
was 14,917 MiB. This was a storage and correctness test with no timings.

Copy assignment of populated private input produced shared destinations
in all three stacks. Moving it preserved private addresses in both native
clients. Pilot 5 replaced the entire message for private storage and also
for three empty cases that had no private storage. Each private footprint
caused an already shared classification to be copied too. Keep the
fallback until storage provenance can be established for empty sequences.
No runtime changes.

## December 27, 2026 — optional storage visitors

Qualified the pool snapshot independently of the split native client.
A ROSIDL extension now generates visitors during interface builds. The
RMW uses them only on supported C++ publisher loans. An unavailable or
mismatched visitor keeps the original inspection path. A failed repair
keeps the full-copy fallback.

See [qualification and replay commands](nested/storage/README.md).
All 44 RMW tests passed with and without standard-message visitors.
The comparison reproduced the benefit for empty and mixed allocations
and the regression for a fully private Path. Keep this branch separate
from Pilot 5 while evaluating the latter. Neither native publication nor
the driver, heap hook, rcl, rclcpp or ROSIDL core changed.

## December 27, 2026 — hybrid storage adoption

Adopt the [hybrid visitor](nested/storage/hybrid/README.md) on Pilot 5.
A valid loan still needs just the enclosing-range inspection. A mixed
loan preserves reusable allocations. For entirely private storage, a
typed copy into the original loan recovered the selective-only Path
regression. A heap temporary avoids a message-sized stack frame. It
uses extra allocation headroom. Retain reinspection and the fresh-loan
fallback. The native client keeps its independent publication policy.

Both runs of 44 RMW tests passed. The isolated allocation test and
two-process fault tests covered failed copies, partial repairs and false
success reports. All 108 graph and 36 placement launches passed. Keep
the unpinned delivery tails and fine-grid handoff in the next campaign.
The extra Path and Trajectory p95 did not repeat under fixed placement.
Regenerate the measurement and guest overlays from the adopted revision
and include generated companions for representative dynamic messages.
Rehearse with those exact inputs before starting the deferred eight-hour soak.

## 2026-12-27 — Adopt the executor and cache registry lifetime fixes

Pilot 5 now includes [rclcpp #3550](https://github.com/ros2/rclcpp/pull/3550)
in `9cec9ba` and the registry fix in `eb9df4f`. Unregister the context
shutdown callback before the EventsCBGExecutor destructor releases
resources. A static TF provider may destroy its subscription after other
static objects. Keep the registry and fallback mutex available until
process exit. The hash table may retain capacity. The last node handle
still releases its entry and per-node mutex.

Keep the existing queued locks. The original deleter lookup on branch
`experiment/p5-upstream-clients` failed to distinguish independent nodes
and lost its fallback mutex before late subscription cleanup. See the
comparison at `750182e`. The C layer, RMW, native client, transport,
hook and host module are unchanged.

### Build and identity

Start with fresh colcon build and install directories. Use the
[split build](split-build), [examples and gateway](extra-build) and
[client checks](client-cache/README.md) with Clang 21, Lyrical Release
(`-O3 -DNDEBUG`), sequential packages and at most three compiler jobs.
Limit each container to 6 GiB without swap. Include the five generated
[storage visitors](nested/storage/hybrid/README.md) from the `06d80e6`
campaign and check their SHA-256 against its guest manifest.

The new rclcpp library `d1129d367ab6` matched the earlier queued control
byte for byte. The clean build also matched rcl `c9b9fa5cb80d`, RMW
`93cd9ebd8b44` and the transport from the comparison. The extended
3.0.0 module was `EC5AE9753A89A370697274E`, hook `2f3238e07626`.

### Cache progress and teardown

Run the unchanged concurrency test once, then three more times in
one process. Apply a 125 s limit per invocation. The table gives
the range across four successful trials per backend. The separate
control caps both background loops at 2,400 iterations. These
durations measure test completion under variable background work.
They are unsuitable for comparing message latency.

| RMW | Original workload | Capped control |
| --- | ---: | ---: |
| rmw_agnocast | 1.26–1.39 s | 1.24 s |
| Cyclone DDS | 4.78–5.57 s | 5.48 s |
| Zenoh | 1.80–1.84 s | 1.94 s |

The distinct-node check and concurrent service checks passed on each
backend. Out of 300 queries per backend the readers observed 175, 154
and 149 complete replies respectively. All others reported expected
absence. The 30 retained loan checks passed. The [new probe](client-cache/late.cpp)
verified that both locks survive until entity release and the node lock
expires after the last reference. All nine scoped and six supported
static-owner checks passed. The three additional Zenoh static-owner
controls aborted during Tokio teardown as previously seen on stock
Lyrical. Release Zenoh entities before leaving main.

### Guest and executor checks

Use the [isolated guest procedure](README.md#reliability-qualification)
with separate output directories. Run `report.py rmw guest churn tests`
on the four corresponding guest results. Validate the other guests
against their own success markers and logs. For the additional
[routing test](transparent/stress/reliability.bash), run all nine modes
and the client cache release, shutdown, observe and service checks.
Run crash recovery in its own guest.

* All ten guests passed. All 44 RMW contracts, 16,000 reader registrations,
  native examples and nine routing modes passed. The 21 native test
  executables passed 758 cases with five skips for issue #1263.
* Fixed and released samples showed zero shared memory growth from 32
  to 128 messages. Deliberately holding all samples added 49,176 KiB.
  Three paired pressure checks passed with 1,536 MiB reserved in 3 GiB.
  Owner loss, reader loss and missing pool recovery passed.
* All three notification checks passed including the one-CPU run.
  In a dedicated guest with the existing allocation-failure module
  `E86BD1A5F362FF0DD91C3DE`, single, multi and event executors each
  reported the intended error once. Unrelated delivery continued.
* Four gateway contracts, lifecycle and discovery passed. One recovery
  cycle included two forced exits, 174/174 delivered and 141 recorded.
* The CIE configurator passed 152 tests. The [live executor test](power/paths/qualification/churn-test)
  passed 240 wait-set checks and 1,920 node cycles across 96 processes.
  The new #3550 ordering test passed ten times on each backend. Agnocast
  passed 15 publisher-loan repetitions and 15 focused action, lifecycle
  and service introspection checks.

### Integration outcome

Run the [48 selected executables](client-cache/targets.txt) separately
against Cyclone DDS and Zenoh with a local router. Each passed 619,
skipped seven and failed zero. The skip identities matched the earlier
comparison. Both passed `TestNodeBase.distinct_type_cache_locks`.

Repeat the three-LiDAR shutdown test from
`6b2cc67:qualification/v3/lidar/extra` with the clean client overlay.
Rebuild the crop, synchronizer and runner against the corresponding
headers. Use both the unprimed runner from that script and the normal
`runner.cpp` that creates a management node before loading the TF
provider. For each startup order run the `all` and `process` layouts
three times per stack. Use `view` for Pilot 5 and `plain` for the split
and coupled native clients. Require 12 synchronized outputs per run,
six complete and six deliberately partial, plus metadata and clean exit.

All 36 launches passed. Checked the loaded runner and client library
hashes in each usage record. The install manifest remained unchanged.
Host MemAvailable bottomed at 15.82 GiB across sampled checks. The
extended 3.0.0 module remained loaded with zero final references.
This qualifies the two fixes for the pilot on this laptop. The latency
campaign and eight-hour soak were outside this run.

## 2026-12-27 — Pilot 5 evaluation checkpoint

The tested revision was `32fea6e1ed4035b0188917877916ed7f7680f1b6`.
Subsequent tutorial and disclosure edits do not change the tested runtime.
All measurements here are from one laptop. The comparison and the endurance
run answer different questions.

### Timing evidence

The [full per-round matrix](rounds-06d80e6.csv) is from `06d80e6`,
before the two rclcpp lifetime fixes. It includes 612 payload launches,
30 recording trials and 672 graph blocks. Times are microseconds. Read
CPU seconds, peak child KiB and loopback bytes separately. Each latency
row is a within-run percentile. Pair by round before taking the median of
ratios. For example, pair the imageView case with the same image size and
rate in the plain reference. Keep delivery separate from total time.

- `coupled` and `native` are the coupled and split Agnocast clients.
  Comparisons use the pilot driver. They do not establish stock kmod parity.
- `route` and `events` are the RMW payload paths with the default benchmark
  executor and EventsCBGExecutor. `p5` is the RMW graph arm. Distinguish
  `plain`, `loan` and `view` cases when comparing application costs.
- `cyclone`, `zenoh` and `zenoh_shm` distinguish Cyclone DDS, default Zenoh
  and Zenoh with shared memory enabled. For recording, `off` and `local`
  distinguish no recorder and a local RMW recorder.

The [six-pair comparison](comparison-32fea6e.csv) and [individual pairs](pairs-32fea6e.csv)
compare `06d80e6` (old) with `32fea6e` (new). The two arms loaded identical
RMW binaries and different rclcpp binaries. One smoke block per arm
preceded six rounds with alternating order. In each arm, exercise 512-pose
Path and 4 MiB Image views at 10 and 50 Hz, repeat 50 Hz with the events
executor, then run separate-process three-LiDAR synchronization and the
fine-grid road graph. Discard the first ten of 60 payload observations.
Require matching storage after the first observation. Check 120 sink rows
per LiDAR run and 120 observations per road stage. The summary reports
both the ratio of medians and the median paired ratio.

The median paired ratio of full LiDAR readable p95 was 1.021, with all six
pairs slower. Road tracker p95 was 0.988. Path delivery p50 at 50 Hz was
1.122 with a 0.765–2.085 range. These results leave room for a small
regression and do not establish blanket performance parity. The CSVs are
measurement records. Reproducing the Autoware graphs requires the external
workloads and fixtures used for the campaign.

### Eight-hour guest

Use the [split workspace and guest setup](README.md#shared-transport)
including the native client, examples, gateway, RMW tests and endurance
fixtures. Use a fresh output directory for each invocation. With HERE set
to the absolute qualification/v3 directory, run from the output parent.

```bash
SOAK_SECONDS=60 bash "$HERE/vm" rehearsal soak
export REHEARSAL="$PWD/rehearsal"
SOAK_SECONDS=28800 bash "$HERE/vm" overnight soak
cat overnight/status
grep -x VM_PASS overnight/console
tail -1 overnight/logs/result/events.jsonl
```

The [summary and fingerprints](soak-32fea6e.json) record the extended
3.0.0 driver, released heap hook and loaded libraries. The guest passed
after 28,801.36 seconds with 572,435 sent and received, 270,495 churn
iterations, 480 Cyclone gateway exports and 960 intentional peer exits.
The recorder read back 70,607 samples across intermittent recording windows.
This is separate from the continuous delivery count. Native talker and
listener also ran alongside the RMW. Across 2,863 samples, final RSS was
72, 68 and 88 KiB above initial RSS for writer, reader and churn.
The guest cleaned up its pools, powered off and passed both input checks.
No second physical host, GPU completion or vehicle workload was qualified.

### Tutorial rehearsal

Built the 14-package Release overlay from a clean source export with
Clang 21 and GCC 15 headers in the existing Lyrical image. Colcon selected
packages sequentially with two compiler jobs and a 5 GiB container limit.
The cached schemas and heap hook package were already present. No fresh
apt installation was tested. The first module link lost agnocast_main.o
as in the earlier build. A repeat of the same make command succeeded.
Two disposable guests passed the strict check, the first talker message,
the listener's use_sim_time parameter request and pool cleanup. One used
the soak module and the other used the new build. Both reported
`EC5AE9753A89A370697274E`. The rebuilt file had a different SHA-256.
No host module was changed.
