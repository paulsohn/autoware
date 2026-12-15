# Blocking and event-based subscription delivery

## Path comparison

Publish to callback, p50 / p95 in µs. Pressure uses a larger Path and
periodic callback stalls. The last column excludes only the first frame
after each stall. [Launch results](runs.csv) include CPU and maximum
latency. The 63 launches delivered all 3,780 samples with nested loan
addresses intact.

| Reader | 10 Hz | 50 Hz | Pressure 50 Hz | Pressure excluding first delayed frames |
| --- | ---: | ---: | ---: | ---: |
| Native Agnocast + bundled CIE | 38.9 / 53.9 | 27.0 / 43.1 | 32.3 / 10149 | 25.9 / 42.9 |
| SingleThreaded | 70.9 / 83.1 | 45.6 / 71.6 | 47.5 / 10184 | 43.0 / 72.5 |
| MultiThreaded | 68.9 / 85.0 | 55.5 / 66.7 | 60.9 / 10187 | 52.5 / 75.6 |
| EventsExecutor | 68.4 / 95.1 | 49.6 / 72.5 | 57.2 / 10166 | 50.9 / 69.1 |
| EventsCBGExecutor | 70.2 / 90.6 | 54.2 / 68.8 | 68.2 / 10210 | 60.6 / 78.7 |
| Standalone CIE | 72.0 / 93.6 | 55.7 / 73.1 | 52.8 / 10207 | 49.6 / 69.3 |
| Standalone CIE with EventsCBG | 72.6 / 96.7 | 61.0 / 75.0 | 54.4 / 10194 | 53.3 / 71.8 |

Even the lowest RMW medians were 1.76× native at 10 Hz and 1.69× at
50 Hz. The fastest median and lowest p95 came from different executors
at both rates. Comparing the best cells overstates what any one setup
achieved. The 1.2× milestone remains unmet for this small workload.
Under pressure the deliberate pause dominates p95. Similar p95 values
there do not establish equivalent transport performance.

## Where the executor spends time

Apply trace.patch to the scratch RMW package, rebuild with the same
settings and use the 50 Hz small Path without pressure. Reverse order
for the second run. Save the probe directory's trace file and writer
and reader timestamps before the harness removes that directory.
Join markers inside each publish-to-callback window. [Stage timings](stages.csv)
are per-launch medians over 50 frames, separate from uninstrumented results.

| Median µs across two launches | Publish to worker | Acquisition | Admission | Notification start to take | Take to loan | Loan to callback |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SingleThreaded | 18.5 | 11.0 | 0.5 | 16.3 | 0.7 | 1.2 |
| MultiThreaded | 20.5 | 10.3 | 0.5 | 23.1 | 0.7 | 1.1 |
| EventsExecutor | 23.7 | 10.4 | 0.4 | 24.4 | 0.9 | 1.0 |
| EventsCBGExecutor | 24.0 | 10.3 | 0.4 | 25.0 | 0.6 | 1.0 |
| Standalone CIE | 18.5 | 9.4 | 0.4 | 19.0 | 0.7 | 1.0 |
| CIE with EventsCBG | 20.0 | 10.2 | 0.4 | 26.0 | 0.7 | 1.0 |

The worker marker follows poll. Acquisition ends at entry to admission.
Notification starts before the context notification. All 300 timed
event-based frames reached the registered callback without a subscription
return from rmw_wait. The other 300 showed the reverse. In stages.csv
the pivot means entry to the notification callback for event-based rows
and end of rmw_wait for wait-set rows. Compare the whole notify_take_us
interval across families. The loan stamp follows assignment of the
shared pointer to the RMW output. Path does not measure GPU or byte
Buffer fallback. Stage medians need not add up to total elapsed time.

The event path bypassed the subscription wait but retained cross-thread
dispatch. No evidence here supports a general event queue speedup.
Variation in worker wake time also matters. Tracing is diagnostic and
does not isolate scheduler, queue and lock costs individually.

## Universe cross-check

Compare the two CIE workers on the same graphs in two rounds with
reversed order. Use the existing host loan and view straight crop case.
Select the worker via --cie-worker-library on the filter only. In the
three-LiDAR nominal and double-rate fixtures use crop-view ownership,
typed crop control and the standalone CIE synchronizer, with the selected
worker library directory first on LD_LIBRARY_PATH. Check process mappings
and RMW selection. Keep the other endpoints unchanged. Verify all 60
crop frames and loans per stage. Each synchronization launch reported
60 input views, zero input copies, 12 full and 12 intentionally partial
outputs with metadata. Keep the latter separate.

| Median of launch p50 / p95, µs | Default CIE | CIE with EventsCBG |
| --- | ---: | ---: |
| Crop 10 Hz | 495 / 641 | 464 / 605 |
| Crop 50 Hz | 374 / 490 | 375 / 468 |
| Full synchronization 10 Hz | 2724 / 9720 | 3008 / 9838 |
| Full synchronization 20 Hz | 2658 / 10047 | 2654 / 9849 |

[Universe launches](universe.csv) include timeout groups and graph CPU.
Crop timings exclude ten warmups. Synchronization uses all 12 full
outputs per launch. The first full output took about 17–19 ms and
heavily influenced p95. [Removing the first full output](startup.csv)
gave 10 Hz p95 of 3408 vs 3527 µs and 20 Hz p95 of 3341 vs 3079 µs.
The 10 Hz crop improvement reversed in the second pair. These short
tests support no general change to CIE scheduling.

