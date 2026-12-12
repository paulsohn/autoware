# CPU idle sensitivity of local Path delivery

On this laptop, a periodic timer on the reader’s SMT sibling reduced native
Agnocast median latency in all eight rounds. The same change reduced the
rmw_agnocast median in four rounds. This makes background work on sibling
CPUs worth controlling when comparing middleware.

## Matched results

Each cell gives publish-to-callback median and p95 in microseconds. Lower
is faster. The writer and reader ran on separate physical cores throughout.

| Stack | Timer on another core | Timer on reader’s SMT sibling |
| --- | ---: | ---: |
| Native Agnocast with bundled CIE | 44.07 / 66.90 | 35.46 / 58.56 |
| rmw_agnocast with standalone CIE | 65.73 / 100.26 | 62.89 / 105.25 |

The native median fell by 19.5% in the pooled data. Across individual
rounds, the median saving was 7.11 µs. Native p95 improved in six rounds.
Standalone p95 improved in two. The earlier standalone-only experiment
found a median reduction in all four uninstrumented pairs and all four
traced pairs. The larger matched test shows why the size and consistency
of that gain should be treated cautiously.

## How to interpret the result

The timer slept for 500 µs between wakeups. Moving it to the reader’s
sibling reduced the sibling’s median reported C3 residency from about
85% to effectively zero. The reader’s own C3 residency stayed above 75%
at the median. These Linux counters cover the whole launch. They cannot
show the physical core’s power state when a particular sample arrived.

Both conditions had a timer. Its CPU cost was roughly 1% of one logical
CPU. Energy use, hardware frequency, cache occupancy and simultaneous
thread contention were not isolated. This experiment supports recording
CPU topology and background activity in benchmark reports. It does not
establish a production policy for pinning, periodic wakeups or idle states.

## Scope and reproduction

One laptop, ROS 2 Lyrical, blocking waits, one 64-pose Path at 10 Hz.
The publication timestamp follows payload construction. The receiver
checks the payload and shared addresses. Each configuration contributed
eight launches of 60 frames, with the first ten excluded from latency
statistics. Launch order was balanced across all four configurations.
The 400 steady frames per configuration share eight launches.

See the [matched procedure](../../../buffer/JOURNAL.md#2026-12-12--does-the-sibling-timer-narrow-the-gap-to-native),
[per-launch latency and CPU](matched.csv), and [idle counters](matched-idle.csv).
