# Pilot 5 design and contract map

The [release architecture](../../ARCHITECTURE.md) explains how Pilot 4
works. This document separates the guarantees to keep from the mechanisms
under review. The boundaries below are responsibilities within one RMW
library. Adding another package, background thread or virtual dispatch
requires a concrete need.

## Boundaries

1. C entry points validate ownership, translate errors and publish complete
   outputs. No C++ exception may cross the ABI. Keep caller allocators for
   caller-owned data. Failed construction unwinds in reverse order.
2. A context owns the domain, graph state, waiter registry, retirement and
   optional gateway membership. A node owns its graph watcher. Endpoints
   do not own the node. The caller destroys dependent handles first.
3. Readers and writers own ROS delivery policy. Isolate QoS matching,
   admission and queue bounds from the code that polls descriptors.
   An ordinary reader keeps acquiring while an executor is busy.
4. A sample has a representation and a lifetime. Wire bytes cannot carry
   process-local C++ objects with virtual dispatch. Keep conversion separate
   from ownership. A native loan, a retained Buffer view and an independent
   CPU copy have different return obligations.
5. The transport adapter owns registrations and translates operations to
   the existing transport. Keep allocator interception below the ROS API.
   Record an explicit transport proposal before changing the native ABI.
6. The local graph must work without a network runtime. The optional
   gateway owns network selection, matching and forwarding. The executor
   owns scheduling. Neither is a prerequisite for local pub/sub.

## Current ownership and rewrite risks

| Resource and owner | Synchronization and exit rule | Existing evidence | Missing proof to add |
|---|---|---|---|
| Options in init_options.cpp and context in context_lifecycle.cpp | Caller serializes options. Context mutex protects stopped state. Shutdown publishes stop before notification. External finalization drains retiring readers. | init_options, context_lifecycle, graph_api, topic_domain, retirement, retirement_direct | Fault injection during monitor thread creation |
| SampleQueue in Reader | Context mutex protects admission, expiry and take. Return loans before destroying route registrations. ViewOwner retains both. | topic_copy, topic_loan, topic_batch, buffer_ipc, buffer_pressure, buffer_loan_ipc, buffer_loan_disabled, queue_expiry, queue_all, queue_last, queue_loans | Allocation failure while transferring a queued loan |
| Receive worker in TransportReader | Acquisition mutex serializes drains. Opportunistic admission tries both acquisition and callback registration without blocking. A worker retiring itself skips the remaining callbacks. | retirement, retirement_direct, poll_default, poll_events, all six error and bad allocation probes | Multiple wait sets racing with registration and teardown |
| Writer and history worker | Writer mutex protects loan tables and reservations. Send mutex serializes publication. History reclamation must run outside the history queue lock. | topic_handoff, history, buffer_roundtrip, buffer_c_typesupport | Exactly-once destruction across cancellation, transfer and peer death |
| Wait arguments in WaitRegistry::ScopedWaiter | signals_mutex protects borrowed arguments and registrations. Unregister before returning to the caller. Wakeups are hints. Recheck readiness under the context mutex. | poll_default, poll_events, deadline, context_lifecycle, admission_single, admission_multi, admission_events | Concurrent allocation failure during registration |
| Graph and events | Lease owns its descriptor. GraphWatch joins before closing its descriptors. Event callback registration is separate from readiness. | topics, topic_long, best_available, deadline, rosout, graph_api, graph_churn | Descriptor exhaustion during inventory refresh |
| RPC, code lifetime and network membership | Rpc serializes response bookkeeping. ServiceHeartbeat renews leases. Context joins its optional gateway monitor before releasing its lease. Type support libraries can outlive endpoints. | concurrent_clients, lease, dispatcher, separate gateway suite | Late-response teardown and monitor startup rollback |

The failure and retirement probes include private headers. Keep their
observable expectations, but isolate their internal fault injection from
API-only checks when replacing those types. A passing scenario supplies
evidence for specific interleavings only.

## State transitions to preserve

```text
options    empty -> preparing -> initialized -> finalized (empty)
                         +----> rollback (empty)
context    empty -> starting -> active -> stopped -> draining -> finalized
                       +-----> rollback (empty)
reader     registered -> acquiring -> retiring -> drained -> released
sample     acquired -> queued -> taken -> returned
                |         +---> expired or evicted -> returned
                +-------------> rejected -> returned
```

A reader may disappear inside its own notification. Today the worker
moves its thread handle out, deletes the reader after the callback returns,
then joins its predecessor. A finalizer running on that worker transfers
the last join to a process-wide owner. Library retention protects executing
code. Replace this only after testing external finalization and self-retirement
separately. Never join while holding a lock required by the worker.

For each change record the owning object, threads, blocking calls, rollback,
and the test which would fail if the guarantee were lost. This is the
starting checklist for a future human review.