## EventsCBG shutdown

After data verification, all eight event-based CIE Universe launches
logged a failure to remove the shutdown callback on SIGINT. None of
the eight ordinary CIE launches did. In two extra instrumented crop
runs the guard and destructor entered EventsCBGExecutor::shutdown on
the same object from different threads, with overlapping calls. The
source checks timer_manager on entry, removes the context callback
and resets timer_manager at the end. Concurrent entry could allow
both threads to attempt removal. This is a suspected race. The trace
alone cannot prove the exact internal interleaving.

The [standalone reproducer](shutdown/stop.cpp) uses Cyclone DDS with
no Agnocast, CIE, Autoware or user traffic. On stock Lyrical rclcpp
32.0.3 the diagnostic appeared in 3/5 add_node and 4/5 add_callback_group
runs, versus 0/5 SingleThreaded controls. The patched overlay gave 5/5,
3/5 and 0/5 respectively. All exited zero. Treat this as a separate
rclcpp issue before adopting event-based CIE. No crash was observed.

To repeat on the x86-64 Lyrical image, copy shutdown to a scratch
directory and rename CMakeLists.txt.in to CMakeLists.txt. Source only
the stock ROS environment. From the directory containing that scratch
directory, select rmw_cyclonedds_cpp, run colcon build --paths shutdown
--executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release, then
python3 shutdown/stop.py. The last five trials use an optional Linux
C++ ABI interposer to record shutdown calls. The first fifteen require
no interposition. See [stock logs](shutdown/stock.log.txt) and
[overlay logs](shutdown/overlay.log.txt). For the overlay omit the
stock library path assertion and source the benchmark rclcpp overlay.

## Reproduction notes

Use the [same Lyrical laptop setup](../handoff-990eb5c/README.md) and
990eb5c worker transport. Leave CPU placement unrestricted. No direct
reader topic, busy polling, scheduler priority or thread configurator.
The subscriber has one mutually exclusive callback group. This tests
delivery and dispatch, not parallel speedup across independent groups.

In a scratch directory copy path_benchmark.cpp, fixed_scope.hpp and
cie_benchmark_qos.cpp from src/agnocast_rmw_loan_probe. Make the two
variants from independent copies of the original. Apply path.cpp.patch
to produce path.cpp and path_benchmark.cpp.patch for the native version.
Use probe.cmake as CMakeLists.txt. Source the native Agnocast, patched
rclcpp and standalone CIE overlays. Build the scratch directory as a
plain CMake package with sequential colcon, Clang 21 Release (-O3),
MAKEFLAGS=-j1 and CMAKE_BUILD_PARALLEL_LEVEL=1. Use the native library
only with the native executable. The RMW executable uses the stripped
runtime, with the existing heaphook and rmw_agnocast selected.

Apply case.patch to a copy of experiments/rmw-agnocast/path-case.py.
Pass executable, heaphook, mode and fresh output prefix as positional
arguments. Set PATH_BENCH_EXPECT_RMW to the full RMW library path in
RMW runs. For standalone CIE put the selected worker library directory
first on LD_LIBRARY_PATH and set EXPECT_CIE to the full library path.
The harness checks mapped library identities before starting the writer.
The CIE fixture retains the existing KeepLast(16) announcement override.

| Label | Reader | Harness mode |
| --- | --- | --- |
| native | Agnocast with bundled Agnocast-only CIE | native-cie |
| ste | SingleThreadedExecutor | ste |
| mte | MultiThreadedExecutor, two threads | mte |
| legacy | experimental EventsExecutor | legacy |
| events | EventsCBGExecutor, one thread | events |
| cie | standalone CIE with SingleThreadedExecutor | standalone-cie |
| ecie | standalone CIE built with CIE_EXPERIMENT_EVENT_WORKER, one EventsCBGExecutor thread | standalone-cie |

Native uses Agnocast publishers and subscribers, with Cyclone selected
for the underlying ROS environment. There is no data bridge. All other
rows use the ordinary rclcpp loaned publisher and the same subscription
callback. Check all 60 frame IDs, payloads, retained previous samples
and matching message, pose array and nested string addresses across
processes. Check source rate within 5%. Timestamp after construction
and before publishing, then at callback entry. These measurements
exclude payload generation and the callback's own processing time.

Each of three rounds runs PATH_BENCH_HZ=50, then 50 with PATH_PRESSURE=1,
then 10. Use the table order, its reverse, then legacy, events, ste,
ecie, native, mte, cie. Discard frames 0–9. Compute percentiles per
launch and report the median across launches. CPU seconds include
startup and teardown. Three launches are a screen for candidate changes,
with substantial between-launch variation on this laptop.

Pressure increases 64 poses to 4096 and sleeps 30 ms after checking
frames whose zero-based ID modulo five equals two. The next frame is
due 20 ms after the last publication. Report all 50 timed frames and
a separate fixed subset of 40 excluding the first frame after each
injected stall. This subset is defined by sequence number, independent
of measured latency. It can still include spillover. Keep the full
distribution for judging delivery under backlog.
