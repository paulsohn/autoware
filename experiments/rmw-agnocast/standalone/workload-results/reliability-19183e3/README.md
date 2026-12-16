# Publisher loan reliability at the reservation boundary

The purpose is to verify that the 8 MiB reservation budget affects the
cost of publication without changing delivery or lifetime guarantees.
Tested the frozen standalone 19183e39f implementation using the same
[release binary and laptop](../final-19183e3/README.md).

## What the probe checks

The writer and reader are separate processes. Each publisher predicts the
next reservation from the last successful payload size. The 8 MiB budget
covers outstanding speculative capacity on that publisher. It excludes
retained samples, active history, other publishers and the fallback copy.
The test probes one byte below, at and one byte above the cap, a half-full
reservation and one byte below half, an empty frame, and 16 MiB images.

Each concurrent batch starts with a priming publish. Four threads borrow
from one writer, then four newly created threads cancel one loan and
publish the other three. All four borrows finish before publishing starts.
The test checks total granted capacity and recovery, verifies every byte
and validates payload address identity on the reader against the actual
reservation. Transfer counts vary with which loan is cancelled. The
reader checks unique IDs per batch without prescribing ordering among
simultaneous publications. Acknowledgements keep traffic below history
depth. Four views span both transfers and copies. The reader rechecks
all four after destroying the subscription and observing publisher process
exit. The Image header and endianness field carry test metadata.

## Reproduce

Use the same prepared autoware-buffer-clean checkout, Docker Lyrical root,
Agnocast 2.4.1 driver, colcon and Clang 21 Release flags as the frozen run.
Start in the fixture checkout with a fresh scratch directory.

```bash
v=build/early/generic/reliability-19183e3
src=../autoware-rmw-transport/experiments/rmw-agnocast/standalone/workload-results/reliability-19183e3
mkdir -m775 "$v"
cp -r "$src"/{probe,*.sh,summary.py} "$v/"
bash "$v/run.sh" 6 120 >"$v/run.log" 2>&1
bash "$v/extended.sh" 1200 >"$v/extended.log" 2>&1
bash "$v/control.sh" 1200 3600 >"$v/control.log" 2>&1
cd "$v"
python3 summary.py
```

The final probe adds optional acknowledgement cleanup for the last
control. The original short and extended runs preceded that test-only
change. Each script starts a new container. Peak values cover all rounds
within that container. The control uses fresh processes for each round.

## Results and decision

All five runs completed. Across 6,126 concurrent batches, 24,604 images
were published and verified, and 6,126 additional loans were cancelled.
No cgroup limit hits or OOM events were reported. The largest observed
container peak was 553 MiB. See [short runs](run.txt),
[extended run](extended.txt) and [memory control](control.txt).

In the 1,200-batch control, cgroup slab use grew from 3.37 to 7.31 MiB
between seconds 3 and 13. With acknowledgement cleanup over 3,600
batches it went from 7.62 to 7.77 MiB between seconds 17 and 52.
Shared memory stayed at 220.14 MiB across those samples. Anonymous
memory stayed near 92 MiB. This is consistent with per-file overhead
in the harness. Short tests and sequential controls do not establish
leak freedom. The tests did not force an actual shared allocator failure.

Keep the current bound for now. Raising it for every publisher would
increase how much speculative storage can coexist with history and reader
retention. For a future large-image experiment compare a bounded opt-in
reservation against the current copy fallback under multiple publishers
and stalled readers. Require allocation failure recovery, bounded memory
and verified delivery before timing. Do not extrapolate from one writer.
