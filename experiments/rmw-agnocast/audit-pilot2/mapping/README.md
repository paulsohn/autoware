# Reader mapping failure under descriptor pressure

The comparison at commit 8c1f63131 tested descriptor cleanup and pool isolation. A failed reader
reports an error. Other readers can continue if their samples do not
depend on the failed mapping. Restoring access to that pool still requires
a process restart.

## Reproduce

For the original three-way comparison, check out 8c1f63131. The current
runner checks the installed transport. Build with the matched pilot stack.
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
| Stop all reception | Both error | Error |
| Isolate failed pool | Both error | Correct payload |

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
  good samples in it. Taking first latches the reader failure. See
  [wait first](#waiting-before-taking). A new reader in the same process
  cannot repair the missing mapping.
- Checking failed ranges adds work after a failure. Unknown mapping state
  (including a receive ioctl error or failure to save the range) still
  stops new receives process-wide. The tests exercise EMFILE, not those
  paths, real mmap failure, or a concurrent publisher exit.
- The existing subscriber reference-release routine can itself exit on
  failure. See the [release audit](../release/README.md). A failed process startup
  remains outside the scope of these changes.
- This result does not explain historical ENOENT observations. Automatic
  recovery would need a reliable way to revalidate pool identity and obtain
  a fresh mapping record.

## Future improvement — recover a mapping without restarting the reader

The pilot isolates failed ranges for the lifetime of the receiving process.
The eventual goal is to resume an affected subscription after a transient
failure without restarting other nodes in that process.

Investigate a driver protocol with a stable pool identifier and generation.
Keep a mapping record available until userspace acknowledges that mmap
succeeded, or provide a way to retrieve and revalidate the same record.
An acknowledgement for an earlier generation must never authorize a
replacement pool. Check the identity of the actual object opened before
making its addresses available to other readers. The protocol must account
for any granted references even if copying a receive result fails.

The RMW would also need to distinguish a retryable mapping failure from
a permanent reader failure. Bound retries and define how lost samples are
reported for mixed batches. Keep the existing restart procedure for drivers
without this capability.

Acceptance should include recovering after EMFILE with the same subscription,
publisher exit during recovery, PID reuse, concurrent first receives, failed
acknowledgement, no duplicate delivery and outstanding reference accounting.
Verify that unrelated routes continue to work and measure the unaffected
receive path separately. No driver change or transparent retry is included
in this adoption.

## Waiting before taking

The initial mapping probe called take first. A direct reader can also
acquire samples inside rmw_wait. At 9ed65eee0, when acquisition threw there,
acquire_routes rethrew before Reader::fail stored the exception.
The event descriptor was already drained. The application got an
error once, then could wait indefinitely if the publisher stays silent.

Build the current candidate and run
`bash experiments/rmw-agnocast/audit-pilot2/mapping/wait.sh`.
The runner checks loaded libraries. It reverses the unified change in
two isolated copies to recreate the original and preserve policies.
It warms the wait set before restricting descriptors. A limit of zero
also blocks ppoll, so the probe verifies slots 0–5 are occupied and
sets the soft limit to six. This leaves room to poll the descriptors
but none to open the new pool. After the first wait it restores the
limit and performs an immediate wait and take without another message.

| Direct reader | First wait | Next wait | Take |
|---|---|---|---|
| Original | Error | Timeout | OK, empty |
| [Preserve first wait error](preserve.patch) | Error | Ready | Pool error |
| [Use the worker policy](unified.patch) | Ready | Ready | Pool error |

The worker path already reports readiness followed by a take error.
The installed direct path is opt-in via AGNOCAST_RMW_POLL_TOPIC.
Taking first already stores the failure in both modes. An application
must retire a failed reader to avoid repeatedly servicing the same
error. Recovering the failed pool still requires process restart.

The [current wait results](wait-adopted.txt) cover five trials per build for each
of three cases. The first two use one direct or background reader in the
wait set. The third adds an already-ready healthy reader alongside the
direct one. Only the unified variant returned both slots ready in that
wait. The other two returned a wait-set error. All three preserved the
healthy payload for a separate take and delivered a subsequent message.
This tests RMW readiness, not how a particular executor handles a take
exception.

The pilot now uses the unified variant. It changes the first observable error from
wait to take for a direct acquisition exception, including allocation
failures. It keeps wait infrastructure errors on the wait path. No extra
work is introduced on a successful receive. The alternative remains experimental.
