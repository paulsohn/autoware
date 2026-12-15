# Worker notification on the branched crop graph

Keep the current selective condition variable (CV). The pipe reduced 10 Hz tail latency in seven of eight pairs. Median gains changed direction between blocks, the 50 Hz tail result depended on the measurement window, and the traces did not establish a faster wakeup. The evidence does not justify the extra descriptors and wait logic as a default.

## What the baseline spends

The [Buffer investigation](../meta-990eb5c/README.md) located the largest remaining receive interval between admission and wait resumption. Two further 10 Hz traces split that interval across the three deliveries on the sink path. Each range below covers two launch medians in µs.

| Stage | 10 Hz | 50 Hz |
| --- | ---: | ---: |
| Acquire registry lock | 0.48–0.53 | 0.34–0.38 |
| Select first matching waiter | 1.34–1.71 | 0.89–0.96 |
| Enter notify_one through first readiness check | 47.2–50.8 | 25.5–41.7 |
| Evaluate readiness predicate | 6.3–6.7 | 3.3–3.5 |
| Unregister and filter through end of rmw_wait | 1.3–1.4 | 1.1–1.2 |

The notification call itself took 7.2–8.4 µs at 10 Hz, included in the signal-to-scan interval when the caller finishes first. The executor can run before the notifying thread returns. The signed signal-end-to-scan interval in [the stage data](split.csv) preserves this overlap. The first readiness check here means the predicate entered after the wait primitive reacquires the context mutex. The elapsed interval includes waking, scheduling and mutex reacquisition. It cannot identify a scheduler defect. Stage medians need not add.

## Blocking pipe experiment

Replace only the ordinary condition variable path with a nonblocking pipe per blocking wait set and a blocking ppoll. The worker acquires and admits messages before waking matching wait sets. It writes a one-byte hint. A full pipe already carries a wakeup. The executor drains up to 256 bytes per wake and checks readiness under the same context lock. It retains the original timeout deadline across retries. Mixed waits with direct readers still use their existing eventfd. No spinning, affinity changes or kernel modifications.

This experiment tests whether a different wakeup mechanism reduces the handoff cost. It adds two descriptors per participating wait set, a read and write path, timeout handling and new failure cases. It retains the original publisher loans, shared views, reservation policy and metadata codec.

In the separate diagnostic builds, signal-to-scan time at 10 Hz was 44 and 58 µs with the pipe versus 47 and 51 µs with the condition variable. At 50 Hz it was 45 and 53 µs versus 26 and 42 µs. The pipe signal call itself took 11.6–12.1 µs at 10 Hz. The two diagnostic blocks ran at different times. They provide no consistent evidence of a faster handoff. Across all 1,200 timed hop observations, the worker and returning executor were on distinct logical CPUs at the measured points.

## End-to-end timing

Use [uninstrumented launches](runs.csv) for latency. Each pair ran the same branched crop input for 60 frames at the specified rate. Require ordered frames at the tap and sink and 60 loan calls per writer. Each launch contributes one p50 and one inclusive p95 over frames 10–59. The values below are medians across eight launches per arm at each rate, in µs. The final columns compare matching rounds. Negative values favor the pipe.

| Sink rate | CV p50 / p95 | Pipe p50 / p95 | Median paired Δ p50 / p95 | Lower p50 / p95 pairs |
| --- | ---: | ---: | ---: | ---: |
| 10 Hz | 742 / 1060 | 713 / 960 | −15 / −101 | 4 / 7 of 8 |
| 50 Hz | 653 / 896 | 620 / 916 | −19 / +20 | 5 / 3 of 8 |

The paired median p50 difference changed from −69 to +16 µs at 10 Hz and from +4 to −62 µs at 50 Hz. At 10 Hz the paired p95 difference was −152 then −38 µs. Excluding five additional frames left the 10 Hz p95 improvement in seven pairs (−62 µs) and reversed the 50 Hz p95 difference (−47 µs in aggregate, five lower pairs). Retain the original window for the decision. Median paired child CPU time changed by −5 ms per launch at 10 Hz and +2 ms at 50 Hz. Minimum sampled host MemAvailable across all 40 launches was 16,414 MiB.

The first four rounds ran 10 Hz before 50 Hz, alternating CV/pipe order as AB BA BA AB. The second block reversed both the rate and arm orders. See [each pair](paired.csv), [block summaries](blocks.csv) and the [sensitivity check](windows.csv) that also drops frames 10–14. The extra cutoff only checks sensitivity to the early resize costs seen in the previous study. No new native or network reference was timed.

## Verification and replay

Use the same prepared [Lyrical fixture checkout](../meta-990eb5c/README.md#replay) with the select-wait tree, crop overlays and branch probe. Copy this directory's scripts into a fresh build/early/generic/notify-990eb5c under the fixture checkout. From its root run

```bash
bash build/early/generic/notify-990eb5c/replay.sh
```

The individual stages ran sequentially with Clang 21, colcon Release -O3, one build job, Agnocast 2.4.1 and standalone CIE at the crops. The consolidated replay script received a syntax check. Load the diagnostic RMW libraries only through the probe launcher, which supplies stage_mark. The [library hashes](libraries.sha256) identify the tested builds.

All [25 contract cases](contracts.txt) passed for the pipe prototype. The first wrapper attempted a secondary skip check against a missing log. The captured CTest output directly confirmed 25 passes and zero skips. The replay wrapper now saves that log and checks the pass count.

For each diagnostic launch, match the worker's receive and signal on the same thread to the executor's final scan and take on the returning thread. The ordered fixture has one cloud input per hop. Sum intervals over the two crops and sink per frame, then take the median over frames 10–59. [CPU observations](placement.csv) sample processor IDs at signal and scan. They cannot rule out intervening migration. The tap runs concurrently and is outside the three-hop sum.
