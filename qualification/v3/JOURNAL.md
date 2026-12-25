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
