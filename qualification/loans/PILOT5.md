# Pilot 5 CPU loan refinement

**Decision.** Keep Pilot 5's synchronous reader return. The bounded checks
found no ownership violation for the supported CPU paths below. Disclosure
should state that received loans are read-only, each raw loan must be
returned exactly once to its original subscription, and shutdown requires
cooperation from loan holders. The claims apply to the model. The mapping
to Pilot 5 commit `32fea6e1ed40` was reviewed by hand.

## What was checked

[CpuOwnership](CpuOwnership.tla) describes a free allocation, an exclusive
writer and a sealed publication. A reader can acquire a claim on a sealed
allocation and can release one or more of its own claims. Only a sealed
allocation with no claims may be reclaimed. Cancellation ends a write
without publishing.

[PilotLoans](PilotLoans.tla) models how the kernel, RMW and client library
implement those transitions. TLC checks `Refines` on the initial state
and every transition through a TLA+ module instance. The projection
maps retired history to sealed storage and each reader to the **set** of
slots in its five positions. It hides internal steps that leave those
claims and storage unchanged.

| Concrete step | Projected step |
|---|---|
| Borrow, finish by publication or cancellation | Start writing, seal or cancel |
| Grant after a native receive | Acquire one reader claim |
| Admit, take, dispatch, keep | Unchanged unless admission evicts another sample |
| Discard, eviction, final drop or reap | Release the affected reader's claims |
| Close registration or retire history | Unchanged while claims remain |
| Free | Reclaim an unclaimed sealed allocation |

The original [pool model](LoanPool.tla) installs queue reservations at
publish and counts positions. Pilot 5 acquires its native pin at receive.
A callback and a saved copy can share one pin. The separate CPU contract
allows those differences without treating a notification as a loan or
counting a shared pointer twice. The earlier device and wraparound models
remain separate.

Three independent representations make errors observable. `pos` describes
the obligations in flight, queued, taken, in a callback and kept for later.
`held` records the RMW typed loan or the shared Buffer owner. `pins` records
kernel subscriber bits. For each reader, the driver must hold one bit per
outstanding slot. Only the callback and retained position may alias that
slot. A later callback can hold a different sample while the old one lives.

## Implementation map

