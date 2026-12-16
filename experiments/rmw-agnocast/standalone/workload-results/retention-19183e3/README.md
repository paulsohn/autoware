# Memory retention after pressure and publisher destruction

2026-12-16. Frozen standalone 19183e39f, Lyrical on the laptop, Clang 21
Release, packaged 2.4.1 heap hook and loaded 2.4.1 driver. No code or
driver changes to the subject. See [measurements](report.txt).

## Fixed publishers reuse memory

The [earlier stress test](../multi-19183e3/README.md) saw physical backing
increase under repeated virtual exhaustion. This test adds quiescent
snapshots at equal points in the payload cycle. Traffic continues on the
same publishers between two pressure phases and after the last phase.
Each pressure phase forces four 2 MiB copies to fail every 32 sequences.
Two readers check the fast and stalled paths as before.

[Shared pool](phases.txt), four publishers, 65,536 successful images and
768 forced failures. Live allocator usage was exactly 209,727,968 bytes
in 113 blocks at all 16 regular checkpoints. The table shows MiB.

| Per-topic sequence | Phase ending | Backed | Backed inside free blocks |
|---:|---|---:|---:|
| 2,048 | Warm-up | 275.07 | 75.00 |
| 6,144 | First pressure | 316.94 | 116.88 |
| 10,240 | Recovery | 316.94 | 116.86 |
| 12,288 | Second pressure | 318.96 | 118.89 |
| 16,384 | Recovery | 318.96 | 118.88 |

After endpoint destruction three near-full virtual allocations and
releases each restored the previous live bytes, block count, total free
bytes and largest free block. Physical backing stayed at 318.96 MiB.
Backed free pages can be reused but still consume memory. Future
exhaustion or different sizes can increase backing again. This is a
minutes-long test with bounded input and acknowledgement flow control.

The [control](control.txt) ran 8,192 frames per publisher without induced
failures. [Separate processes](separate.txt) ran 4,096 frames per publisher
with 192 total forced failures. Each process maintained constant live
usage at its 16 checkpoints. Comparing equivalent stages within a run
avoids treating these different durations as matched throughput trials.

## Recreating publishers leaks the last history in the process pool

The [lifetime test](churn.txt) runs each combination in a fresh process.
Each publishes 256 one-MiB payloads on one topic. The steady case uses
one publisher. Churn uses 32 successive publishers with eight messages
each. No reader exists except in the take case, where every sample is
taken and destroyed and the reader is removed before publisher destruction.
Values below are live MiB above baseline after ROS shutdown before exit.

| Path | Depth 1 | Depth 4 |
|---|---:|---:|
| One persistent loan publisher | 1.0004 | 4.0015 |
| Direct transport, cancel all loans | 0 | 0 |
| Direct transport, publish | 32.0020 | 128.0078 |
| RMW ordinary publication | 32.0117 | 128.0469 |
| RMW loaned publication | 32.0117 | 128.0469 |
| RMW loans with a draining reader | 32.0117 | 128.0469 |

The direct test calls this project's agnocastlib TypeErasedPublisher
with a counting deleter, bypassing RMW publication. It deleted 224 of
256 published payloads at depth one and 128 at depth four. Cancellation
deleted all 256. At depth four, RMW loans retained approximately 4, 8,
32, 64, 96 and 128 MiB after 1, 2, 8, 16, 24 and 32 lifetimes. These
blocks are still allocated. Reusing the topic did not reclaim them.

In /usr/src/agnocast-2.4.1/agnocast_ioctl.c, normal publication returns
expired addresses at line 1056. TypeErasedPublisher::publish invokes
the user-space deleter. The destructor calls REMOVE_PUBLISHER, a
write-only ioctl with topic and publisher ID (agnocast.h lines 238, 346).
Removal at line 2339 calls agnocast_remove_entry_node, which erases the
tree node and frees kernel metadata (agnocast_internal.c lines 233–237).
No payload addresses are returned for destruction. The local AWF checkout
at ea72f8c9 also uses this removal API in PublisherBase. That is source
inspection only. The AWF build was not separately measured.

Keep large publishers alive for the process lifetime where possible.
Treat frequent recreation as an unresolved reliability issue. A fix needs
a safe handoff of unreferenced payload addresses at removal and deferred
reclamation for samples still referenced by readers, including readers in
another process. A destructor must never unconditionally free the last
history. Verify exactly-once destruction, a reader holding a view across
removal, last-reader exit, large histories and repeated topic reuse.

## Diagnostic and reproduction

The probe reads only the writer's own pool with pread. It assumes the
x86-64 layout in the local rlsf 0.2.3 src/tlsf.rs and the 2.4.1 hook's
TLSF configuration. This is a diagnostic assumption about private layout.
It checks two 8 GiB chunks, aligned sizes, sentinel flags, complete
accounting and an 8 MiB borrow/free calibration. Live bytes include
allocator overhead. SEEK_DATA and SEEK_HOLE totals must agree with
st_blocks. Free backing counts only full pages inside free blocks after
excluding their headers. No pages are discarded or overwritten.

Use the [same prepared fixture](../recovery-19183e3/README.md).
From autoware-buffer-clean with its sibling experiment checkout run

```bash
h=build/early/generic/retention-19183e3
d=../autoware-rmw-transport/experiments/rmw-agnocast/standalone/workload-results/retention-19183e3
mkdir -m775 "$h" "$h/churn"
cp -r "$d/probe" "$d"/*.sh "$d/report.py" "$h/"
cp -r "$d/churn/probe" "$d/churn"/*.sh "$h/churn/"
bash "$h/compile.sh"
bash "$h/suite.sh"
bash "$h/churn/run.sh" > "$h/churn.log" 2>&1
python3 "$h/report.py"
```

Run python3 on the archived report.py to verify the saved text logs.
Host MemAvailable stayed at or above 15,299 MiB across the final runs.
