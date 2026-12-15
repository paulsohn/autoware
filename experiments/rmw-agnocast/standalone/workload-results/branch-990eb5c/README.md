# Where the branched crop loses time

Six rounds at each rate confirmed a median gap in the original RMW configuration. The earlier large 10 Hz sink p95 penalty did not repeat at the same scale. Shared views helped at 10 Hz. At 50 Hz adding explicit publisher loans gave the lowest RMW median, while views alone gave the lowest RMW p95.

## Uninstrumented comparison

All 84 launches passed. The tap and sink each verified all 5,040 frames. In the 12 loan launches, each of the three writers reported 60 loans per launch (2,160 total). Source rates were 10.00 and 50.01–50.02 Hz. Minimum reported host MemAvailable during the timing matrix was 14,268 MiB.

Median / p95 in µs, medians of six launch statistics per cell.

| Configuration | 10 Hz tap | 10 Hz sink | 50 Hz tap | 50 Hz sink |
| --- | ---: | ---: | ---: | ---: |
| Native Agnocast | 362 / 596 | 602 / 996 | 306 / 549 | 525 / 869 |
| Original RMW (cpp) | 544 / 690 | 846 / 1,022 | 458 / 604 | 706 / 923 |
| RMW CPU control | 570 / 804 | 881 / 1,151 | 431 / 605 | 694 / 887 |
| RMW shared views | 477 / 628 | 744 / 927 | 432 / 568 | 691 / 835 |
| RMW views + loans | 465 / 597 | 746 / 1,001 | 377 / 522 | 620 / 865 |
| Cyclone DDS | 1,353 / 1,544 | 1,774 / 2,017 | 1,183 / 1,412 | 1,581 / 1,881 |
| Zenoh | 1,065 / 1,314 | 1,465 / 1,791 | 923 / 1,131 | 1,201 / 1,475 |

The original 10 Hz sink p95 had been 1,437 µs against 1,047 µs for native over two launches. Here the paired median difference was +24 µs with the RMW faster in three of six rounds. The 50 Hz original RMW median also shifted from 1.13× native in the earlier run to 1.34×. Treat the earlier ratio as one observation.

### What changes with ownership?

Paired sink deltas in µs. A negative value is a reduction. Counts indicate how often the change reduced each statistic out of six rounds.

| Change | Hz | Δ p50 | Lower p50 | Δ p95 | Lower p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| CPU → view | 10 | −132 | 6 | −169 | 5 |
| View → loan | 10 | +9 | 3 | +92 | 2 |
| CPU → view | 50 | −3 | 4 | −44 | 6 |
| View → loan | 50 | −61 | 5 | +55 | 2 |

At 10 Hz the alternate CPU fixture itself ran slower than the original in five of six comparisons for both sink statistics. Comparing modes within the alternate fixture avoids assigning this difference to ownership. At 50 Hz explicit loans helped the median at both tap and sink. Their p95 advantage at the tap did not carry through to the sink.

The 10 Hz RMW view median was 1.24× native, retaining 87.9% of the native advantage over Cyclone DDS and 83.6% over Zenoh. At 50 Hz with loans the median was 1.18× native, retaining 91.1% and 86.0% respectively. Only three of six 50 Hz loan launches were within 1.2× native in the same round. These configurations would need another 56 and 27 µs respectively at the sink to retain 90% against Zenoh with these references held fixed.

Median child CPU time was 1.00–1.13 s for RMW configurations, around 1.02 s for native, and 1.28–1.35 s for the network controls. Largest child RSS was 127–130 MiB for the RMW, 130–131 MiB for native, 122–123 MiB for Cyclone DDS and about 136 MiB for Zenoh. No large aggregate CPU cost accompanied the ownership changes.

## What the correlated traces show

