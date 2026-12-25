# Callback traffic, placement and CPU policy

Diagnostic experiment for Candidate C and the refactored native client on the
same driver. Both clients publish a fresh loaned 4 MiB mono8 Image and retain
the previous Image until after checking it. Native uses bundled CIE. Candidate
C uses standalone CIE and opts into the shared Buffer backend. The common
probe derives from the generic payload_matrix fixture (final-19183e3/probe).
Its diagnostic announcement override is confined to the two CIE configuration
topics. Native links its bundled executor only. An initial smoke launch linked
the standalone executor into the native executable, which did not load in the
native installation. The build now selects that dependency only for ROS.

## Controls

Each launch sends 60 frames at 10 or 50 Hz. All frames must arrive in order.
Sequence, size, first and last bytes and payload storage identity are checked,
including the retained previous frame. After the last callback the final
retained frame is fully verified. The first 10 frames are excluded from
timing. The scan count controls additional verification after callback entry.

- 0 checks the endpoints only.
- 1 fully verifies the current frame and checks the previous endpoints.
- 2 fully verifies current and retained frames as in the original workload.

Only 2 represents normal full verification. This measures the effect of prior
callback traffic on **subsequent** delivery. It does not charge verification
to the frame whose arrival ends the measured interval. The verification
interval includes bookkeeping and both checks, before replacing the owner.

The pinned test places the publisher on logical CPU 8 and initializes the
receiver on CPU 6. The callback thread binds to CPU 4 in the first callback.
The runner verifies the recorded sender and receiver CPUs for all frames.
CPUs 4 and 6 share an L3 domain on this laptop. CPU 8 is in the other domain.
This is a placement contrast, not a recommendation for a deployment. Free
runs inherit ordinary scheduling. Policy limits apply only to the callback
core and SMT sibling (4 and 20). Requested limits do not prove a constant
effective clock or prevent idle states.

Every block rotates native, uninstrumented C, and instrumented C. Use only
the first two for delivery and total comparisons. The diagnostic measures
the same RMW return-to-take interval as ../dispatch/README.md. Per-launch
medians and inclusive p95 use 50 frames. Ratios are medians of three paired
ratios. Treat them as exploratory. Check raw rounds for scheduling variation.

## Replay

Start with the prepared Image and dispatch fixtures in the parent directories.
Use fresh output locations and confirm the topology, original limits and
host checks first. These scripts target this laptop. The helper checks
the original limits before requesting sudo. Never run the benchmark as root.

```bash
bash qualification/image/traffic/prepare
cd build/image
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/traffic/matrix.py traffic-auto auto
```

For the limited run, use a second terminal from the worktree root for
`bash qualification/image/traffic/limit-callback`. It waits for traffic-auto
completion, then applies the limits, signals readiness, and restores on
completion, interrupt or a 240-second timeout. In the benchmark terminal
from build/image, have the following waiting before authenticating.

```bash
until test -e limits-active; do sleep 1; done
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/traffic/matrix.py traffic-fixed fixed
python3 ../../qualification/image/traffic/report.py traffic-auto/results.csv traffic-fixed/results.csv
```

A STOP file inside either run directory stops after the current launch.
Check both policies after the helper exits. The original range is 1492514
to 5386028 kHz. The limited run requests 3200000 kHz min and max. The
matrix checks both limits before and after every launch, plus driver identity,
available memory, display, power and swap. The host log samples current
frequencies at those boundaries, not at individual callback instructions.

## 2026-12-24 measurements

63 automatic and 36 limited launches passed, with 5,940 checked and 4,950
timed frames, including separate instrumented runs. Two earlier smoke tests
are outside the matrix. Minimum sampled MemAvailable was 12,360 MiB. After
the run the two policies returned to 1492514–5386028 kHz and the driver
reference count was zero. The checkout still matches C. See summary.csv
and frequencies.csv. Recompute from the saved rounds with
`python3 report.py traffic-auto.csv traffic-fixed.csv`.

Full verification, pinned, median / p95 delivery in microseconds. Ratios
are paired before aggregation, so they may differ from dividing the two
columns. Wait-to-take is the separate diagnostic median.

| Policy | Hz | Native | C | Paired C/native | C wait-to-take |
|---|---:|---:|---:|---:|---:|
| Automatic | 10 | 47.5 / 58.9 | 66.7 / 96.4 | 1.67 / 1.73 | 10.44 |
| Automatic | 50 | 41.1 / 46.7 | 43.3 / 63.5 | 1.09 / 1.40 | 4.59 |
| Limited | 10 | 48.5 / 60.2 | 67.7 / 90.4 | 1.33 / 1.50 | 9.69 |
| Limited | 50 | 43.9 / 53.8 | 47.4 / 67.1 | 1.08 / 1.25 | 4.91 |

At 10 Hz pinned automatic, 0/1/2 scans took 4/1276/2362 µs to verify.
C delivery medians were 68.0/63.4/66.7 µs. With 0 scans the 10 vs 50 Hz
wait-to-take contrast persisted (11.30 vs 4.60 µs automatic, 13.35 vs
4.69 limited). Unpinned, full scans gave C 67.4/102.0 vs native 39.4/51.5
at 10 Hz. Pinning alone did not close the gap.

The callback CPU's median reported frequency fell from 3641 to 2913 MHz.
Only 3/72 limited snapshots were within 2% of 3200 MHz. Full verification
slowed to 2905 µs at 10 Hz. The limited policy did not bring the C delivery
median down at either rate. The rate effect survived both interventions
in every pinned full-scan pair. Neither setting isolates idle-state residency,
cache temperature or publisher-side work. No scheduling policy or source
change is justified by these data. A next discriminating test is to vary
the preceding idle interval within one process, holding payload and average
rate fixed, while measuring wakeup, dispatch and CPU residency separately.
