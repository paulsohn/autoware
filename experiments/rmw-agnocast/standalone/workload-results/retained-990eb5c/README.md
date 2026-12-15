# How much of Agnocast's latency advantage survives the RMW interface?

The [990eb5c laptop replay](../four-stack-990eb5c/README.md) makes the strongest case at the road graph's point-cloud edge. The RMW saved about 5 ms per median delivery over Zenoh, including when the consumer needed a private copy. The 10 Hz branched crop lost much more of the available benefit. Start there if further tuning is warranted.

**Scope of the road percentages.** Both endpoint timings came from a graph with shared views upstream. Completing a private copy at the edge still benefits from those views. The [workload audit](../four-stack-990eb5c/README.md#buffer-ownership-by-workload) identifies which readers opted in. A run with default subscriptions throughout the road graph is still needed to quantify the benefit for unchanged applications.

## Recorded road graph

Each launch replayed 285 three-LiDAR groups with tracking, concurrent odometry and MCAP recording. Times in ms are medians of launch p50 / p95. The last column is the fraction of Agnocast's latency saving over Zenoh retained by rmw_agnocast, evaluated separately for each percentile.

| Grid and endpoint | Agnocast | RMW | Zenoh | Retained p50 / p95 |
| --- | ---: | ---: | ---: | ---: |
| 0.5 m readable view | 2.62 / 5.38 | 2.85 / 5.20 | 8.00 / 12.40 | 95.8% / 102.6% |
| 0.5 m completed copy | 2.75 / 5.71 | 2.97 / 5.74 | 8.05 / 12.52 | 95.8% / 99.5% |
| 0.25 m readable view | 2.39 / 5.03 | 2.65 / 4.89 | 8.03 / 14.48 | 95.5% / 101.5% |
| 0.25 m completed copy | 2.50 / 5.40 | 2.76 / 5.63 | 8.07 / 14.60 | 95.4% / 97.5% |

At 0.25 m the completed-copy median cost an extra 0.257 ms relative to Agnocast, out of a 5.567 ms native advantage. That leaves 95.4% of the advantage, or 65.8% lower latency than Zenoh. These percentages answer different questions.

**Sensitivity.** RMW passed 5/5 launches, Agnocast 4/5, Zenoh 4/4 and Cyclone DDS 0/4. The failed native run missed one recorded group. Cyclone DDS had missing or inconsistent live input groups. Exclude failed runs entirely. No valid Cyclone DDS road estimate exists. The fine grid includes a follow-up RMW/native pair without a Zenoh rerun. Restricting to the one complete planned fine-grid triplet gives 92.6% / 103.8% for view and 91.3% / 96.7% for copy. Across all single-launch combinations, the four road edge p50 percentages stay above 91%, while copy p95 can fall to 85.3% coarse or 86.7% fine. Treat 95% as an estimate.

**Downstream.** From preparation through tracking, RMW p50 / p95 was 26.25 / 38.93 ms coarse and 59.05 / 84.09 ms fine. Zenoh took 29.77 / 45.02 and 68.04 / 113.68 ms. Agnocast's median advantage over Zenoh here was only 6–9%, and its p95 was higher. The fine RMW tracker p95 alone ranged from 80.56 to 119.75 ms. Zenoh won that tail comparison in round one. Native uses loaned input and a downstream Cyclone DDS handoff, while the RMW stays active downstream. These are configuration comparisons. The edge saving cannot be extrapolated to the entire graph.

## Smaller graphs

Each cell gives p50 / p95. The tap is an intermediate observation in the same branched launch. Positive extra time means the RMW took longer than native.

| Endpoint | RMW / native | Extra µs | Retained vs Cyclone DDS | Retained vs Zenoh |
| --- | ---: | ---: | ---: | ---: |
| Path 10 Hz | 1.71 / 1.86 | 31 / 55 | 77.6% / 75.4% | 82.1% / 79.1% |
| Path 50 Hz | 1.89 / 1.45 | 26 / 22 | 76.0% / 86.7% | 75.0% / 83.8% |
| Straight crop 10 Hz | 1.46 / 1.21 | 187 / 144 | 78.3% / 85.9% | 69.4% / 82.5% |
| Straight crop 50 Hz | 1.57 / 1.19 | 160 / 109 | 81.7% / 88.2% | 82.8% / 90.8% |
| Branched tap 10 Hz | 1.57 / 1.47 | 210 / 310 | 80.3% / 77.8% | 70.7% / 67.6% |
| Branched tap 50 Hz | 1.20 / 0.97 | 69 / −14 | 92.7% / 101.1% | 86.4% / 102.2% |
| Branched sink 10 Hz | 1.39 / 1.37 | 250 / 389 | 79.7% / 77.1% | 69.4% / 57.6% |
| Branched sink 50 Hz | 1.13 / 0.81 | 76 / −195 | 93.3% / 113.4% | 86.4% / 128.5% |

The RMW beat both network configurations on every row at both percentiles. Only one of the six final endpoints retained at least 90% at p50 against Cyclone DDS and none did against Zenoh. Summing the savings over those six endpoints and dividing by the sum of the native savings gives **83.2% / 90.4% against Cyclone DDS and 77.1% / 86.9% against Zenoh**. This weights larger absolute advantages more heavily and counts each frequency once. It is neither a fleet workload mix nor a combined latency percentile. The 50 Hz branched p95 result lifts the aggregate and has a wide range across launches.

**Next measurement.** At the 10 Hz branched sink, closing about 168 µs at p50 and 298 µs at p95 would reach 90% against Zenoh with the controls held fixed. Even the most favorable observed launch combination retained only 76.7% / 71.2%. A few microseconds saved on each receive would leave most of this gap. Measure ordinary publication and explicit loans in the same branched fixture with matched native and network controls. Separate publisher preparation, wakeup, take and callback dispatch. The tap already shows a large gap, but subtracting endpoint percentiles cannot locate it.

The [separate ownership control](../four-stack-990eb5c/README.md#explicit-ownership-on-the-rmw) reduced the straight crop median by 11% at 10 Hz and 14% at 50 Hz with direct loans. View alone gave little benefit. The [variable-size Image control](../four-stack-990eb5c/loans.csv) illustrates why preparation matters. Loan delivery p50 fell to 75.7 from 89.3 µs, while total p50 rose to 111.2 from 102.9 µs. Neither control supplies matched native and network arms.

## Synchronization, delivery and resources

* Native's advantage was small or absent in most three-LiDAR cases. At double rate, Zenoh led at 2.31 / 10.37 ms, ahead of native 2.42 / 11.13, RMW 2.85 / 13.43 and Cyclone DDS 2.92 / 12.32. With jitter, RMW beat Zenoh on p50 by 0.85 ms and lost on p95 by 0.89 ms. With competing timers, RMW took 2.49 / 7.66 ms versus Zenoh 2.61 / 7.82. The corrected RMW timer trials ran later, and only 6–16 full groups contributed per launch across these scenarios.
* With a slow sink, RMW and both network controls paired 123/130 outputs per trial versus 57/130 for native. RMW median age was about 1.26 s versus 0.25 s for native. All recovered by the last 12 groups. The populations differ, so a latency retention ratio would reward discarding older work.
* Road CPU seconds were 10.065 and 19.274 for RMW, 13.08 and 22.76 for native, and 13.65 and 25.37 for Zenoh. That is 15–23% less CPU than native and 24–26% less than Zenoh. Container peak memory was 1,100.5 / 1,052 MiB for RMW versus 1,061.5 / 1,513 for native and 1,220 / 1,243 for Zenoh (coarse / fine). RMW fine peak reached 1,594 MiB in the follow-up. No consistent memory advantage over native is established.
* RMW consumed fewer CPU seconds than either network control for all six smaller final endpoints and four ordinary synchronization scenarios. Against native, straight crop cost 5.7% more CPU at 10 Hz and 0.3% more at 50 Hz. Small cases measure child CPU including startup and largest child RSS. Sync CPU includes launch. Road uses cgroup CPU from start signal to source exit. Compare within a workload only.

## Method and replay

[Comparison CSV](comparison.csv) includes all three input medians, launch counts, ratios, absolute differences, savings, eligibility and sensitivity ranges. The source is the [four-stack replay](../four-stack-990eb5c/README.md) committed at 7beffdef9. Use the median of each stack's valid launch statistics, with equal weight per launch. Path uses different executor configurations across stacks. The road edge, crop callbacks and synchronization groups have distinct endpoints. No gateway, GPU, multi-host, virtualized kernel or earlier version results are pooled here.

For each control C, native N and RMW R, retained benefit is 100 × (C − R) / (C − N). Values over 100% mean R was faster than N. As an exploratory reporting rule, require native latency at least 20% below the control and the slowest native launch statistic below the fastest control one. This avoids magnifying tiny or sign-changing denominators. The 20% rule is an analysis choice, separate from the 1.2× engineering goal. All reported road edge and smaller-graph comparisons also qualify at 30%. Compute low and high by choosing one valid launch per stack in every combination. These extremes are sensitivity checks, not confidence intervals. Most arms have two launches.

Run from this directory with Python 3.10 or later. The script reads the adjacent road, small and sync CSV files and replaces comparison.csv. No ROS environment or build is needed.

```bash
python3 analyze.py
```
