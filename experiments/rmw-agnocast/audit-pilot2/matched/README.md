# Pilot.2 audit with the matched kernel module

The pilot audit requires the module built from standalone v0.1.0-pilot.2
(4b3a265835a482e38ac35fdee0fd6aa49c8f7841), released 2.4.1 heap hook,
and the corresponding userspace overlays. The kernel module release
is 2.4.1+rmw.1. The ioctl protocol remains 2.4.1. Compatibility runs
are excluded from the pilot audit, including optimization decisions.
Reserve those runs for explicitly labeled comparisons with native
Agnocast. The old loan arm below is a frozen RMW, not native Agnocast.

The [preflight](../require-pilot.sh) opens the device before probing,
keeps the descriptor open through the workload and checks the running
driver, source fingerprint, protocol, actual heap hook registration,
selected RMW and deferred history capability. The source fingerprint
was verified against the pilot build on 7.0.0-44-generic. For another
kernel verify the matching source build before updating the pin.

With the earlier builds available, run from the experiment checkout
with domains 89 and 90 free. Use a quiet host for timing.

```bash
bash experiments/rmw-agnocast/audit-pilot2/recheck.sh --time
```

Omit --time for functional checks alone. Frozen failures are intentional
and isolated in children. The four contract suites use their respective
build trees. The final comparison uses the same portable client controls
and timing boundaries as the [portable experiment](../portable/README.md).

## Functional results, 2026-12-17

The [frozen run](frozen.txt) reproduced all seven failures in 22 cases.
Only the four fixed/String worker handoffs failed with exit 1. Shutdown
before returning an outstanding UInt64 or PointCloud2 loan yielded 139
and 134 respectively. The reentrant Buffer replacement timed out.
The [staged fix](candidate.txt) passed all 22 cases and the allocation
scope check. The [four contract runs](contracts.txt) passed 27/27 each.
The frozen tag still has the three defects. The fixes are separate
candidates, and a successful replay does not update the tag.

The guard accepted the live device and rejected the stored 2.4.1 report,
a mismatched fingerprint, false deferred_history, and compatibility
status when tested against JSON inputs. No rollback was needed.

## Matched Path results

[Runtime and launches](run.txt), [per-frame data](samples.csv), [summary](summary.txt).
All 420 worker control frames and 1,920 timed frames passed content,
retention and applicable address checks. These include the throwing worker
replacement control. Each cell pools 200 post-warmup samples, median/p95
in µs. Construction starts before borrow. The endpoint is callback entry.

| Arm | Publish 10 Hz | Publish 50 Hz | Construction to callback 10 Hz | Construction to callback 50 Hz |
|---|---:|---:|---:|---:|
| Frozen RMW | 15.55/28.49 | 11.17/20.65 | 69.41/119.29 | 50.62/77.20 |
| Staged | 25.20/45.75 | 21.08/37.40 | 74.35/129.24 | 57.86/90.72 |
| Direct helper | 19.44/39.78 | 12.70/18.16 | 73.01/130.04 | 53.20/73.05 |
| Portable fill | 18.46/32.41 | 13.17/23.94 | 75.57/145.52 | 54.41/77.34 |

Portable fill beat staging on median publication time in seven of eight
pairs. Median paired savings were 7.01 µs at 10 Hz and 6.77 µs at 50 Hz.
Construction-to-callback median improved in only three pairs, with median
paired differences of +0.99 and +0.89 µs respectively. The pooled 50 Hz
gain is sensitive to one block. There is no consistent end-to-end win.
Keep the portable API experimental. The different results between sessions
cannot be attributed to the driver alone.
