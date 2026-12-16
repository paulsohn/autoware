# Integrated publisher history replay, 2026-12-16

The candidate exercised deferred reclamation on the physical laptop.
The [earlier host benchmark](../qualification-f174074/README.md) exercised
the fallback. Use the [replay procedure](method.md) and [pinned binaries](manifest)
to distinguish the two configurations. Both kernel modules report 2.4.1.

Production used standalone 63b5ad9 with the packaged driver. The candidate
used the transport and RMW from 6c36e3755 with its matching patched module.
Both used the same patched rcl and rclcpp and the same packaged heap hook.
The candidate contains no separate heap hook implementation patch.
The native reference used the packaged driver after restoration and the
native fixture libraries in [native](native).

## Reclamation and recovery

- In three identical publisher churn trials, production retained 67,286,016
  live bytes after 1,000 small and 256 large publishers. The candidate
  retained zero each time. See [lifecycle data](lifecycle.csv).
- The candidate completed 1,000 mixed-release cycles with 128,000 images.
  Every cycle returned to zero live blocks and bytes at the first sample.
  Held views included reads after context shutdown. Reusable backed pages
  still existed. Production retained 52,900 live blocks and 99,478,400 bytes
  after 100 early-release cycles. These stress cases differ in lifetime
  and duration. Use the identical churn trials for a direct comparison.
- All 25 candidate contract tests passed. Recovery covered 50 replacements
  and 50 shutdowns apiece for single-threaded, multi-threaded and events
  executors. Ten reader and ten writer crash trials passed. All 40 normal
  peer exits reported zero remaining blocks. See [verification](validation.txt).

## Performance

Each cell gives the median of run medians and the median of run p95s.
Each RMW had four Path 10 Hz trials, six Path 50 Hz trials and two trials
per other case. Native had two complete trials per case. Each synchronization
trial includes 12 complete groups and 12 expected timeouts. Only the complete
groups contribute to its latency. Road measures through tracking.

| Workload | Production p50 / p95 | Candidate p50 / p95 | Native p50 / p95 |
|---|---:|---:|---:|
| Path 10 Hz, µs | 67.43 / 94.41 | 59.32 / 82.93 | 44.58 / 53.90 |
| Path 50 Hz, µs | 34.69 / 74.78 | 30.86 / 54.17 | 22.14 / 38.47 |
| Crop 50 Hz, µs | 386.67 / 547.05 | 377.53 / 495.32 | 301.65 / 526.64 |
| Three LiDAR nominal, ms | 2.905 / 10.034 | 2.648 / 10.178 | 2.596 / 11.286 |
| Three LiDAR double, ms | 2.843 / 10.510 | 2.625 / 9.706 | 2.533 / 10.421 |
| Road fine, ms | 60.34 / 95.99 | 57.55 / 80.96 | 60.44 / 82.58 |
| Road coarse, ms | 22.80 / 29.76 | 23.02 / 34.69 | 28.15 / 42.59 |

The reliability benefit is clear on this laptop. The small Path and crop
medians still exceed 1.2 times native. Coarse tracker p95 rose 16.5%
versus production. The two candidate p95s were 29.23 and 40.14 ms.
The second trial also had 9.25 ms source preparation p95. From publication
through tracking, its p95 was 32.40 ms. These percentiles cannot be
subtracted to assign causality. Repeat coarse with source timestamps
before concluding that deferred history increased latency. Driver windows
were sequential and the native road fixture includes a handoff to ROS.
These results compare deployed graphs and cannot isolate middleware cost.

## Completeness

All eight RMW road runs delivered and recorded 285 groups each.
Four of six native runs passed. The first fine-grid failure missed frame
199 on the live path despite successful handoff and recording. Coarse
missed frame 239 in MCAP despite complete live delivery. Neither cause
was established. Each failed trial was repeated once and both repeats
passed. Keep the [failed checks](native-incomplete.txt) and their
[partial timings](native-incomplete.csv) separate from complete runs.

All 27 frames with differing cloud CRCs across twelve complete runs
matched [permutations of the cropped inputs](orders.csv). Widths agreed.
At coarse frame 148 production trial two reported 21 detections versus
22 elsewhere with a different input order. Track counts differed at 12
later frames. Payload integrity does not guarantee identical perception
output.

See [60 verified cases](verified.csv), [timing and CPU](runs.csv) and
[road stages](road.csv). Minimum available host memory was 11,283 MiB.
The native failures remain outside the 60 verified cases.