[Stage breakdown](breakdown.csv) gives the median of per-frame sums over the three sink-path deliveries, after ten warmup frames per launch. Times are µs. Source prep precedes the timed path. The five other columns partition each frame from its header stamp to sink entry. Their individual medians need not sum to the median total. The instrumented builds are diagnostic controls. Use the uninstrumented results above for performance claims.

| Hz | Arm | Source prep | Before publish ioctl | Publish ioctl entry to receive ioctl entry | Receive ioctl | Receive return to callback | Two crops |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | Native | 156 | 2 | 89 | 21 | 8 | 475 |
| 10 | CPU | 120 | 95 | 74 | 21 | 194 | 483 |
| 10 | View | 114 | 88 | 84 | 21 | 117 | 446 |
| 10 | Loan | 122 | 41 | 83 | 20 | 113 | 459 |
| 50 | Native | 142 | 1 | 56 | 16 | 4 | 428 |
| 50 | CPU | 107 | 87 | 75 | 19 | 144 | 432 |
| 50 | View | 108 | 99 | 75 | 18 | 80 | 404 |
| 50 | Loan | 133 | 40 | 69 | 20 | 87 | 442 |

All 24 diagnostic launches passed, with 1,440 frames and 5,760 observed deliveries. The first two rounds covered both rates. The 50 Hz loan run in round two had a 1,081 µs sink median and 709 µs in the two crops, compared with 605 and 404 µs in round one. Two additional rounds of all four arms at 50 Hz returned 605 and 673 µs at the loan sink with 397 and 448 µs of crop work. Keep the slow run. There is no direct evidence of its cause. Across all 50 Hz diagnostic frames after warmup, median source preparation through sink was 781 µs for view and 800 µs for loan. A post-stamp improvement can move work into preparation.

The RMW CPU-to-view change brought the three 10 Hz RCL take calls down from 97 to 25 µs in aggregate per frame. Explicit loans cut the interval before the publish ioctl from 88 to 41 µs compared with views. Both effects were visible in each 10 Hz diagnostic round. They explain why the ownership choices matter, although the second effect did not yield a reliable additional 10 Hz sink gain in the uninstrumented trials.

After using loans at 10 Hz, the three receive ioctls together still cost about 20 µs, almost identical to native. The larger remaining difference was **after receive**. The loan configuration spent 113 µs there against 8 µs for native. In the RMW loan path, receive return to successful rcl_wait return accounted for 54 µs, wait return to take entry 21 µs, take 29 µs and take return to callback 6 µs. These stages include software work and scheduling. The wait interval alone cannot establish a scheduler defect.

Native receive and callback ran on the same thread on every recorded edge. Every RMW edge crossed threads, including those with standalone CIE. The tap is a fourth observed delivery, independent of the three on the sink path. These observations apply to this executor and transport setup. They do not establish a lower bound for standard ROS interfaces.

The next focused control should compare receive return to ready, take and callback entry with the same ownership mode. Preserve independent acquisition, publisher-retirement behavior and blocking waits. Recheck the CPU-to-view gain before introducing any transparent backend policy. A generic default would need to respect consumers requesting mutable CPU buffers.

## Protocol

The [previous replay](../four-stack-990eb5c/README.md) identified large first-crop and final-sink gaps at 10 Hz. This follow-up uses its qualified 990eb5c Lyrical binaries, the laptop's installed 2.4.1 driver (srcversion 34573590EB9B33A337CB03B) and the same optimized Universe crop code. All ten files in the earlier hash manifest matched. Each graph uses five processes plus a separate Zenoh router when needed. The source publishes 32,768 16-byte points. Crop 1 sends to a tap and crop 2. Crop 2 sends to the sink. The source starts timing after preparation. Each endpoint timestamps callback entry before validating the frame. A tap and sink observe the same frame on different branches. Subtracting their timestamps would include scheduling differences between subscribers.

### Timing arms

