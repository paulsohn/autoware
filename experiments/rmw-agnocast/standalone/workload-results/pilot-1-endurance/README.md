# Pilot.1 standalone rehearsal, 2026-12-16

The 900-second integrity check passed. Long-run memory stability remains open.
This is single-host functional evidence. No latency or production claim follows.

## Reproduction

Use standalone qualification/pilot.1 commit c689e1c. Its parent is the frozen
v0.1.0-pilot.1 (5735c68), paired with rmw-agnocast-v0.1.0-pilot.1 (b79e7968fa).
The commit adds only the harness and its instructions. Follow qualification/README.md
from a fresh shell. For this run the Ubuntu 24.04 KVM guest had two vCPUs,
2750 MiB RAM, 700 MiB /dev/shm, kernel 7.0.0-44-generic and loopback only.
We used Ubuntu 26.04 Lyrical userspace in a chroot with the previously verified
clean standalone colcon Release build (GCC 15.2, -O3, tests enabled for the
RMW and gateway), patched rcl and rclcpp, packaged 2.4.1 hook and driver
2.4.1+rmw.1. The first event records the actual guest module source ID
D4B462B6C139F3CCA296C16 and deferred history support. The host's stock
driver was outside the guest. Host MemAvailable stayed above 8,200 MiB.

Run from the standalone workspace with the environment from qualification/README.md.

```bash
python3 qualification/endurance.py --workspace "$PWD" --output /tmp/rehearsal --seconds 900
python3 qualification/review.py /tmp/rehearsal/events.jsonl --seconds 900
```

[events.jsonl](events.jsonl) contains every JSON event from the guest serial
console, with line endings normalized. The embedded runner and worker matched
the committed files by SHA-256. Review also rejected deliberately shortened
logs, failed summaries, stalled counters and inconsistent totals. Payload
controls rejected corruption, repetition and gaps. In a separate early stop
test the runner drained 114 of 114 messages and reported interrupted with
no cleanup errors. That partial run was excluded.

## Outcome

All 17,824 messages arrived in order with matching content. The worker cycled
8,769 endpoint pairs. Each of 15 rounds included one verified MCAP window
(1,895 records total), one Cyclone export, replacement after killing a publisher
and a subscriber (30 replacements total) and three contract tests. All 45
contract invocations completed. Gateway and peer recovery checks verify renewed
receipt only. The recorder did not run between windows.

| Worker | First / final RSS KiB | First / final anonymous KiB | Peak pool KiB | Peak threads / FDs |
|---|---:|---:|---:|---:|
| Writer | 58,132 / 58,180 | 29,640 / 29,652 | 440 | 14 / 41 |
| Reader | 58,392 / 58,436 | 29,712 / 29,720 | 444 | 15 / 46 |
| Churn | 58,032 / 66,468 | 29,732 / 38,168 | 24 | 14 / 44 |

The 90 samples show steady anonymous growth in the churn process even though
the 64 MiB guard did not trip. Peak global shared memory use was 14,573,568
bytes. RSS and module references cannot establish loan or allocation counts.

## Separate diagnostic controls

Run [inspect_churn.py](inspect_churn.py) in the same sourced shell, from this
directory. Each command uses a fresh process. The saved script consolidates
the variants, including the final Linux glibc trim probe. Earlier controls
ended before that probe. The guest also passed an optional stop file.
Columns after sample give completed cycles, anonymous KiB, default callback
group entries, expired entries after GC and traced Python bytes (zero if off).

```bash
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --trace
RMW_IMPLEMENTATION=rmw_cyclonedds_cpp python3 inspect_churn.py --trace
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --trace --separate
```

Repeat without --trace for resident memory. In [inspect-new.txt](inspect-new.txt)
both RMWs added five expired weak references per pair on rclpy 10.0.11.
After 2,000 cycles both had 10,000 expired references. The top Python allocation
was callback_groups.py line 51, growing by 1,222 KiB from cycle 100. A new
callback group per pair (--separate) left nine default entries and zero expired.

```bash
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --separate --count 10000 --interval .001
RMW_IMPLEMENTATION=rmw_cyclonedds_cpp python3 inspect_churn.py --separate --count 10000 --interval .001
```

With scoped groups and tracing off, anonymous RSS from cycle 100 to 10,000
grew by 3,244 KiB on the pilot and 640 KiB on Cyclone DDS
([inspect-long.txt](inspect-long.txt)). This residual needs investigation.

```bash
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --separate --count 5000 --interval .001 --only reader
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --separate --count 5000 --interval .001 --only writer
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --separate --count 5000 --interval .001 --only empty
AGNOCAST_RMW_POLL_TOPIC=/pilot/churn LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --separate --count 5000 --interval .001
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --separate --count 5000 --interval .001 --only idle
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --separate --interval 0
LD_PRELOAD="$AGNOCAST_HOOK" python3 inspect_churn.py --separate --interval .010
```

From cycle 100 to 5,000 the reader-only, writer-only, pair without publication
and direct-poll variants grew by 1,648, 1,652, 1,576 and 1,588 KiB respectively
([isolate.txt](isolate.txt)). The idle control grew by 16 KiB. Without sleeping
and with 10 ms sleeps, growth to cycle 2,000 was 596 and 608 KiB. A final
malloc_trim(0) reduced each by 12 KiB ([burst.txt](burst.txt)). This does
not prove a native leak. Next isolate Python from native endpoint creation
with a C++ control and count retained allocations before an eight-hour run.
