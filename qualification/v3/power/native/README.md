# Path interval sensitivity with native Agnocast

Use the [power experiment](../README.md) workspace and its automatic
frequency settings after recovery. Keep the extended 3.0.0 module and
stock 3.0.0 hook for every arm. This is a comparison of userspace stacks
on the pilot driver. It does not qualify a fully stock installation.

The first series uses the original client with the Lyrical underlay.
It needs the coupled `build/bench-native` workspace
and its passing final-coupled qualification. The refactored client uses
the same transport library as the RMW. Build both native variants from
the exact controls.cpp used by the preceding ROS test. The ROS runs now
load the adopted RMW at both endpoints. All binaries use Release with
Clang 21 and -O3. Use fresh power-coupled and power-client output
directories. Run each command from the v3 repository root.

```bash
p=$PWD/qualification/v3/power/native
bash "$p/stage"
bash "$p/run" smoke
bash "$p/run" measure
python3 "$p/report.py" build/power-path >build/native-gaps.csv
python3 "$p/summary.py" build/native-gaps.csv
```

For the second series use the existing paired-coupled workspace, built
against the same rcl and rclcpp as the pilot. This series checks both
libraries byte for byte across all four stacks and verifies the loaded
paths in both endpoints. Each series has its own smoke check. The
original run preceded the addition of these overlay checks.

```bash
bash "$p/stage" matched
bash "$p/run" smoke matched
bash "$p/run" measure matched
python3 "$p/report.py" build/power-path matched >build/matched-gaps.csv
python3 "$p/summary.py" build/matched-gaps.csv
```

The runner checks AC power, screen state, memory, CPU policy and driver
at arm boundaries. Each process pair runs in a fresh Lyrical container
with a 4 GiB limit. To stop after the current launch, create
`build/power-path/STOP`. Incomplete blocks are excluded by refusing
to generate a report until the entire campaign passes.

| Arm | Publisher and subscriber | Receiver |
| --- | --- | --- |
| coupled | Original Agnocast 3.0.0 | Bundled Agnocast-only CIE |
| client | Refactored native client | Bundled Agnocast-only CIE |
| cie | rmw_agnocast | Standalone CIE |
| events | rmw_agnocast | One-worker EventsCBGExecutor |

The native processes use Agnocast-only roles with bridging and discovery
agent disabled. The ROS environment selects Cyclone DDS for their ROS
dependencies. No DDS data endpoint carries the Path. Check the loaded
libraries in both processes. Validate shared message and pose addresses,
order, payload, retained previous sample and CPU placement on every frame.

## Reading the results

Use one hop from CPU 4 to CPU 5 with all receiver threads on CPU 5.
Each Path contains 512 poses with 80-byte frame labels. Each launch
uses the same repeating 35, 5, 5, 35 ms schedule or its inverse, averaging
50 Hz. The four launch orders balance position and predecessor. Reverse
the gap phase every four rounds so every arm sees each position with
each phase twice in 16 rounds.

The [original](results.csv) and [matched](matched.csv) series use frames 8–55 of 60. Each gap contributes
24 observations per launch. Timing is in microseconds. Preparation starts
before borrowing and ends at publish entry. Delivery spans publish entry
through callback entry. Total includes both. The publish call can overlap
the subscriber, so its duration cannot be subtracted to isolate scheduling.
Native callbacks lack the ROS source and queue timestamps. Leave those
columns empty. The active counter ratios are defined in the parent study.

Report the median of 16 launch medians and separately the median of 16
nearest-rank p95s. The latter uses the second slowest of 24 frames and
can vary considerably. To estimate each arm's interval penalty, subtract
its 5 ms median from its 35 ms median within each launch. To compare
penalties, subtract the coupled penalty in the same round before taking
the median. The paired statistic can differ from the difference of
column medians. A positive count is descriptive and has no significance
threshold.

For proportional sensitivity, divide the 35 ms delivery median by the
5 ms delivery median in each launch. Then divide each arm’s factor by
the coupled factor in that round. A ratio near one means similar
proportional sensitivity even when absolute latencies differ.
