# Endpoint codec regression sweep, 2026-12-14

Compare standalone 8dd5131 (a) and 629a9d6 (b) as separate libraries.
The earlier [single-binary test](../../road/endpoint-codecs.md) isolates the
constructor switch. This sweep includes every binary difference and screens
other uses for regressions. Use the same Lyrical Clang 21 Release builds,
patched rclcpp, stock libagnocast, driver and packaged heaphook for both.
Run one workload at a time in the memory-guarded Docker harness.

## What changed outside the road graph

[Paired measurements](paired.csv) are in microseconds. Compare the median
of within-pair ratios for each percentile. Trials are short, and the eight
image pairs come from only two independent launches per build. Treat these
as signals for follow-up. A slow tail on one workload cannot be cancelled
out by a faster median on another.

- First endpoint creation took longer in all eight Python processes.
  Median creation rose from 2.095 to 3.120 ms. First delivery fell from 0.820 to 0.311 ms,
  yet median time through destruction rose from 3.128 to 3.638 ms.
  Moving resolution earlier is consistent with this shift. Steady-state
  lifecycle p50/p95 ratios were 1.009/1.023. See [first uses](first.csv).
- Service round-trip p50 rose in 4/4 pairs at 8 bytes and 3/4 at 64 KiB
  (1.116× and 1.157×). The respective p95 ratios were 1.061 and 0.971.
  This is a separate path from the Image relay. Check session ordering
  and CPU scheduling before attributing it to codec selection.
- Fixed 512 KiB ordinary publication had higher delivery p95 in 7/8
  pairs (1.118×), with p50 at 0.986×. For publisher loans those ratios
  were 0.995 and 0.930. Variable-size delivery p95 was lower in both
  modes. These observations warrant repeating the fixed-copy control.
- Direct wait p50/p95 was 1.006/0.948. The 64-pose Path at 10 Hz was
  1.071/0.930 and at 50 Hz was 0.907/1.058. The mixed-language Image
  relay at 64 KiB improved in all four p95 pairs (0.873×). At 512 KiB,
  p50 changed direction across pairs.

## Coverage and reproduction

The scratch root in autoware-buffer-clean was
`build/early/generic/broad-629a9d6`. Set LYRICAL_ROOT from
`build/agnocast-lyrical/universe-root`, BUFFER_BENCHMARK_ENGINE=docker
and ROS_DOMAIN_ID=87. Use build/early/runtime.sh --stripped for local
tests and the full runtime for the gateway. Keep both installs at distinct
prefixes. Check the loaded librmw_agnocast.so against PATH_BENCH_EXPECT_RMW.
These are experiment records with local build prerequisites.

1. Run the candidate IPC test, 25 RMW CTests, long topics and an idle
   reader after writer exit. All passed. Gateway unit, network, route
   grouping, ownership, owner crash and Cyclone DDS and Zenoh cold races
   passed on one host.
2. Exercise C++ and Python clients against the other language's service.
   The 96 pipelined requests, 12 client cycles, parameter calls and C++
   timing completed. The initial candidate and one of four control repeats
   exited with an invalid rclpy wait-set context during SIGINT shutdown.
   All four candidate repeats passed. Keep the teardown race open.
3. Use [service_timing.cpp](../../service_timing.cpp) with the same build
   at both ends, 100 warm-ups and 1,000 timed requests per size.
   Use [wait_timing.cpp](../../wait_timing.cpp) on /wait_input, 200 warm-ups
   and 5,000 measurements. Alternate AB, BA, BA, AB for these, the Path
   replay with standalone CIE (60 frames, discard ten), and the relay.
4. With LD_PRELOAD set to the packaged hook, run
   `python3 mixed.py /path/to/rmw_agnocast/test/buffer_check`.
   The same candidate relay executable loads each selected RMW. Wait for
   both raw and typed Python callbacks, then validate both payloads.
   Keep 100 round trips after ten warm-ups per size. Run `python3 churn.py`
   in eight pairs using the same four orders twice. Separate iteration
   zero from the following 50 topic creations per process.
5. Use the [publisher loan test](../../publisher-loans/README.md) at
   50 Hz, shortened to 60 frames per case with ten warm-ups. Run AB then
   BA, four rotations per launch. Check frame bytes, order and transfer
   addresses. Run `python3 summarize.py RAW_DIRECTORY > paired.csv`
   on the archived trial layout. The script checks the expected sequences.

