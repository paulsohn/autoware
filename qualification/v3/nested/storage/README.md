# Storage visitor qualification

The [hybrid qualification](hybrid/README.md) supersedes the selective-only
timing results below. This page records the earlier comparison at 02b176c.
At the current revision the same commands test the hybrid visitor against
the baseline and the missing-library control.

Compare Pilot 5 (8064a21) with the same RMW candidate in two environments.
In the first, message packages have no storage libraries. In the second,
the new generator builds those libraries from the same message definitions.
The application executables and DDS-independent IPC path stay fixed.

## Reproduce

Use the Lyrical container inputs in [the nested replay](../README.md),
including its recorded fixtures, installed split native probe and original
Pilot 5 overlay. Use the extended 3.0.0 module (EC5AE9753A89A370697274E)
with no other users. Run from this worktree's root. The only external
source argument below is the directory containing the two Autoware message
packages. Builds run sequentially at Release optimization. The launcher
checks free memory and caps the container at 6 GiB.

```bash
s=qualification/v3/nested/storage
bash "$s/prepare" /path/to/autoware_msgs
bash "$s/container" transport
bash "$s/container" native
bash "$s/container" smoke
bash "$s/container" generate
bash "$s/container" middleware
bash "$s/container" tests
bash "$s/container" tests visitors
bash "$s/container" faults
bash "$s/container" patterns
bash "$s/container" replay
bash "$s/container" cost
bash "$s/compare"
python3 "$s/compare.py"
```

The smoke test builds the extension and a new interface package together
in one colcon invocation. Only the supported dynamic message exports a
visitor. The controls cover fixed fields, bytes, packed booleans and a
bounded vector. To isolate the effect on existing applications, the
comparison builds only the new targets from unchanged Autoware perception
and planning package sources. It uses installed Lyrical message sources
with a small CMake driver for nav_msgs, sensor_msgs and std_msgs. The
original application typesupport stays installed. The two CTest runs
use the same RMW with and without sensor_msgs and std_msgs visitors.

## Results

All 44 RMW tests passed in each configuration. The layout test now checks
that the received fields belong to the pool, even if a same-process reader
could dereference private storage. Valid direct loans must keep the root.
The old test assumed a different root for every mixed loan and failed at
the first repaired label. The transport test covered range boundaries,
cancellation and deferred returns. The unmodified split native client
matched the writer and reader addresses for all 2,039 replay samples
using the updated transport.

[Storage observations](storage.csv) matched across two orders. Pilot 5 and
the overlay with no visitors each replaced 600 of 1,000 roots in the
balanced patterns and 94 of 2,039 in the replay. The generated arm
replaced none, preserving all 540 observable shared classification
siblings. All 300 mixed or private inputs per pass arrived with valid
values. Retaining a root does not mean a private payload avoided a copy.
These are fixture frequencies, not fleet estimates.

The fault arm rejected a different hash version and an incompatible size.
It also threw after replacing the private header on 20 DetectedObjects
samples. All 20 recovered the original value through whole-message copy.
This does not simulate exhaustion of the pool needed by the copy itself.

## Timing

Wall time in µs around rclcpp publication only, median / p95. These are
medians of six matched [blocks](blocks.csv), with 20 warmups and 200
measured publications per case per block. All three arm orders and their
reverses ran on the same laptop with writer CPU 4 and reader CPU 6.
Message preparation, acknowledgment and callback dispatch are excluded.
No dedicated quiet window was requested. See [the full table](cost.csv).

| Case | Pilot 5 | No visitors | Generated |
| --- | ---: | ---: | ---: |
| 100 detections, shared | 7.04 / 7.69 | 6.90 / 7.75 | 4.74 / 5.20 |
| One empty footprint | 26.43 / 30.50 | 26.54 / 30.03 | 4.75 / 4.94 |
| One private footprint | 26.20 / 30.08 | 26.34 / 28.76 | 5.62 / 5.90 |
| One private frame ID in 512 poses | 25.83 / 29.65 | 25.64 / 28.10 | 11.25 / 11.61 |
| Fully private Path | 25.92 / 29.74 | 25.76 / 27.88 | 27.82 / 31.44 |

Fully private Path was slower in all six blocks. Every private allocation
needs replacement, and inspection and revalidation add work. Keep this
case visible when evaluating a policy for dense private input. This
focused comparison does not qualify the complete graph or endurance.