| Actions | Source and ordering used for the abstraction |
|---|---|
| Borrow, Finish | [Writer loan table](../../src/rmw_agnocast/src/publisher.cpp#L56) uses `loan_mutex` to remove the loan before sending or cancelling. [Writer::send](../../src/rmw_agnocast/src/endpoints.cpp#L346) serializes submission. For staging or full-copy fallback, the slot represents the shared destination. Private scratch allocations are outside the model. |
| Grant | [IpcSubscription::receive](../../src/agnocast_transport/src/agnocast_subscription.cpp#L150) acquires the batch before admission. The [driver](../../agnocast_kmod/agnocast_ioctl.c#L608) atomically sets the subscriber bit under topic protection. A grant can outlive the writer that published it. |
| Admit, Discard | [Reader::admit](../../src/rmw_agnocast/src/reader.cpp#L53) serializes queue mutation with the context mutex. [SampleQueue](../../src/rmw_agnocast/src/sample_queue.cpp#L25) moves the loan and drops a displaced entry. Rejection or unwinding drops the unclaimed loan. |
| Take, typed | [take_locked](../../src/rmw_agnocast/src/subscription_take.cpp#L7) holds the context mutex. [finish_take](../../src/rmw_agnocast/src/sample_queue.cpp#L42) inserts into `held_` before popping the queue. A failed insertion issues no new loan. |
| Take, view | [restore](../../src/rmw_agnocast/src/message_codec.cpp#L341) retains the frame before popping it. Each byte view aliases the same [ViewOwner](../../src/rmw_agnocast/src/transport.hpp#L28). The copy path ends the native obligation without a retained view. |
| Dispatch, Keep | The [executor](../../src/rclcpp/src/rclcpp/executor.cpp#L566) holds the subscription between take and dispatch. The [typed shared pointer deleter](../../src/rclcpp/include/rclcpp/subscription.hpp#L389) captures the subscription handle. A view instead retains the shared owner of its bytes. |
| Drop | The last typed reference returns through [rcl](../../src/rcl/src/rcl/subscription.c#L764) and [RMW](../../src/rmw_agnocast/src/subscription_take.cpp#L103). The last [native pointer](../../src/agnocast_transport/include/agnocast/agnocast_smart_pointer.hpp#L354) synchronously [clears the bit](../../agnocast_kmod/agnocast_ioctl.c#L647). A non-final alias drop leaves the claim intact. |
| Close, ReleaseReader, Detach | A retained typed loan can keep the RMW reader receiving after the user drops the subscription. A retained view can instead keep just the sample and registration. [Reader teardown](../../src/rmw_agnocast/src/reader.cpp#L146) stops the worker. Reverse [member destruction](../../src/rmw_agnocast/src/endpoints.hpp#L186) drops the queue before transport and the view drops its sample before registrations. |
| Crash, Reap, Restart | The [exit hook](../../agnocast_kmod/agnocast_internal.c#L744) and [cleanup worker](../../agnocast_kmod/agnocast_internal.c#L853) separate process death from removal under the namespace lock. Restart reuses the modeled registration only after cleanup. Overlapping old and new registrations occupy distinct reader indices. |
| Retire, Free | [Driver retirement](../../agnocast_kmod/agnocast_ioctl.c#L2669) closes admission. [HistoryReturns](../../src/rmw_agnocast/src/endpoints.cpp#L425) retries and retains the finalizer while references remain. Ordinary history pruning can also retire an eligible entry. Owner process loss uses kernel cleanup and surviving mappings instead of a userspace finalizer. |
| Stop | Close the workload to new work, finish callbacks and tear down endpoints. [rmw_shutdown](../../src/rmw_agnocast/src/context_lifecycle.cpp#L108) signals wait sets. [Worker retirement](../../src/rmw_agnocast/src/transport.cpp#L59) can finish later. The model's Stop represents coordinated teardown across the workload. |

## Reproduce and interpret

Follow the [checker setup](README.md#reproduce) and run
`bash qualification/loans/check`. Look for the `pilot-` cases.
[The reference configuration](PilotLoans.cfg) enables every invariant
and temporal property. On 2026-12-27 the four complete searches passed
with an empty state queue.

| Path | Readers | Slots | Generated | Distinct |
|---|---:|---:|---:|---:|
| Typed | 2 | 2 | 676,993 | 97,760 |
| Shared Buffer | 2 | 2 | 711,297 | 104,464 |
| Typed fanout | 3 | 1 | 296,261 | 42,848 |
| Shared Buffer overlap | 1 | 3 | 73,505 | 12,928 |

The state graphs allow repeated registration, crash, reaping, retirement
and storage reuse. Readers may retain one sample while receiving another.
The three-slot case also allows an in-flight grant and queued sample to
coexist with a saved view. Counts are per configuration and do not imply
a sample size or a failure probability.

Every negative control below must fail the indicated check. The runner
isolates the refinement and drain failures by suppressing earlier
accounting errors in those two cases. These are injected changes to the
model. None was observed on the reference path.

| Control | Failure and required rule | Check |
|---|---|---|
| mutable | A writer keeps write permission after publishing. Consume it at handoff. | Exclusive |
| grant | A reader receives an unpinned sample. Set the bit before exposing the grant. | Protected |
| handoff | Popping the queue loses the bit. Install the destination owner first. | Protected |
| callback | Callback exit releases a saved alias. Use final-owner release. | Protected |
| detach | The last route disappears before the saved view. Keep its registration alive. | Registered |
| accounting | Reaping leaves an extra kernel bit. Clear all dead reader references. | Accounting |
| history | The writer frees a granted sample before queue admission. Check all pins, including in-flight grants. | Refines |
| leak | The extra bit survives teardown and prevents reclamation. | Drains |
| reap | Ignoring enabled exit work permits unrelated borrow/cancel cycles forever. | Reaped |
| free | Repeated unrelated reader churn can starve retirement of an unpinned entry. | Reclaimed |

For example, `pilot-history` follows Borrow, Finish, Grant, Retire, Free.
The abstract action rejects the final step even with the concrete pin
invariants turned off. That check is independent of the driver's ledger.

Existing implementation evidence includes [out-of-order raw returns](../../src/rmw_agnocast/test/queue_check.cpp#L62),
[typed retention across shutdown](../v3/client-cache/checks.cpp#L143),
[Buffer retention across writer exit](../../src/rmw_agnocast/test/buffer_ipc_check.cpp#L160),
[deferred history return](../../src/agnocast_transport/test/ipc.cpp#L128)
and [process loss](../v3/crash.py). See the [qualification record](../v3/JOURNAL.md#L2608).
This refinement reran TLC only.

## Disclosure boundary

- **Write permission.** `Exclusive` checks ownership of the right to write.
  It does not inspect bytes, compiler ordering or the provenance of nested
  allocations. Use const access for borrowed typed samples. With subscription
  loans enabled, [deprecated mutable shared callbacks](../../src/rclcpp/include/rclcpp/any_subscription_callback.hpp#L627)
  can receive the original pointer. A publisher pool can be writable in its
  own process while remote readers [map it read-only](../../src/agnocast_transport/src/agnocast.cpp#L102).
  Copy before mutation. A raw pointer retained after return is outside the
  contract. Address reuse can defeat duplicate-return detection.
- **Progress.** Each dead registration and each eligible retired allocation
  must eventually receive service. The model checks that a retired slot
  with only dead readers eventually becomes free. A live holder may retain
  it indefinitely. After Stop, weak fairness assumes cleanup runs, holders
  finish, and outstanding writes are cancelled. No shutdown deadline,
  absence of lock cycles or recovery from a lost exit notification follows.
- **Scope.** One grant, one pending entry, one take or callback and one
  retained alias per reader. Batches are projected onto individual grants.
  Per-slot retirement abstracts writer close or owner loss after sealing.
  Neither the crash of a writer mid-publication nor an uncertain ioctl
  outcome is covered. The model assumes successful underlying operations,
  correct exclusion, live finalizers and reliable mapping identity. It
  checks no delivery ordering, QoS guarantee, GPU completion, service
  routing or cross-host behavior.
- **Next review.** Preserve final-owner release and route ordering during
  refactors. Revisit the model if returns become asynchronous, a new path
  permits mutating published storage, or endpoint IDs can be reused while
  old returns remain reachable. See [endpoint recovery](RECOVERY.md) and
  [queued returns](CONNECTIONS.md) for those assumptions.