* **native** uses the native-enabled wrapper and bundled CIE for both crops.
* **cpp** replays the earlier rmw_agnocast benchmark binary.
* **cpu**, **view** and **loan** use the same alternate pair of component libraries and rmw_agnocast. CPU requests CPU buffers and publishes ordinary messages. View requests any backend, requires the agnocast backend at both crops and both readers, and uses try_share. Loan retains that reader configuration and fills publisher loans at the source and both crops. The launcher requires 60 loan publications from each writer. This verifies the API and backend, without proving that every dynamic allocation avoided a copy.
* **cyclone** and **zenoh** use the network comparison binaries. All non-native arms use standalone CIE at the crops. The measurements cover the entire configured stack.

Use CPU versus view and view versus loan to separate ownership changes. CPP versus CPU checks how closely the alternate fixture represents the original. This design does not isolate the source loan from either crop loan.

Six runs per configuration and frequency, with reversed order within successive pairs of rounds. Frequencies alternate order by round. The containers run one at a time, each in private IPC and network namespaces, with a 1,900 MiB memory limit and no swap. Source rate must be within 5%. The harness checks both output sequences and payloads. [The frame table](frames.csv) includes all 60 observations per endpoint and launch. Discard the first ten, use the median and linearly interpolated p95 of 50 values, then take the median of each statistic across six launches. [Runs](runs.csv) includes cumulative child user plus system seconds, including startup and teardown, and largest child RSS. The latter is not total graph memory.

[Paired deltas](paired.csv) subtract launch statistics within the same frequency and round before taking the median. A negative value favors the left arm. Report how often the left arm was lower. The [retention table](retention.csv) uses the ratio of differences of launch medians, following the [previous definition](../retained-990eb5c/README.md). It includes counts of rounds reaching each objective. Treat six launches as descriptive evidence. A p95 from 50 frames is sensitive to a handful of observations.

### Diagnostic runs

Separate Clang 21 Release colcon builds instrument the alternate ROS fixture and the native fixture. Both use the same processes as the timing runs. Each process buffers CLOCK_REALTIME markers in memory until shutdown. Markers at the source, crop callbacks and sink carry the original header timestamp. Within each edge, match the sender's Agnocast entry ID to the receiver's successful one-sample receive in that frame's time window. Match poll, wait and take events on the relevant thread. The script rejects inconsistent timestamps, mismatched IDs and incorrect path sums. No diagnostic frames enter the timing comparison.

[Stage durations](stages.csv) are in microseconds. The non-overlapping breakdown of each frame is source stamp to publish ioctl entry, publish ioctl entry to receive ioctl entry, receive ioctl duration, return to callback entry, then crop work from callback entry up to the next publish call. Repeat over three edges and two crops. The tap takes the separate first crop output path. The publish ioctl and callback dispatch may overlap across processes. Do not add the full publish duration to a segment that starts at ioctl entry. The wake marker measures the userspace return from poll or epoll when observable. It includes kernel notification and scheduling. The dispatch interval also includes take and message conversion. Output resize includes the cost of allocating and initializing bytes. Source preparation is recorded separately. [Edge records](edges.csv) contain entry IDs and sampled CPU indices. CPU changes alone do not identify scheduling as a cause.

### Reproduction

The scripts use the existing local benchmark overlays under build/early/generic from the [four-stack fixture](../four-stack-990eb5c/README.md#reproduction-and-limits). They require the prepared Lyrical export, Docker image, device and previous build directories. The timing scripts use unmodified fixture binaries. The two diagnostic trees are generated from copies in the scratch directory. Run from the fixture checkout with this directory copied to build/early/generic/branch-990eb5c. Use a fresh output directory for each replay.

```bash
d=build/early/generic/branch-990eb5c
mkdir -p "$d/crop" "$d/traces"
bash "$d/matrix.sh"
python3 "$d/prepare.py"
bash "$d/build.sh"
bash "$d/profile.sh"
bash "$d/repeat.sh"
cd "$d"
python3 summary.py crop
python3 compare.py
python3 stages.py traces
python3 breakdown.py
python3 verify.py
```
