# Transport acquisition on a single-publisher Path

The receive ioctl was the largest stage between worker wake and admission.
The installed Agnocast 2.4.1 driver allocates a temporary array for the
requested publisher mapping capacity on every call, even when the receiver
needs no new mappings. The default request is 1,024 entries of 24 bytes
on this x86-64 host. A 16-entry diagnostic request reduced that temporary
allocation from 24 KiB to 384 bytes. It left the user array, message depth,
loan ownership and number of messages per batch unchanged.

**Keep the full capacity in production.** The reduced capacity is only a
one-publisher diagnostic. The mapping code can return ENOBUFS after the
receive has already changed subscription state. Retrying with a bigger
array would not be a transparent fallback.

## Acquisition baseline

Three instrumented launches per load. Each cell is a median in µs over 150
timed frames from [the profile](profile.csv). Acquisition starts after
poll and ends on entry to Reader::admit. Read includes the eventfd read,
mutex spans acquisition of the process mapping lock, and construct covers
subscriber loan construction, including the topic string and control block.
The per-stage medians do not sum. The small lock times describe this
fixture only. Steady state excludes initial publisher mapping.

| Load | Read | Mutex | Receive ioctl | Map and unlock | Construct | Acquisition |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 Hz | 3.86 | 0.23 | 7.33 | 0.20 | 1.66 | 14.63 |
| 50 Hz | 3.53 | 0.08 | 6.13 | 0.18 | 0.94 | 12.00 |
| 50 Hz with stalls | 3.33 | 0.21 | 6.88 | 0.19 | 1.13 | 13.72 |

## Vary only the request size within a launch

Four launches per load, alternating capacities in ABBA blocks, reversing
the pattern in rounds 2 and 3. Pair adjacent timed frames, requiring one
of each capacity in every pair and exactly one receive and admission on
the same worker for each frame. The [paired observations](size.csv)
include 100 pairs per load. Deltas are medians of small minus full in µs.

| Load | Full ioctl | Small ioctl | Δ ioctl | Δ acquisition | Faster ioctls |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 Hz | 7.93 | 4.85 | −3.06 | −3.23 | 96/100 |
| 50 Hz | 6.50 | 3.95 | −2.54 | −2.42 | 96/100 |
| 50 Hz with stalls | 6.06 | 3.77 | −2.21 | −2.34 | 97/100 |

The size-sensitive cost is consistent with allocating, clearing and freeing
the temporary array. These are userspace timestamps around the ioctl, so
they do not separate those operations or rule out preemption. Adjacent
frames share machine state and should not be treated as independent runs.

## End-to-end check without timing probes

[Six paired rounds](control.csv) per load used the same binary with
fixed capacity throughout each launch. Order was AB, BA, BA, AB, AB, BA.
Values are medians across launches in µs. The paired change is computed
before aggregation and can differ from subtracting the table columns.

| Load | A full p50 / p95 | B small p50 / p95 | Paired Δ p50 / p95 | Lower p50 / p95 pairs |
| --- | ---: | ---: | ---: | ---: |
| 10 Hz | 76.55 / 113.23 | 70.63 / 103.51 | −3.55 / −3.17 | 4 / 4 |
| 50 Hz | 59.12 / 95.84 | 56.34 / 99.78 | −4.68 / −4.92 | 4 / 3 |
| 50 Hz with stalls | 60.41 / 10233.43 | 59.40 / 10216.39 | −9.89 / −10.50 | 4 / 4 |

The end-to-end results are noisy. At 50 Hz p50 changes ranged from
−31.2 to +1.9 µs. The ioctl result is more consistent than the callback
benefit. Child CPU seconds include startup and teardown and show no
consistent improvement. The intentional stalls dominate pressure p95.
All 57 launches across the three blocks delivered 3,420/3,420 frames.
The minimum reported host memory available was 14,494 MiB.

## Reproduction

Use [the executor fixture](../executors-990eb5c/README.md#reproduction-notes)
and ordinary worker mode, standalone CIE, unrestricted affinity, Clang 21
Release and memory-limited sequential colcon. Build agnocastlib separately
from tree d967902b8fe3eee6c8e748c7c2de0acb6a1f9913 with each indicated
patch applied at its package root. Prepend its installed lib directory to
LD_LIBRARY_PATH and include the libagnocast.so inode in the harness checks
alongside the RMW and CIE. Keep each launch inside an isolated IPC namespace.
Use 50 Hz, 50 Hz with PATH_PRESSURE=1, then 10 Hz each round. Verify 60
ordered frames and all three shared addresses, require rate within 5%,
and discard the first ten frames for timing.

* Apply [profile.patch](profile.patch) for baseline transport markers and
  use the [RMW markers](../executors-990eb5c/trace.patch). Save the trace
  before temporary directory cleanup. Sort both libraries' appended
  records by steady time and match them to writer and reader clock windows.
* Apply [size.patch](size.patch) on top for the within-launch comparison.
  Set REVERSE_PAIR=1 only in rounds 2 and 3. Match the recorded full or
  small marker in each window rather than inferring capacity by frame ID.
* Apply [control.patch](control.patch) alone to clean sources and use the
  uninstrumented RMW for the callback comparison. Leave PATH_ONLY_SMALL_CAPACITY
  unset for A and set it to 1 for B. These environment variables are only
  for the scratch fixture.

The loaded module and installed DKMS module reported srcversion
34573590EB9B33A337CB03B. The installed agnocast_ioctl.c matched the standalone
source with SHA-256 39e0670646d58467db0324a83dad335a6f046bf357177ce613ccb1ce47fe7354.
The driver was not modified or reloaded.

## Candidate for a separate driver experiment

The [upstream receive and take handlers](https://github.com/autowarefoundation/agnocast/blob/30b4e9b6/agnocast_kmod/agnocast_ioctl.c#L2986-L3090)
both allocate before the mapping check. The [native callback path](https://github.com/autowarefoundation/agnocast/blob/30b4e9b6/src/agnocastlib/src/agnocast_callback_info.cpp#L44)
also requests the full capacity. A shared improvement could benefit both
implementations. There is no new native timing comparison here.

Consider skipping allocation when the subscriber has no pending mapping
update. Check this under the lock protecting publisher membership and
allocate before advancing the receive cursor or acquiring references.
If allocation requires dropping a lock, repeat the lookup and validation
after reacquiring it. Preserve zero initialization, capacity validation and
the ioctl ABI. Test first delivery, late join, publisher replacement, more
than 16 publisher processes, concurrent receives, allocation failure and
teardown before comparing the real driver with the current one.
