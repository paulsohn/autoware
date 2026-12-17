# Publication failure recovery

**Review before disclosure.** The pilot transport calls exit on a failed
publish ioctl, including a rejection for lack of memory. A ROS application
cannot catch that failure. The [proposed patch](report.patch) reports it
immediately and leaves the decision to retry with the application. The
patch targets the pilot driver and is separate from the installed pilot.

## Ownership boundary

In the standalone driver at 0ec4eac, agnocast_ioctl.c implements three
distinct steps.

1. insert_message_entry returns ENOMEM if allocation fails before insertion.
   The sender still owns the payload. Finalize it once and undo the sequence
   increment under the send lock. The sequence also counts durable KEEP_ALL
   history slots.
2. release_msgs_to_meet_depth can report an error after insertion.
3. publish_msg_cmd can return EFAULT when copying results back after
   subscribers have been signalled. Retrying can duplicate delivery.
   Immediate deallocation can invalidate a reader's sample.

The patch treats only ENOMEM as a proven rejection. For other errors it
reports an unknown outcome and leaves the allocation and sequence intact.
This can strand storage if an error happened before insertion or if the
kernel's list of older released addresses was lost. Persistent errors need
a controlled restart. Neither userspace option guarantees exactly-once
delivery. A stronger contract would require the driver to expose a reliable
commit status and recoverable release list. Recheck these assumptions if
the driver changes.

## Evidence

[Recorded output](results.txt) from the guarded pilot environment at
2cd14d08f. The kernel was unchanged. The [fixture](prepare.py) injects the
outcome only at the transport call in private build copies. A positive
fault count rejects that many attempts in one logical write. A value of
-1 runs the real publication, then simulates loss of the result. These
tests do not establish the frequency of such failures on a laptop.

| Failure during one write | Immediate error | One retry on ENOMEM |
|---|---|---|
| One rejection | 9 errors, no delivery | 9 successes, one delivery each |
| Rejection throughout the write | 9 errors, no delivery | 9 errors, no delivery |
| Result lost after actual delivery | 9 errors, one delivery each | 9 errors, one delivery each |

The original error path exited with status 1 in six fixed-size controls
(three paths, two outcomes). The [ROS probe](../probe/recovery.cpp) checks
UInt64, String and Image through ordinary, loaned and serialized writes.
Each run primes the writer, checks allocation scope, receives the expected
sequence and contents, fills the remaining three-sample history budget,
then verifies that overflow still fails. The test catches the exception
at the rclcpp boundary. Uncaught exceptions can still end the application.
The first fixture left its second simulated rejection armed for the next
logical write. Resetting the fault window before the recovery write fixed
the test. The recorded matrix uses this correction.

The [direct check](direct/check.cpp) rejects a request larger than the
configured 16 GiB pool without filling it, then verifies a small publication.
Both injected variants also finalized 1,000 rejected payloads exactly once,
kept a delivered sample alive after a lost result and released it and the
subsequent sample through ordinary history cleanup. The separate clean
immediate-error build passed the transport test and all 27 RMW tests.

A single retry only helped when the fixture forced a transient rejection.
There is no evidence a second immediate allocation would succeed under
real pressure. Prefer the explicit error to adding work during pressure.
No latency or real kernel exhaustion test was performed.

## Replay

Use the installed candidate from [the audit](../README.md) with the matched
pilot driver and a free domain 89. Run from the experiment root, sequentially.

```bash
bash experiments/rmw-agnocast/audit-pilot2/recovery/build.sh
bash experiments/rmw-agnocast/audit-pilot2/recovery/run.sh
bash experiments/rmw-agnocast/audit-pilot2/recovery/clean.sh
bash experiments/rmw-agnocast/audit-pilot2/recovery/direct.sh
```

The report and retry arms use the same patched RMW. Only the transport
submission policy changes. The original arm uses the installed RMW.
The clean build applies the patch without the test hook.

## Other transport exits

The read-only mapping path cannot safely switch from exit to a local
exception alone. The driver reports mappings once per process and receive
can already hold references for an entire batch. Recovery must prevent
any reader from consuming an unmapped address and account for those
references. Audit this separately, followed by subscriber reference
release and internal RPC count failures. Startup failures, the unlink
daemon and invalid loan invariants have different recovery boundaries.

AWF agnocast at local upstream/main c6eef4de has a similar exit in
publish_core, shared by its typed and erased publishers. This pilot patch
depends on the pilot ownership and sequence contract. No independent AWF
baseline or upstream port was tested here.
