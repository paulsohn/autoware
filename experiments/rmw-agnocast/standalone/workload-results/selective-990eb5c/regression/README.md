# Selective wakeup regression

Hold candidate 990eb5c. The earlier CPU result warrants investigation, but
one of two uninstrumented candidate launches lost its top LiDAR container.
The surviving launch alone cannot establish a CPU improvement.

## Blocking waits

Build the [two overlays](../README.md) with one job and Clang 21 Release.
Copy wait_probe outside this archived directory into the Lyrical workspace.
Source the common rclcpp overlay before building the fixture.

```bash
export CC=clang-21
export CXX=clang++-21
export CMAKE_BUILD_PARALLEL_LEVEL=1
colcon build --paths wait_probe --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
```

For each launch, start a fresh shell on domain 87. Source the selected
overlay and set PATH_BENCH_EXPECT_RMW to its absolute librmw_agnocast.so
path. Put the same agnocastlib directory first in LD_LIBRARY_PATH for
both arms and set AGNOCAST_HOOK to the packaged heaphook path.

```bash
export RMW_IMPLEMENTATION=rmw_agnocast
export ROS_DOMAIN_ID=87
timeout 40 env LD_PRELOAD="$AGNOCAST_HOOK" install/wait_probe/lib/wait_probe/wait_probe
```

Run ABBA BAAB, then BAAB ABBA, then ABBA BAAB. Prefix each launch's output
with "arm graph-review" for A or "arm select-wait" for B. From this archive run

```bash
python3 compare-waits.py probe.txt reverse.txt run-probe.txt
```

Each process measures 800 same-process publishes after 100 warmups per
width. Time starts before publish and ends on rmw_wait return. The active
reader is last. Payload validation follows the timer. Each arm column is
the median of 12 launch statistics in microseconds. The paired column takes
the median of adjacent B/A ratios.

| Readers | Statistic | A | B | Paired B/A | B higher |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | median | 13.02 | 13.33 | 0.999 | 6/12 |
| 1 | p95 | 20.13 | 21.04 | 1.073 | 7/12 |
| 128 | median | 17.54 | 17.87 | 1.066 | 8/12 |
| 128 | p95 | 25.35 | 26.84 | 0.974 | 4/12 |

Single-reader p95 ratios by batch were 1.374, 0.979 and 1.042.
The initial magnitude did not repeat. Scanning a wide wait set may have
a modest cost. All 24 processes validated delivery, 800 idle timed waits,
50 reader attachment and removal cycles under traffic and shutdown with
eight indefinite waiters. Subscription handles stayed alive across waits.

## Full graph

Repeat the [Bazel product replay](../README.md) in the sequence below.
For the final three launches only, append the absolute path of the colcon
fixture's liblength_trace.so to LD_PRELOAD in a private launch file.
It prints a stack before forwarding libstdc++ length errors. Check process
maps at readiness. Run the following from the archive with trial directories
under the replay output directory.

```bash
python3 review-replay.py "$output"/{a4,b4,b5,a5,b6,a6,b7}
```

| Trial | Trace | Mean cores | NDT coverage | Cloud p95 ms | Pose p95 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| A4 | off | 7.288 | 99.04% | 313.23 | 339.61 |
| B4 | off | 4.695 | 100% | 258.86 | 279.69 |
| B5 | off | invalid | 0% | 343.92 | absent |
| A5 | off | 6.570 | 100% | 266.22 | 285.41 |
| B6 | on | 5.682 | 99.52% | 312.45 | 340.57 |
| A6 | on | 5.535 | 100% | 251.03 | 267.82 |
| B7 | on | 4.191 | 100% | 249.78 | 264.15 |

All trials saw 618 raw stamps. Minimum sampled host availability was
13,466 MiB. No sampled cgroup limit hit or OOM occurred. A4 and B6 missed
both 300 ms budgets. B5 lost planning and control output after this abort.

```text
[component_container_mt-9] terminate called after throwing an instance of 'std::length_error'
[component_container_mt-9]   what():  vector::reserve
```

The container exited with code -6. A previous Bazel readiness preflight
before selective wakes recorded the same exception and zero NDT coverage.
Neither observation identifies the throwing call site. Keep the failed
launch in replays.json and exclude its CPU from performance comparisons.
The diagnostic runs did not reproduce the exception. Capture a stack during
repeated first-cloud startups in both arms before resuming paired CPU tests.
