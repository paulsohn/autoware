# Running the composition comparison

Use the provisioned laptop from the [quiet replay](../qualification-dec/README.md).
The checkout with the application fixtures is `autoware-buffer-clean` at
`a39a3587894c6b613db8e16a4b3fa96531149f4a`. The experiment checkout is
`autoware-rmw-transport` at `cfb664f00` plus the files here. This harness
needs the existing Lyrical Docker root, launch templates under
`build/early/generic/dec18`, Release component libraries, road index and
recording. It does not provision a fresh machine.

Use a fresh `compose18` directory. Launchers skip any existing trial log,
including failed runs. From the experiment checkout run the following lines.

```bash
x=experiments/rmw-agnocast/composed-dec
bash "$x/prepare.sh"
cd ../autoware-buffer-clean
f=build/early/generic/compose18
bash "$f/build.sh" candidate network native
python3 "$f/prepare_long.py"
python3 "../autoware-rmw-transport/experiments/rmw-agnocast/qualification-dec/watch.py" "$f" > "$f/host" &
python3 "$f/matrix.py" matrix
python3 "$f/long_matrix.py" matrix
touch "$f/stop"
cd ../autoware-rmw-transport
OPENBLAS_NUM_THREADS=1 python3 "$x/analyze.py"
```

The controller runs one graph at a time, waits below 6,500,000 KiB available
and stops below 6 GB free disk. It hashes verified long recordings before
releasing their payloads. Keep the logs and failed recordings for diagnosis.
Both matrix drivers accept individual case, arm, layout, ownership and round
identifiers separated by colons, such as `fine:candidate:ipc:cpu:1` for
the long driver.

## What moves into the container

[host.cpp](host.cpp) loads the component factories directly. The separate
layout gives each component its own host. The two composed layouts put
the same factories in one process. This tests a custom CIE component host,
without the dynamic service interface of the standard ROS component manager.
The ROS arms use standalone CIE. The native port uses bundled Agnocast-only
CIE for crop and endpoints and mixed CIE for synchronization. Its composed
layout still uses native transport. There is no native ROS IPC cell.

- Straight crop places publisher, crop and receiver together. Branch adds
  a tap after crop one and a second crop before the receiver. Both rates
  use 60 frames, retaining the last 50. The tap and final receiver are timed
  separately.
- The three-LiDAR cases group three crops and their synchronizer. Source,
  sink and optional recorder stay outside. Nominal and double run at 10
  and 20 Hz. Each short run retains ten complete and ten partial groups
  after four warmups. The partial groups include the 40 ms timeout.
  The record case checks all 24 left-crop messages byte-for-byte in MCAP
  with a dedicated typed recorder.
- Sustained retains the same component boundary. It verifies 600 frames
  with tracking and bag readback, then reports 290 complete and 290 partial
  tracker latencies after twenty warmups. Road keeps the rest of the
  perception graph, handoff, logger and tracker external. The checker
  requires all 285 groups, including startup, for each clustering grid.
  View and copy in road results refer to the external handoff measurement.
  They are distinct from the optional pilot Buffer view inside the group.

## Evidence and limits

The runtime checks the [library manifest](../qualification-dec/universe.manifest),
mapped processes, pilot module build ID and deferred history capability.
The native control uses historical userspace with the same loaded driver
and hook. The ROS and native builds differ in their client libraries.
The ordinary pilot arm uses CPU messages. Its two extra controls request
shared views without ROS IPC. The recorder and external consumers can still
require middleware delivery when internal callbacks use IPC.

[checks.csv](checks.csv) records intra-process callback starts. Expected
counts are 120 for straight, 240 for branch, 60 for short synchronization,
1,500 for sustained and 855 for road with IPC enabled, zero otherwise.
The tracepoint establishes callback dispatch, without establishing pointer
identity. The sync copy counter labels the ordinary input path. It does
not count physical copies in the ROS IPC implementation.

[trials.csv](trials.csv) includes CPU seconds repeated per stage. Short
cases include process setup and different overlay costs. Exclude them
from steady-state CPU comparisons. Compare road totals only within one
grid and sustained totals only within that workload. Each cell has two
launches with the second order reversed, subject to preflights and fixture
replacements. The statistics describe this laptop. In particular the short
sync p95 has only ten observations of each kind per launch.

An older pilot crop endpoint expected the retired PointCloud2 backend.
All affected pilot crop trials were rerun with the generic endpoint.
Long launcher setup attempts with incorrect paths or an undefined readiness
file were replaced before scoring. Application delivery failures remain in
the denominator. Passing long recordings retain hashes and validation
results rather than the full recording data.
