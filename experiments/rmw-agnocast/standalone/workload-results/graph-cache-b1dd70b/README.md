# Incremental discovery and service renewal, 2026-12-15

The standalone branch candidate/graph-cache contains the discovery patch
at 5f33529 on top of a11471d and the clock ordering correction at b1dd70b.
All four source files matched the Bazel patch before the correction.
No changes to the transport, executor or network gateway were needed.

## Reproduce the race

Use the patched Lyrical rclcpp underlay, driver and packaged heaphook
from the [codec sweep](../codec-regression-629a9d6/README.md).
Build agnocast_buffer, agnocastlib and rmw_agnocast with colcon, sequential
Clang 21 Release and BUILD_TESTING=ON. Save the first librmw_agnocast.so
under before/ and rebuild at b1dd70b. Source the corrected install.
Run inside the isolated Lyrical environment with AGNOCAST_HOOK set to
the absolute path of libagnocast_heaphook.so. Use the same ROS domain
for the process and driver registration. The local scratch directory
was build/early/generic/graph-review in autoware-buffer-clean.

```bash
export RMW_IMPLEMENTATION=rmw_agnocast
gcc -shared -fPIC -O2 heartbeat.c -ldl -o heartbeat.so
before=$(realpath before)
after=$(ros2 pkg prefix rmw_agnocast)/lib
LD_PRELOAD="$AGNOCAST_HOOK:$PWD/heartbeat.so" LD_LIBRARY_PATH="$before:$LD_LIBRARY_PATH" python3 heartbeat.py "$before/librmw_agnocast.so" 0
LD_PRELOAD="$AGNOCAST_HOOK:$PWD/heartbeat.so" LD_LIBRARY_PATH="$after:$LD_LIBRARY_PATH" python3 heartbeat.py "$after/librmw_agnocast.so" 20
```

The test shim delays the calling thread inside fstat on the service
record until the real server heartbeat changes mtime. It checks the
transition and returns the actual file metadata. The server renews
every 40 ms on a 120 ms lease. With the clock sampled before lookup,
a heartbeat during lookup makes the observed age negative. The original
reported ready 0/20 times and the corrected version 20/20 under forced
overlap. These are deterministic interleavings, not field failure rates.

## Discovery and regression coverage

Run the following separately with the corrected overlay. Use the
packaged hook without the timing shim. Run the graph cache test ten
times in fresh processes. For scan.py repeat with the a11471d library
directory first on LD_LIBRARY_PATH and pass its absolute file path.

```bash
LD_PRELOAD="$AGNOCAST_HOOK" python3 graph_cache.py
LD_PRELOAD="$AGNOCAST_HOOK" python3 extra.py
LD_PRELOAD="$AGNOCAST_HOOK" python3 scan.py "$after/librmw_agnocast.so"
```

- IPC and 25 RMW contracts passed, with five additional lease passes
  covering stop, expiry, renewal and death. Long topics and the idle
  reader after writer exit passed.
- Two warmed observers followed publisher creation, graceful exit and
  SIGKILL in all ten runs. Four concurrent observers in two contexts
  checked counts and endpoint details across 100 publisher lifecycles.
  An initial test tried two domains in the same process. The driver
  registration correctly rejected that. The final test holds a separate
  publisher on the same topic in another process and domain.
- Both gateway unit tests, eight network cases and four grouped-route
  cases passed. Manual and automatic ownership passed. Both Cyclone DDS
  and Zenoh passed six simultaneous startup cases each. This does not
  rule out the previous intermittent election timeout. Forced owner
  replacement recovered in 450 ms with 223/240 messages. Delivery
  during replacement remains lossy.

For four warmed observers, take the median of twelve deltas in the
querying thread's /proc/thread-self/io syscr counter. Include read
overhead from the counter itself. Background watchers may update the
shared inventory ahead of a query. These counts exclude their reads
and do not measure total CPU or the cost of walking in-memory rows.

| Unrelated publishers | a11471d quiet / add / remove | b1dd70b quiet / add / remove |
| ---: | ---: | ---: |
| 0 | 6 / 74 / 70 | 6 / 6 / 6 |
| 32 | 6 / 202 / 198 | 6 / 6 / 6 |
| 128 | 6 / 586 / 582 | 6 / 6 / 6 |

## Universe replay

Use the same matched three-LiDAR graph and standalone CIE as the
[previous candidate](../codec-regression-629a9d6/README.md). Bind only
the corrected RMW library at the candidate's runtime prefix. Check the
mounted binary with cmp and the crop and sync component inodes in the
running container. Run each grid once with 285 groups. Run road/check.py
and then the previous sweep's road.py for [timings](road.csv).

Both grids passed with 285/285 live, recorded and tracked clouds each,
including width and payload CRC checks, plus 825 paths each. Tracker
median/p95 from publication was 24.47/33.00 ms on coarse and 55.09/77.93 ms
on fine. This single-host regression does not repeat the Bazel 73-component
load measurement. There was no paired performance control for this replay.
