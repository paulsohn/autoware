# Shared loan lifecycle model

Can a transport reuse a slot while a queued reader, a retained view or a
device operation still depends on it? [LoanPool.tla](LoanPool.tla) models
that question for the proposed ROSIDL design. It also asks whether the pool
can drain after new work stops. This is a protocol experiment independent
of the implementation and of the Pilot 5 endurance run.

For the disclosure assessment, start with the [Pilot 5 CPU refinement](PILOT5.md).
It maps typed loans and shared Buffer views to a CPU ownership contract,
including worker teardown, reader death and delayed history reclamation.

## Reproduce

Use Linux, Bash and Java 21. From the repository root download the
[TLA+ tools v1.8.0 release](https://github.com/tlaplus/tlaplus/releases/tag/v1.8.0)
once. The runner verifies the jar's SHA-256 before launching Java.

```bash
mkdir -p build/tla
curl -fL https://github.com/tlaplus/tlaplus/releases/download/v1.8.0/tla2tools.jar -o build/tla/tla2tools.jar
bash qualification/loans/check
```

The runner leaves the generated configurations and full TLC traces in a
fresh directory under `build/tla`. It runs one process at a time with one
worker, a 384 MiB maximum Java heap and reduced CPU priority. It checks
available host memory before each run. No ROS installation, driver, GPU
or active transport is required. A successful run must find the specified
failures as well as complete every reference search.

## What a reservation means

The pool has two slots and two readers. Each slot is free, exclusively
writable or sealed. One or two writers may hold distinct writable slots.
Writers are interchangeable. The model counts outstanding writable loans
without assigning publisher identities. A generation bit changes on reuse.

Each reader has four independent positions. The queue holds the latest
descriptor. A callback borrows a sample. A retained handle can outlive that
callback. An asynchronous device read can outlive both. Each position holds
at most one descriptor. Different positions may refer to the same slot.

| Transition | Required effect |
|---|---|
| Reserve | Claim a free slot and change its generation. A full pool blocks reservation. |
| Publish | Seal and enqueue for any nonempty subset of readers. Pin each accepted entry and retire any displaced queue entry atomically. |
| FinishWrite | Signal producer completion. A queued descriptor may be visible before this event. |
| Take | Wait for readable data. Transfer the existing queue reservation to the callback without releasing it in between. |
| Acquire | Add a reservation for an explicitly retained view or a device read. |
| Release | Retire exactly one position. Releasing a device position means completion has been observed. |
| Free | Cancel a stopped writer, or reclaim a sealed slot only when its count is zero and the producer has finished. |
| Stop | Close admission. Outstanding work can finish and references can be released in any order. |

The reference count is updated by the protocol. The `Accounting` invariant
recomputes it independently by counting positions. The other invariants
check types and bounds, that every live handle refers to the same sealed
generation, and that a reader cannot access unfinished producer data.
The protocol assumes the transport enforces exclusive writing and no
writes after producer completion. Payload bytes are abstracted away.

## First TLC results

Checked on 2026-12-27 with Java 21 and the [two-slot model](LoanPool.cfg).
Both complete searches checked safety, deadlock and the temporal property
`Drains`. The last column counts unique states, including shutdown states.

| Simultaneous writable loans | States generated | Distinct states |
|---|---:|---:|
| Up to one | 112,289 | 19,928 |
| Up to two | 112,365 | 19,936 |

The second case adds eight states. With both slots writable there are no
live readers or producer events. Four generation combinations are possible
before and after admission closes. Publisher-specific races would require
a richer model.

### Counterexamples to preserve as regression scenarios

The safety controls omit the count equality check so TLC can reach the
actual lifetime violation. They leave the live-handle checks enabled.
The descriptions below omit the initial state.

| Change | Short failure trace | Check |
|---|---|---|
| Pin only at take | Reserve, publish, reclaim while the descriptor is still queued | QueueSafe |
| Omit device pin | Reserve, publish, take, launch device read, return from callback, reclaim before completion | DeviceSafe |
| Skip producer wait | Reserve, publish with a pending write, take before completion | Ready |
| Remove cleanup fairness | Stop with an occupied slot and stutter forever despite enabled cleanup | Drains |

The first failure happens before a reader even attempts to take. Checking
a generation at take could reject a stale descriptor but would not deliver
the promised sample. The second failure shows why a callback's lifetime
cannot by itself protect an asynchronous kernel.

### What progress depends on

After Stop, each cleanup action reduces the total number of occupied slots,
outstanding positions and pending producer writes. Weak fairness for the
combined cleanup action rules out ignoring enabled cleanup forever. In this
finite draining phase that suffices for eventual idle. There is no latency
bound, guarantee that Stop occurs, or promise of publisher progress while
a reader holds a sample indefinitely. Under the model, shutdown may discard
queued entries. Draining describes reclamation, not lossless delivery.

## Limits and companion models

The state counts apply only to the specified bounds. TLC did not verify
Pilot 5 code, language bindings, the CUDA driver or an arbitrary pool size.
A real implementation must justify the atomic transitions, storage ordering,
completion notifications and cleanup assumptions.

The generation bit suffices to observe the first illegal reuse of a live
position. The model has no delayed external release messages. It cannot
establish safety against a repeated release after a generation wraps.
It permits releasing CPU positions after confirmed termination but does
not model how termination is detected. A stopped process alone supplies
no evidence that a device has finished.

[Endpoint recovery](RECOVERY.md) adds delayed and duplicate releases,
endpoint restarts, counter wrap and crashes during device submission.
It explains which progress assumptions allow reclamation during operation.

[Connection ownership](CONNECTIONS.md) follows the [provider investigation](PROVIDERS.md).
It separates dead-node cleanup from sender refresh and offset collection,
then checks publisher replacement while an old sample is still borrowed.
The same checker runs these models and the Pilot 5 refinement.
