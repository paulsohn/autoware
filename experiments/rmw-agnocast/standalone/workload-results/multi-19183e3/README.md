# Four publishers with an intermittently stalled consumer

2026-12-16, frozen standalone 19183e39f, Lyrical Docker fixture and
stock 2.4.1 driver. The [previous check](../recovery-19183e3/README.md)
tested a single publisher. Here four topics each carry an eight-image
cycle of 8, 8, 4, 1, 9, 9, 8 and 8 MiB. Each writer checks the next
reservation against its own previous successful image. All processes
check the middleware library path. Release uses the frozen binary.
UBSan covers the middleware only.

There are two reader processes, each with four subscriptions. A writer
waits for the fast reader to verify every byte and acknowledge the frame.
The slow application takes nothing for eight publications, then drains
until it verifies the latest sequence. Its background worker may continue
acquiring data. The queue uses KEEP_LAST(2). Both readers check source,
sequence and contents, and recheck one retained view per topic after
subscription destruction and publisher process exit. This is a bounded
stress test with explicit flow control. It cannot predict loss rates for
an independently clocked stream.

## Problems found while designing the test

- The [first shared](shared.txt) and [separate](separate.txt) runs exited
  successfully despite errors at rcl/node_type_cache.c:219. Same-node
  entity setup and teardown overlapped. Installed Lyrical rcl 10.4.5
  marks publisher and subscription init and fini as non-thread-safe.
  Its type cache updates registration counts by reading and writing a
  hash map entry. [Serializing lifecycle calls](serialize.diff) eliminated
  the symptom while publication and reception remained concurrent.
  The runner now rejects logged errors as well as failed processes.
- The [first extended test](racy.txt) assumed four concurrent publication
  failures must all return BAD_ALLOC after exhaustion. A failed publish
  consumes its loan, releasing up to 8 MiB for another writer. A successful
  copy would send the unnumbered diagnostic image. The run reported both
  an unexpected copy result and an unexpected image. It did not capture
  the individual return code, so that sequence is inferred.
- The [revised probe](reservations.diff) keeps the reservations on separate
  loans until all four 2 MiB copies fail. A control allocation is refused,
  then succeeds after one reservation is returned while pressure remains.
  The first [control attempt](elided.txt) was invalid because Clang removed
  the malloc/free pair at -O3, verified in the disassembly. The final
  probe calls malloc through a volatile pointer and checks pool membership.
- Pressure uses uninitialized 64 MiB then 1 MiB blocks until refusal.
  This exercises virtual pool exhaustion without filling physical RAM.
  Four writers in one process share a single pressure fixture. In separate
  processes each writer exhausts only its own pool. The next successful
  image must use the expected reservation and arrive intact.

## Reproduction

Use the prepared autoware-buffer-clean fixture and the recovery UBSan
install. Run from the fixture root. The suite builds the probe with
colcon and runs each container sequentially. Each container has a 1900 MiB
limit and an additional 1200 MiB stop threshold. The host runner monitors
available memory separately.

```bash
m=build/early/generic/multi-19183e3
d=../autoware-rmw-transport/experiments/rmw-agnocast/standalone/workload-results/multi-19183e3
mkdir -m775 "$m"
cp -r "$d/probe" "$d"/*.sh "$d"/*.py "$m/"
bash "$m/suite.sh"
python3 "$m/report.py"
```

The two extended runs use a minimum period of 2 ms per writer. Each
writer still waits for acknowledgement. The control omits forced failure
and the associated barriers. Pool sampling reads file extent metadata
with SEEK_DATA and SEEK_HOLE. The first two control samples counted only
extents above 1 GiB. Subsequent samples include the whole file and report
the sum of extents no larger than 64 KiB. Total allocated bytes use
st_blocks throughout. The archived sampler includes the latter diagnostics.

## Results and limits

The [six final runs](results.txt) verified 278,528 fast deliveries and
69,632 slow deliveries. The fast reader missed no sequence. The stalled
reader reached the final sequence of every eight-frame batch on every
topic. All 48 retained views survived writer exit. All 576 intentionally
failed copy attempts returned RMW_RET_BAD_ALLOC and the publishers
recovered their full reservations. The four short runs covered Release
and middleware UBSan with both shared and separate pools. Both extended
runs used Release in the shared configuration. No final run reported
a sanitizer error, lifecycle error or cgroup OOM. Minimum available
host memory across these six runs was 13,583 MiB.

[Control](control.txt) and [pressure](pressure.txt) each sent 131,072
images. The control writer pool stayed at 293.04 MiB across all eleven
file samples. In the pressure writer pool, compare the first and last
samples with the last five samples. For example, reproduce the split with

```bash
awk '$1=="pool" && $3>100000000 {print $3/1048576,$9/1048576,($3-$9)/1048576}' "$d/pressure.txt"
```

| Writer pool in MiB | First | Last |
|---|---:|---:|
| Total backed | 306.11 | 337.56 |
| Extents up to 64 KiB | 6.09 | 25.53 |
| Larger extents | 300.02 | 312.03 |

The last five samples had 312.03 MiB in larger extents. Small extents
continued growing. Repeatedly reserving almost the entire virtual pool
touches allocator metadata at scattered locations. This pattern is
consistent with those pages remaining backed after free. File extents
measure physical backing and cannot identify live allocations. The test
does not establish a leak or a stable upper bound under repeated exhaustion.
Do not extrapolate the observed slope to ordinary traffic or an overnight run.

Keep the frozen middleware. For further investigation, measure live
allocator bytes separately from backed pages during repeated exhaustion
and after a return to ordinary traffic in the same process. Preserve the
no-pressure control and the separate-process configuration.
