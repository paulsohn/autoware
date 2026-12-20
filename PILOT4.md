# Pilot 4 reconstruction

This branch brings two clients into one Lyrical checkout. Choose the client
at build time by selecting the packages your application needs.

| Application | Package | Library |
| --- | --- | --- |
| Ordinary ROS 2 nodes | `rmw_agnocast` | `librmw_agnocast.so` |
| Native Agnocast C++ nodes | `agnocastlib` | `libagnocast_client.so` |
| Both | `agnocast_transport` | `libagnocast.so` |

The native target remains `agnocastlib::agnocast`. The heap hook resolves
its original library name to the transport. Each client can be built without
the other. Coexistence means separate applications share the same driver.
It does not imply shared graph discovery or automatic message exchange
between the APIs.

## What changed

The standalone base is `v0.1.0-pilot.3`. The patched ROS client libraries
and Buffer implementation are unchanged. The RMW switches to the transport
headers and CMake target. The native source and host runtime come from the
following local Agnocast history.

| Agnocast revision | Scope |
| --- | --- |
| `6fb87a75` | AWF baseline, 2.4.1 plus only the net [#1663](https://github.com/autowarefoundation/agnocast/pull/1663) diff from `2e2d282d` to `445d5cbb`. |
| `70270a37` | AWF plus fixes. Includes #1605 and #1606 separately and reserves descriptors before advancing either subscriber cursor. |
| `9174452d` | Lyrical compatibility for native packages. |
| `468e7f8c` | Pilot driver extensions including deferred history, exit handling, subscriber slot reuse and retry capability reporting. |
| `8ec1ab0d` | Shared transport and native client split. |

## Runtime boundary

Use a disposable guest with the driver built from this checkout.
The experimental module version is `2.4.1+rmw.2`. The reported protocol
`2.4.1` is common to incompatible builds. Match the loaded module's
`srcversion` to the actual build too. The released 2.4.1 heap hook can be
reused. The Rust change from #1663 affects test initialization only.

Publisher pools use sealed memfds. The driver delivers a descriptor on
first access. The ROS graph still uses shared files in /dev/shm.
A tmpfs size limit on that mount no longer bounds publisher pool usage.
A reader keeps successful mappings until exit, even after releasing loans.

The retry guarantee covers descriptor reservation failure. The caller
must make another receive or take call. The guarantee does not extend to
a failed mapping or a failed copy to userspace.

See [the guest checks](qualification/transport/README.md) for the build
and test procedure. The [promotion evidence](#promotion-evidence-20-december-2026)
separates guest checks from host timing.

## Reconstruction checks, 19 December 2026

A Linux 6.12 KVM guest exercised each driver separately. All three
completed 450 registrations including 225 forced exits, late reading
after writer exit and separate tmpfs mounts. With 16 pool slots and one
persistent reader, each reached capacity after 15 successive writers.

| Layer | Guest module srcversion | First delivery under descriptor pressure |
| --- | --- | --- |
| AWF | `B2B1C55049F76EDE05488C5` | Receive and take failed with EMFILE. After recovery the next sample lacked its mapping descriptor. |
| AWF plus fixes | `396ECB0238E86BB1EC08D6F` | Both paths returned the two original samples after 32 failures each. |
| Pilot 4 | `187F756DA940B0C0B85AE7E` | Same result at both the ioctl and C++ transport boundaries. No descriptor leak detected. |

For AWF, use the native include directory for the static probe and the
`receive` and `take` modes instead of `retry` and `retry_take`. These
negative controls deliberately avoid dereferencing an unmapped address.
For AWF plus fixes use the retry modes with the native include directory.
Only Pilot 4 ran the two-client guest check.

The Pilot 4 driver passed 272 KUnit cases with no skips. The scratch
KUnit build omitted the GCOV requirement and instrumentation. The live
guest used the unmodified module build. The host retained its Pilot 3 driver.

Colcon rebuilt the transport, native client, component containers, sample
application and RMW serially in Release mode on an existing Lyrical
underlay. The link and IPC checks passed. The native listener advanced
from 1 to 34 callbacks during buffer_ipc, deadline and graph_api. The
separate RMW suite passed all 31 cases. The follow-up below covers native
discovery, bridging and a clean workspace build.

## Persistent readers and pool capacity, 19 December 2026

This limit predates the split and #1663. In Linux 6.12 guests, load each
driver once with `mempool_num=16`. Use a direct ioctl fixture built against
that driver's headers. Register one reader, then start successive writer
processes on one topic. Each publishes one sample. Map and verify the byte,
close the descriptor, release the sample, let the writer exit and wait 50 ms.
For the named implementations, unlink the file after opening it to isolate
mapping lifetime from daemon cleanup. For memfd, use the delivered descriptor.

| Guest driver | Receive | Take | Receive with explicit munmap after release |
| --- | ---: | ---: | ---: |
| Stock 2.4.1 | 15 | 15 | 15 |
| Pilot 3 | 15 | 15 | 15 |
| AWF baseline | 15 | 15 | 15 |
| Pilot 4 | 15 | 15 | 15 |

The next writer failed process registration with ENOMEM. Repeating with
a fresh reader after one second restored the same capacity without reloading
the driver. A control with no delivery completed 32 process registrations.
These numbers count distinct writer processes, not messages or endpoints.

[The allocator](agnocast_kmod/agnocast_memory_allocator.c) assigns a slot
only when mapped_num is zero. First delivery records the reader PID.
Releasing the loan does not release that record. Process exit removes it.
Reusing a fixed address prematurely could expose stale data to a reader.

In a second run each process touched 1 MiB. Guest /proc/meminfo Shmem
fell by about 16 MiB on reader exit on all four normal paths. With forced
early munmap it fell by about 1 MiB for stock and Pilot 3, versus about
16 MiB for both memfd builds. The driver holds the file until the last
registered mapping goes away. Early munmap was a diagnostic control.
A userspace-only unmap cannot reclaim slots and could break later reads.

For restart-heavy workloads, plan for all processes whose pools the
surviving readers have mapped. The default is 4096 slots across the driver.
A safe reclamation design needs to retire outstanding views and coordinate
unmapping with the driver before reassigning an address.

## Non-timing qualification, 19 December 2026

Built from an empty workspace with the Lyrical underlay, Clang 21,
Release and one job. First build rcl, rclcpp, agnocast_buffer and
rmw_agnocast_discovery_msgs with testing off. Source that install, set
ENABLE_AGNOCAST=1 and build the remaining packages under src and examples
with tests enabled. Use Cyclone DDS for ordinary ROS endpoints. For the
native tests, copy the 2.4.1 heap hook to install/agnocastlib/lib as
libagnocast_heaphook.so. The runtime checks used isolated Linux 6.12
guests with loopback and driver 187F756DA940B0C0B85AE7E.

- All 21 packages built. Both clients resolved the same transport library.
  All 31 RMW contracts and four gateway tests passed. The native listener
  advanced from 2 to 36 callbacks during the three concurrent contracts.
  All 31 contracts passed again after the native processes stopped.
- With native bridging enabled and automatic discovery disabled, all 20
  agnocastlib CTest programs passed. The XML case names and outcomes
  matched the previous coupled control. There were 667 completed cases
  and five existing CIE timer skips. These skips remain unqualified.
- The configurator passed 5/5 tests and the native launch suite passed 8/8.
  CLI and discovery-agent pytest suites passed 93 and 147 cases respectively.
  The native discovery smoke test from the Agnocast checkout verified
  automatic startup, QoS, graph contents and the type registry.
- Dynamic bridging passed the nine service configurations and the 1:1,
  2:2 and reversed 1:1 topic cases. The same matrix passed with generated
  std_msgs/msg/Int64 and agnocast_sample_interfaces/srv/SumIntArray plugins.
  Process maps confirmed the library loaded. They cannot identify the
  handler selected for each sample. These are same-guest tests.
- The [900-second rehearsal](qualification/README.md) and offline review
  passed. The reader received all 17,150 messages. There were 8,406 endpoint
  churn cycles, 2,115 verified recorded messages, 15 gateway routes and 30
  forced restarts. Across 90 samples, first-to-last RSS grew 0 KiB for the
  writer, 128 KiB for the reader and 384 KiB for churn. The updated monitor
  reads memfd RSS separately from usage of the /dev/shm mount.

### Installation boundary

Built the Debian package in Ubuntu 24.04 with build-essential, debhelper
and dh-dkms. The module built from its extracted sources had the same
guest source ID and passed graph_api, buffer_ipc and deadline. On stock
2.4.1 and Pilot 3 guest drivers, both the preloaded RMW check and native
talker exited 1 during startup without a useful diagnostic. Do not rely
on the protocol string to identify the required driver.

### Clean installation and missing object investigation

In a fresh Ubuntu 24.04.5 amd64 VM with build-essential, DKMS and the
running kernel's headers, apt installed `rmw-agnocast-kmod_2.4.1+rmw.2-1_all.deb`
on 6.8.0-155-generic. DKMS reported installed. After `modprobe agnocast`
and `udevadm settle`, /dev/agnocast was a character device and sysfs
reported version 2.4.1+rmw.2 and source ID 187F756DA940B0C0B85AE7E.
Unloading and purging the package left no Agnocast DKMS registration.
A separate first build in that VM with the laptop's 7.0.0-44-generic
headers produced the expected source ID A4F95CFDB5923B6F25E2BA4.
Only the 6.8 module was loaded in this test.

On the laptop, use a fresh copy of the package's /usr/src/agnocast-2.4.1+rmw.2
for each build. From that copy run `make -C "$headers" M="$PWD" -j1 modules`.
With 7.0.0-{38,42,43,44}-generic headers in both /tmp and the workspace,
all eight builds failed at link time. Inotify recorded agnocast_main.o
being written, closed and deleted 151–653 ms after close. All eight
two-source control modules built successfully. An additional control
using the same object and module names also passed.

A separate `strace -ff` of make and its descendants captured creation,
three successful read opens and finally the linker's ENOENT. No traced
process unlinked or renamed that object. During another failed
build, a host trace of `vfs_unlink` filtered by the basename
`agnocast_main.o` recorded a single call by `s1-agent` with parent
`s1-orchestrator`. The linker reported the same missing object.
This identifies the calling process. The trace did not capture the
full path, syscall result or policy decision. Check the host agent's
event log before drawing conclusions about why it removed the file.

Stock 2.4.1 and Pilot 3 also reproduced the
first-build failure. An immediate retry succeeded for all three versions,
so a retry alone cannot qualify a clean install.

The host stayed on 2.4.1+rmw.1 during that installation investigation.
The later host comparison used a temporary Pilot 4 module.

## Build a native application

Start in a new workspace with the Lyrical underlay, compiler settings
and schema catalog from the [tutorial](TUTORIAL.md). Select the native
sample to build its dependencies, including components and discovery.
For the RMW-only build follow step 2 of the tutorial instead.

```bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export ENABLE_AGNOCAST=1
colcon build --base-paths src --executor sequential \
  --packages-up-to rcl rclcpp agnocast_sample_application agnocast_components \
  --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
  -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5
source install/local_setup.bash
ros2 pkg prefix agnocast_transport
ros2 pkg prefix agnocastlib
ldd "$(ros2 pkg prefix agnocastlib)/lib/libagnocast_client.so"
```

Check that `libagnocast.so` resolves to this overlay's transport.
Verify the [driver and heap hook](TUTORIAL.md#3-install-the-host-runtime)
first. In two terminals source Lyrical and the same overlay, set
`AGNOCAST_HOOK` to the released hook path and run the following setup.

```bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export ENABLE_AGNOCAST=1
export AGNOCAST_BRIDGE_MODE=OFF
export AGNOCAST_NO_DISCOVERY_AGENT=1
bin="$(ros2 pkg prefix agnocast_sample_application)/lib/agnocast_sample_application"
```

In the first terminal run `LD_PRELOAD="$AGNOCAST_HOOK" "$bin/listener"`.
In the second run `LD_PRELOAD="$AGNOCAST_HOOK" "$bin/talker"`.
Look for increasing message IDs. These settings isolate native delivery.
The native bridge and the RMW gateway are separate mechanisms.

## Promotion evidence, 20 December 2026

The implementation is `30b1aa245e61db53151c64953473ca8054bab63f`.
The release changes its documentation only. This pilot is for independent
evaluation. It has no safety qualification or supported in-place upgrade.

**Package isolation.** Two separate Release builds reused only the
patched Lyrical rcl and rclcpp prefixes. Each rebuilt its own transport.
The RMW build omitted native client sources and included the gateway
and ordinary ROS examples. The native build omitted the RMW, gateway
and Buffer sources. In a Linux 7.0.0-44 guest both pairs delivered at
least five messages and exited cleanly. Process maps verified each
pair's transport, client and heap hook. The strict RMW check passed.
The transport loaded neither client nor rcl or rclcpp.

**Endurance.** A separate four-vCPU, 3 GiB guest ran both clients for
28,801 seconds on the same 7.0.0-44 driver with the released 2.4.1 hook.
The RMW reader verified 573,114 of 573,114 messages. There were 270,864
churn cycles, 70,060 recorded messages, 480 gateway routes and 960
deliberate worker crashes. The native listener continued to advance.
The offline review reported no errors. The reader's anonymous RSS grew
by 28 KiB. Publisher pools use memfd, so the shared filesystem high-water
mark alone cannot establish memory stability.

**Native client comparison.** The coupled Lyrical port at `9174452d`
and the split client used the same Pilot 4 host driver and released hook.
Eight alternating rounds compared median and p95 latency. For each
metric take the median of the paired split/coupled ratios separately
for the two quantiles. The goal was at most 1.05 for both, aiming for
1.00. Related metrics share samples.

| Workload | Metrics meeting both targets |
| --- | ---: |
| Payload | 13/30 |
| Single-threaded composition | 24/24 |
| CIE composition | 14/24 |
| Universe crop | 6/6 |
| Three-LiDAR synchronization | 14/15 |
| Services and bridges | 5/6 |
| Total | 76/105 |

The eight-byte export initially measured 1.142 and 1.131. A separate
12-round crossover with both sender and receiver variants measured
1.047 and 1.016 for the uninstrumented split pair versus the coupled
pair. Individual rounds varied substantially. Tracing did not isolate
a consistent delay. Paging occurred in both runs. The results support
trying the refactor on similar graphs but do not establish equivalence
or a universal 5% bound. Service and bridge fixtures were reconstructed
after reboot and used identically for both arms.

**Scope.** This comparison isolates native client changes. It cannot
establish a Pilot 4 versus Pilot 3 RMW latency ratio. The earlier
same-revision RMW sweeps included display and placement controls for
Path. Their temporary raw traces were lost at reboot. Treat those
observations as exploratory. Keep Pilot 3's published RMW timings
separate. Physical multi-host delivery, automatic boot activation and
a clean first DKMS build on the managed laptop remain unqualified.
The stock laptop driver was restored after timing.
