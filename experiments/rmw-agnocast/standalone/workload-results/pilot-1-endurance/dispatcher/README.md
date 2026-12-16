# Endpoint lifetime controls, 2026-12-16

Use the [pilot.1 guest and environment](../README.md). This is a diagnostic
experiment. Only the temporary candidate overlay changes the RMW. The loaded
guest driver was 2.4.1+rmw.1 with deferred history. The pilot tags and host
module were untouched. Compare anonymous KiB between cycles 100 and 10,000.
The heap column of interest is glibc mallinfo2().uordblks in bytes. It can
include allocator caches and excludes mapped blocks and Agnocast pool pages.

## C++ and loader controls

Copy endpoint_probe into a scratch workspace outside the ignored result tree.
Source the standalone install first. From the scratch workspace run

```bash
colcon build --base-paths endpoint_probe --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
LD_PRELOAD="$AGNOCAST_HOOK" install/endpoint_probe/lib/endpoint_probe/probe rmw 10000 1000
LD_PRELOAD="$AGNOCAST_HOOK" install/endpoint_probe/lib/endpoint_probe/probe pub 10000 1000
LD_PRELOAD="$AGNOCAST_HOOK" install/endpoint_probe/lib/endpoint_probe/probe pair 10000 1000
RMW_IMPLEMENTATION=rmw_cyclonedds_cpp install/endpoint_probe/lib/endpoint_probe/probe pair 10000 1000
install/endpoint_probe/lib/endpoint_probe/loader load
install/endpoint_probe/lib/endpoint_probe/loader intro
install/endpoint_probe/lib/endpoint_probe/loader keep
```

The guest ran the installed executables copied to /tmp. Remove any STOP
marker from a previous disposable guest run before starting. Verify the
last cycle and exit status. [C++ samples](cpp.txt) show cycle, anonymous
KiB, uordblks and hblkhd. Cycle -1 follows node shutdown and malloc_trim.
Direct RMW publisher replacements using C++ types grew by 8 KiB, rclcpp
publishers by zero, and pairs with publication by 16 KiB. Cyclone pairs
grew by 588 KiB and dropped below their initial sample after shutdown.

C clients need the generated C++ support for the shared representation.
In load_cpp_support the last endpoint can unload the dispatcher between
calls. This differs from linked C++ types. The [loader control](loader.txt)
does not initialize ROS or load the heap hook. Opening the std_msgs dispatcher,
getting the String handle and closing it 5,000 times was flat. Resolving
introspection before close added 862,400 bytes from cycle 100 to 5,000,
exactly 176 bytes per cycle. Keeping a library reference was flat. This
isolates one source of retention without attributing all bytes to a specific
internal allocation. The real endpoint also resolves serialization support.

## Python intervention

Use the previous inspect_churn.py with --only writer --separate --count 5000
--interval 0. [Allocator controls](pyalloc.txt) compare default, PYTHONMALLOC=malloc,
Cyclone and Cyclone with hook preload. Neither changing Python's allocator
nor adding the hook to Cyclone reproduces a hook-specific explanation.
In [pin.txt](pin.txt) the second run keeps a ctypes.CDLL reference to
libstd_msgs__rosidl_typesupport_cpp.so after rclpy.init() until exit.
Growth fell from 1,664 to 28 KiB. In heap rows the fields are cycle, arena,
uordblks, hblkhd and Python allocated blocks.

Apply [cache.patch](cache.patch) only to a temporary checkout of standalone
5735c68. Build rmw_agnocast with colcon Release and tests off, using the same
underlay and other packages as the existing pilot. Select that install prefix
ahead of the baseline in AMENT_PREFIX_PATH and its lib directory first in
LD_LIBRARY_PATH for the candidate processes only. Check /proc/self/maps and
check_runtime --json --require-deferred-history in each arm. From this directory
run the scoped check on baseline, candidate and baseline again. Insert the
second command after the candidate for the long-lived group control.

```bash
LD_PRELOAD="$AGNOCAST_HOOK" python3 ../inspect_churn.py --separate --interval .001 --count 10000
LD_PRELOAD="$AGNOCAST_HOOK" python3 ../inspect_churn.py --interval .001 --count 10000
```

[Observed samples](trial.txt) include the extra heap counters and mapping
checks. All arms used fresh processes.

| Arm | Anonymous growth KiB | Change in uordblks, bytes | Expired references at end |
|---|---:|---:|---:|
| Baseline scoped | 3,240 | 3,340,928 | 0 |
| Candidate scoped | 48 | 26,832 | 0 |
| Candidate default group | 6,044 | -12,992 | 50,000 |
| Baseline scoped repeat | 3,244 | 3,339,456 | 0 |

The candidate retains one dispatcher per resolved library path while the
RMW stays loaded. Check concurrent first use, multi-package churn, process
and context teardown, Buffer loans and the full contracts before adoption.
The default Python callback group still accumulates dead weak references.
Use scoped groups in a middleware endurance control and retain the default
case as a separate client regression. No eight-hour qualification yet.
