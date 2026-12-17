# Reader mapping failure under descriptor pressure

**Recommendation for review.** Close shared-memory file descriptors immediately
after mapping and [isolate failed pools](isolate.patch). A failed reader
reports an error. Other readers can continue if their samples do not
depend on the failed mapping. Restoring access to that pool still requires
a process restart.

## Reproduce

On experiment 3840c3044 build the candidate with the matched pilot stack.
Use domain 89 and run from the experiment root.

```bash
bash experiments/rmw-agnocast/audit-pilot2/candidate.sh
bash experiments/rmw-agnocast/audit-pilot2/mapping/run.sh
```

The [runner](run.py) starts two separate publishers and a reader process.
It changes only the reader's soft RLIMIT_NOFILE for the first receive from
a new pool. The host limit and kernel module remain unchanged.
The [transport probe](check.cpp) checks batch admission and publisher
cleanup while subscriptions remain registered. The [RMW probe](rmw_check.cpp)
checks the mapped libraries, sample contents and rmw_take error state.
Direct polling selects topic B only. Topic A uses a worker throughout.

## Results

[Matched run](results.txt) on 2.4.1+rmw.1, srcversion D4B462B6C139F3CCA296C16.
All three arms passed their normal-load controls. With one spare descriptor
across two successive remote mappings, the original transport exited on
the second mapping. Both variants received all samples because mmap keeps
a reference to the mapped file after close.

With no spare descriptor for pool B, all three acquisition paths (transport,
direct RMW and background RMW) produced the same outcome in each arm.
The reader process restored the descriptor limit before checking the
unrelated route again.

| Arm | Two readers of B | Previously mapped A |
|---|---|---|
| Installed | Process exited 1 on first mapping failure | Process gone |
| [Stop all reception](stop.patch) | Both error | Error |
| [Isolate failed pool](isolate.patch) | Both error | Correct payload |

Both variants also rejected a mixed batch from two writers on one topic
without admitting the successful prefix. Both writers drained their history
before reader teardown. With the isolation overlay the transport smoke test
and all 27 middleware tests passed. This is a functional comparison, with
one run per configuration. It does not measure failure frequency or timing.

## Why registration matters

The driver records a mapping reference in set_publisher_shm_info before
shm_open or mmap runs. Other readers in the same process can subsequently
receive an address without another mapping record. Throwing an exception
from the first reader alone would leave those readers unable to tell that
the address is unavailable.

Both variants keep the device open and release every reference in a
returned batch that fails mapping. The simpler stop variant blocks further
receives in the whole process. Isolation records failed address ranges
under the existing mapping mutex and checks future batches against them.
It relies on the driver's process-lifetime pool references. A PID alone
cannot safely identify a pool to reopen later.

## Limits

- The isolation variant rejects the entire affected batch, including any
  good samples in it. The RMW latches that reader's failure. A new reader
  in the same process cannot repair the missing mapping.
- Checking failed ranges adds work after a failure. Unknown mapping state
  (including a receive ioctl error or failure to save the range) still
  stops new receives process-wide. The tests exercise EMFILE, not those
  paths, real mmap failure, or a concurrent publisher exit.
- The existing subscriber reference-release routine can itself exit on
  failure. That needs a separate audit. A failed process startup remains
  outside the scope of these changes.
- This result does not explain historical ENOENT observations. Automatic
  recovery would need a reliable way to revalidate pool identity and obtain
  a fresh mapping record.
