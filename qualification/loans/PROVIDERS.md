# How two providers retire CPU loans

[EndpointRecovery](RECOVERY.md) separates a consumer's last access from the
provider's decision to reuse storage. This comparison covers local CPU
publish/subscribe on Linux. It uses Pilot 5 at `32fea6e1ed40`,
[AWF Agnocast 3.0.0](https://github.com/autowarefoundation/agnocast/tree/cf62796f7b4953001584307b28033b1d982bccff)
and [iceoryx2 at 600b2d80](https://github.com/eclipse-iceoryx/iceoryx2/tree/600b2d80c2d44e3a7d938e15689a7e222ca6ac8d).
The iceoryx2 check uses its own IPC API. A ROS adapter may impose additional
lifetime constraints.

| Question | Agnocast | iceoryx2 |
|---|---|---|
| What pins a sample for a reader? | Kernel entry bit set on receive or take | Chunk outstanding on a sender–receiver connection, including time spent queued |
| What does the last local drop do? | Synchronously clears the bit through an ioctl on success | Enqueues the offset for the sender to reclaim |
| Who detects a dead reader? | Kernel process-exit hook and worker | Node monitoring and a cleanup operation |
| How does a replacement avoid an old return? | Pilot 5 resolves the live reader ID before accessing its reusable bit | Port IDs distinguish connections even at the same service index |
| What enables reuse? | History and all references permit retirement, then the allocation is reclaimed | The sender consumes the return or retires the connection and releases its outstanding chunks |

## Agnocast

Follow the [last pointer release](../../src/agnocast_transport/src/agnocast_smart_pointer.cpp)
into [the driver](../../agnocast_kmod/agnocast_ioctl.c#L647).
The final local reference issues `AGNOCAST_RELEASE_SUB_REF_CMD` with a topic,
subscriber ID and entry ID. In the caller's namespace and domain the driver
finds the entry, resolves the subscriber and atomically clears its bit. A
second clear of an already clear bit fails. The successful call leaves no
return message for a publisher to process. History or other readers can
still retain the entry.

The distinction matters for the model. A notification can precede take
without granting a reader a pin. The [RMW reader](../../src/rmw_agnocast/src/transport.cpp#L191)
acquires a native loan before admission to its queue. A retained Buffer
[view owner](../../src/rmw_agnocast/src/transport.hpp#L26) keeps the route
registered until after its sample is destroyed. This is the ordering to
preserve when changing queue or shutdown code.

**Crash recovery is asynchronous.** The [exit hook](../../agnocast_kmod/agnocast_internal.c#L744)
waits for the last live thread, then enqueues the process ID. The
[worker](../../agnocast_kmod/agnocast_init.c) removes registrations and
clears the dead reader's references under namespace exclusion. Publisher
cleanup preserves referenced entries. New process registration checks for
a still-registered PID. Progress assumes the worker runs and the bounded
exit queue accepts the notification. The full-queue path logs a warning.
A successful CPU release and eventual reclamation of publisher memory are
separate properties. Stock publisher teardown exhibited memory growth even
when the reader had already returned its loan.

**Identifier reuse differs between the two builds.**

- [Stock 3.0.0](https://github.com/autowarefoundation/agnocast/blob/cf62796f7b4953001584307b28033b1d982bccff/agnocast_kmod/agnocast_ioctl.c#L657)
  uses the topic-local ID directly as a bitmap index. Publishers and readers
  share the ID budget. The driver refuses further registrations at 15,936
  while the topic lives.
- [Pilot 5](../../agnocast_kmod/agnocast_ioctl.c#L382) recycles a physical
  `reference_slot` under the namespace write lock. A removed reader no
  longer resolves to that slot. The external ID increases until registration
  fails at `S32_MAX`. Neither implementation needs endpoint counter wrap
  during a single topic lifetime.
- A newly allocated topic starts both counters at zero. The
  [release arguments](../../agnocast_kmod/agnocast_ioctl_abi.h#L154)
  omit the topic generation. The signed 64-bit entry counter increments
  on insertion. We found no full-cycle drain there. Safety depends on
  lifetime ordering and the actual synchronous return path. An arbitrary
  duplicate replayed after all identifiers repeat is outside this evidence.

The [earlier guest checks](../v3/JOURNAL.md#L41) observed the stock failure
on reader 15,936 with one persistent publisher. The [slot change](../v3/JOURNAL.md#L111)
supported 16,000 creations and a separate held sample through 15,936
replacements. The [Pilot 5 qualification](../v3/JOURNAL.md#L2623) passed
reader churn and owner and reader loss checks with extended driver
`EC5AE9753A89A370697274E`. These are existing runs. No driver was
reloaded for this study.

## iceoryx2

1. The [connection implementation](https://github.com/eclipse-iceoryx/iceoryx2/blob/600b2d80c2d44e3a7d938e15689a7e222ca6ac8d/iceoryx2-cal/src/zero_copy_connection/common.rs#L676)
   records the chunk index in an outstanding set for that connection,
   channel and segment before making the offset available. Queue overflow
   can return an evicted offset to the sender.
2. Dropping a sample calls [release_offset](https://github.com/eclipse-iceoryx/iceoryx2/blob/600b2d80c2d44e3a7d938e15689a7e222ca6ac8d/iceoryx2/src/port/details/receiver.rs#L167).
   The receiver checks the stored connection key and originating sender ID.
   It pushes a segment and offset to the connection's completion queue.
   The sender later removes the outstanding index during reclamation and
   releases the segment reference. An offset alone carries no publication
   generation. Membership rejects a return for an unused chunk, but cannot
   distinguish two uses of the same offset on the same connection.
3. Node monitoring uses a file lock in this IPC configuration. Dead-node
   cleanup removes dead ports from the service. Callers can request cleanup
   explicitly. Default node creation and destruction also trigger it.
   [Sender refresh](https://github.com/eclipse-iceoryx/iceoryx2/blob/600b2d80c2d44e3a7d938e15689a7e222ca6ac8d/iceoryx2/src/port/details/sender.rs#L514)
   consumes the updated membership. On removal or receiver ID change the
   sender reacquires the old connection's outstanding offsets, relying on
   the old receiver having stopped. An idle sender may need servicing.
4. Connection names include both port IDs. The
   [port ID generator](https://github.com/eclipse-iceoryx/iceoryx2/blob/600b2d80c2d44e3a7d938e15689a7e222ca6ac8d/iceoryx2-bb/posix/src/unique_system_id.rs#L112)
   combines PID, monotonic time and a process-local 32-bit counter.
   Counter wrap alone does not repeat that tuple. This is an identity
   assumption, without a modeled barrier for repetition of the whole tuple.
   A disconnected writer's connection can remain mapped for queued or
   borrowed samples. The expired connection buffer defaults to 128.
   Exhaustion with all connections still borrowed can take a fatal path.

## Isolated IPC replay, 2026-12-27

The [C++ ports](iceoryx2/port.cpp) and [coordinator](iceoryx2/replay.py)
use one publisher and one subscriber slot, no history, queue depth one,
two allowed borrows and a sequence number payload. Each send must reach
exactly one reader. Abrupt exits use `std::_Exit(42)` to skip destructors.

| Reader exit | Explicit cleanup | New helper node | Normal destruction |
|---|---:|---:|---:|
| Returned sample | — | — | 8 |
| Held sample | 4 | 4 | — |
| Queued sample | 4 | 4 | — |

All 24 cycles passed. After each abrupt exit the writer refreshed its
connections and still observed one registered subscriber. One trial also
waited a second before refreshing. Explicit cleanup reported one success
and zero failures. In the other arm a new helper node reduced the count
to zero before opening a service or exiting. A subsequent cleanup found
nothing to do. Half the cycles skipped the extra refresh between cleanup
and replacement, so the next send had to detect the changed receiver ID.

The writer then exited abruptly while the reader held sample 25. With a
new writer in the same slot the reader simultaneously verified 25 and 26,
released 25, held 26 across 16 further sends and verified 26 again before
taking 42. This checks visible contents across retirement. It does not
count individual physical allocations.

To repeat, use the existing Pilot 5 Lyrical image and the static C++ SDK
from section 3 of `git show 9076217:qualification/v3/span-lab/README.md`.
Run from this worktree with a fresh output directory. The [runner](iceoryx2/run)
records archive hashes and host memory, uses one CPU and 2 GiB in an
isolated container and builds with colcon, Clang 21 and Release.

```bash
export FIXTURE="$HOME/workspace/rmw-agnocast-v3/build/bench-32fea6e"
export IOX_PREFIX="$HOME/workspace/rmw-agnocast-lab/build/lab/iox/install/iceoryx2_cxx"
export OUT="$PWD/build/loan-replay-$(date +%s)"
bash qualification/loans/iceoryx2/run
```

The recorded SHA-256 values were
`5c8eac16634507fc6cefd5a8bd4f1426e815fa3d16e6caf74637a4ad4eb92676`
for the C++ archive and
`c60ff68fb20ab84037c68f891114ea1aa0aca3dac951fddde105c9aebf2d5ae1`
for the FFI archive. Expect 24 passing reader lines followed by
`writer restart and retained sample passed`.

## Implications for the model

Keep the direct CPU return for Pilot 5. We found no reason to add a
generation barrier to that path. For a queued design model the connection
as an owned object with its own outstanding set and completion queue.
Separate detection of death, membership removal and sender reclamation.
Require old traffic to be consumed or made unreachable before reusing
the same identity. Track capacity when old connections remain live.

These checks did not force PID or full identifier reuse, inject duplicate
offsets, interrupt a queue operation midway or exhaust the retirement
buffer. Neither CPU mechanism establishes device completion. A GPU loan
still needs independently observable completion or quarantine after
owner loss.