## Matched Universe replay

Use the road fixture's 285 three-LiDAR groups, concurrent odometry, stop
filter, clustering, tracking and MCAP recording. Preserve startup frames.
For each stack, apply the mutable XYZIRC transform in Autoware Universe
0e22a8a573 to its adapted combine_cloud_handler.cpp and header. Transform
only the converted private cloud. Motion correction and republishing
individual synchronized clouds are disabled. Cache crop input bytes and
size outside the point loop as in 4c1c287c48. Use the native CPU vector
reference, the existing RMW InputBytes span, and the local Buffer on
network stacks. Verify both loaded component inodes from inside Docker.

Two native fixture launches crashed in crop with direct Buffer access.
Buffer::size() calls a virtual method on the foreign implementation.
Caching from the existing vector reference avoids that call. This is a
likely explanation without a crash backtrace. Two RMW fixture launches
failed during component construction after a broad include overlay
shadowed the adapted crop headers. Reuse the existing cached-span library
for both. All four failed preparations produced zero usable groups.
Keep the signature overlay scoped to the synchronizer.

Use the native bundled CIE on the LiDAR edge and standalone sync CIE
on ROS stacks. The native edge borrows and fills a message. The RMW edge
uses ordinary publication. Each copies the readable cloud for downstream
processing. The native handoff feeds the ROS graph using Cyclone DDS.
This is a system comparison with distinct adapters and downstream stacks.

Read each bag with [check.py](../../road/check.py). Match stamps, cloud
widths and CRCs, confirm tracking and check recorded paths against
odometry and stop counts. Run `python3 road.py RUN_DIRECTORY ... > road.csv`
after writing the check output beside each run as RUN_DIRECTORY.check.
[Road results](road.csv) use milliseconds from first publication to
readable view, completed copy and tracker. Total begins before preparing
inputs, including file I/O. CPU is cgroup seconds over replay, peak is
cgroup memory. Each row represents one launch. A single run per grid
cannot settle a small regression.

## Decision

Keep publication on hold. All six corrected Agnocast and RMW runs passed
live, tracking and bag checks (1,710 groups). Each entry below is
median/p95 in ms from publication. Use road.csv for CPU, preparation,
total latency and network controls.

| Grid | Stack | View | Copy | Tracker |
| --- | --- | ---: | ---: | ---: |
| Coarse | Native | 3.25/5.11 | 3.39/5.41 | 28.86/41.28 |
| Coarse | a | 3.54/6.25 | 3.70/7.39 | 25.95/40.36 |
| Coarse | b | 3.80/6.75 | 3.97/7.81 | 31.94/40.99 |
| Fine | Native | 2.62/4.49 | 2.76/5.02 | 56.04/78.88 |
| Fine | a | 2.98/5.19 | 3.14/6.06 | 54.50/76.54 |
| Fine | b | 2.97/4.88 | 3.10/5.50 | 54.10/77.99 |

The candidate stayed within 1.2× native at the tracker on both grids.
Coarse copy p95 reached 1.44× native, with the control already at 1.37×.
The candidate coarse tracker median was 23% above the preceding control
while fine was 1% lower. Repeat the coarse trio in reverse order before
attributing either difference to codec resolution. Prioritize first-use
cost, service timing and fixed-copy tails in follow-up controls.

The first Cyclone DDS coarse launch had 285 tracker timestamps. Group 1
(zero-based) failed the live payload check before bag validation. Recompute
the crop as in check.py and compare ordered subsets. The output matched
right then left (20,723 points, CRC32 2497254692). The 108,008 top points
were absent. The handoff took 82.52 ms from publication with an 80 ms
sync timeout. This is consistent with a partial synchronization. The
timer start and individual sensor arrivals were unobserved.

The retry missed group 0 entirely at the handoff. Groups 2, 179, 184
and 188 matched only right then left by width and CRC. Exclude both
Cyclone DDS coarse launches from performance ranking. Their CSV rows
retain available timings with checked=0 and no recorded count. The
Cyclone DDS fine run and both Zenoh runs passed. No cross-host claim
follows from these local controls.
