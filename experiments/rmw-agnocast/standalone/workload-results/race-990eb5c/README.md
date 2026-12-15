# Can the executor acquire a sample without giving up the worker?

Keep the guarded variant as an experimental candidate. It reduced sink p95 in eight of eight pairs and p50 in seven of eight. At 50 Hz every pair used more CPU. Replicate with longer runs, a fresh Agnocast control and a larger graph before considering a default change.

## Why keep a worker?

Agnocast 2.4.1 signals an eventfd when data becomes available. The subscription obtains a reference during the receive ioctl. The [direct-only tests](../direct-990eb5c/README.md) show the consequence of waiting until the application runs. A shallow publisher can replace older samples, and a departing publisher can retire unclaimed samples.

The experiment keeps the worker armed. During a blocking wait on one subscription, the executor can poll the same routes and acquire samples itself. Only one thread drains a route at a time. A sample acquired by the executor still enters the reader queue, with the usual filtering and lifetime checks. The executor can then report readiness without waiting for the worker to signal it. Both threads can wake on the same arrival, so this does not eliminate the cost of the worker.

* **base** uses the ordinary acquisition worker and selective condition variable from 990eb5c.
* **dual** uses the [earlier competing receivers](../handoff-990eb5c/dual.patch) as a diagnostic reference.
* **race** scopes the wakeup descriptor to matching active waits. It skips waking the executor that just admitted a sample and keeps immediate polls on the original path. It reports ordinary acquisition failures through the reader.
* **guarded** also skips native acquisition on guard-only wakes. If the acquisition lock is busy it stops polling the routes for this wait and blocks on the queue signal. Readers with deadline tracking, admission loss events or a registered new-message callback stay on workers. Registration permanently selects the worker for an ordinary subscription.

## Correctness

Each candidate passed the 25 existing RMW contracts. Each also passed the 90 publisher lifetime trials, including orderly process exit, and 12 paused-reader bursts of 16 ordered values with writer depths 1, 4 and 32. The worker baseline passed the same burst and retirement checks. In the raw logs the word worker means that the explicit direct-only topic switch is unset. The variant line identifies the library.

[The added probe](hold.cpp) exercises two interleavings missed by those contracts.

1. Pause only the executor at entry to ppoll, after wait registration and unlocking the context. Publish 16 values 5 ms apart to a depth-32 reader from a depth-1 writer. Allow 50 ms, destroy the writer, then resume the executor. Both prototypes delivered 16/16 in order with no duplicate. With the baseline library and AGNOCAST_RMW_POLL_TOPIC=/probe, all three direct-only trials returned code 2, meaning the wait failed to report the expected ready subscription. See [direct control](control.txt).
2. Hold a new-message notification callback on the worker after admission, take its sample and trigger an unrelated guard in a wait that includes the empty subscription. The baseline reported the guard within 300 ms. The first prototype waited for the callback to release the acquisition lock even though no route needed draining. The guarded revision returned within the bound.

See the [first probe](hold.txt), [guarded probe](hold-guarded.txt), [initial delivery checks](check.txt) and [guarded delivery checks](check-guarded.txt). These controlled delays do not guarantee delivery on abrupt exit or arbitrary descheduling. Concurrent callback registration during an in-flight admission still needs review before production use.

## Which thread acquired the sample?

The [diagnostic traces](winners.csv) compare the thread returning from the successful receive ioctl with the thread entering RCL take. The graph has one ordered stream at each measured reader. Each rate has one diagnostic launch per variant. Exclude the first ten frames and count the two crops and sink, 150 deliveries total. The tap is a parallel branch.

| Executor acquisitions | 10 Hz | 50 Hz |
| --- | ---: | ---: |
| Worker baseline | 0 | 0 |
| Earlier dual | 116 | 140 |
| First prototype | 99 | 80 |
| Guarded | 103 | 126 |

At 50 Hz in the guarded trace, per-hop median receive-return to take-entry intervals were 6.4–6.7 µs when the executor acquired the sample and 19.5–28.9 µs when the worker did. These are selected populations. A fast executor is more likely to win the race. Use separate uninstrumented launches for the overall effect.

## Timing

Each prototype has its own worker control. The [launch data](runs.csv) use explicit shared views and publisher loans, standalone CIE on the two crop filters, 60 verified frames at both readers and 60 loans per writer. Use frames 10–59 and the inclusive p95. Report medians across four launch statistics in µs. The last column uses the median of [within-pair differences](paired.csv). Negative favors the prototype.

| Candidate | Hz | Worker p50 / p95 | Candidate p50 / p95 | Paired Δ p50 / p95 |
| --- | ---: | ---: | ---: | ---: |
| First | 10 | 790 / 1050 | 774 / 1069 | −15 / +7 |
| First | 50 | 609 / 909 | 593 / 963 | +15 / +35 |
| Guarded | 10 | 768 / 1058 | 733 / 980 | −27 / −68 |
| Guarded | 50 | 655 / 921 | 575 / 770 | −76 / −113 |

The guarded tap p95 rose in three of four 10 Hz pairs (median paired change +5 µs). At 50 Hz it fell in three of four (−57 µs). Median paired aggregate child CPU time per launch changed by −29 ms at 10 Hz and +28 ms at 50 Hz. CPU time covers the entire launch. These are small blocks with changing baseline times. Avoid comparing the two candidate blocks directly.

All 32 timing and eight diagnostic launches verified their frames. Minimum host MemAvailable during launches was 16,002 MiB.

## Replay

Use the prepared [branched crop fixture](../branch-990eb5c/README.md) with the select-wait colcon overlay and tests, Lyrical Docker export, Agnocast 2.4.1 and the local standalone CIE. Copy these scripts, hold.cpp and hold.cmake to a fresh build/early/generic/race-990eb5c under that checkout. Make the linked direct and handoff fixture scripts available at the paths in replay.sh. Run from its root.

```bash
bash build/early/generic/race-990eb5c/replay.sh
```

Individual stages used sequential colcon, Clang 21 Release -O3 and a single build job. The combined wrapper received a syntax check. [Hashes](libraries.sha256) identify the libraries. No driver, native library, Universe or production RMW source changes are required. No new native, Cyclone DDS or Zenoh baseline was measured.
