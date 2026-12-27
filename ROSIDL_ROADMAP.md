# ROSIDL research roadmap

**Question.** Can Rust and C++ nodes exchange nested, dynamically sized ROS
messages without copying, a process-wide allocator hook or a custom kernel
module, while retaining safe views and replaying older recordings? Can the
same ownership rules cover GPU work that continues after a callback returns?

This is a research plan. [Pilot 5](ARCHITECTURE.md) remains the compatibility
baseline for ordinary ROS applications. Keep its explicit Agnocast Buffer
views, hybrid publisher repair and shared transport intact. Use separate
branches for these experiments. None is a prerequisite for the Pilot 5 soak
or a proposal to change ROS upstream.

**First milestone.** Model one publication with two readers, then exchange
a nested Path between Rust and C++ using iceoryx2 and FlatBuffers. Retain
the first sample while the writer fills the pool. Show precisely when that
sample becomes reusable. This tests the central assumption before we build
a generator, a new RMW or a new schema language.

## Why go beyond a CPU span?

The parked experiment ran five rotations on each of two road grids, with
120 groups per run and MCAP readback. The crop filter acquired writable
output once per cloud in every arm. These are fine-grid medians of run
statistics, in milliseconds.

| Storage | LiDAR readable p50 / p95 | Cloud p50 / p95 | Tracker p50 / p95 |
|---|---:|---:|---:|
| Private CPU | 4.204 / 7.648 | 7.226 / 11.499 | 52.782 / 57.299 |
| Pilot 5 explicit view | 2.223 / 6.327 | 5.442 / 9.864 | 51.380 / 55.949 |
| Automatic span-first | 2.250 / 6.292 | 5.411 / 10.277 | 51.228 / 55.692 |

Sharing helped at the handoff. Automatic borrowing showed no consistent
advantage over explicit views. It also exposed three migration hazards.

- A mixed build with stock codecs silently decoded a 4 MiB Image as empty.
  Rebuild all generated dependencies together and reject incompatible
  layouts before accessing a sample.
- A YabLoc-style OpenCV overlay wrote through a shallow alias into a peer's
  input. A writable output needs its own storage. Buffer copy-on-write
  cannot intercept an external alias.
- A writable accessor can detach storage and invalidate a previous iterator.
  We demonstrated the mechanism. The audit found no confirmed instance of
  that specific iterator pattern in the reviewed Autoware paths.

The next opportunity is to **construct nested messages once, keep them
immutable and read them without rebuilding C++ containers**. A CPU span
is one way to read one field. It cannot by itself retain a publication,
describe nested strings, or authorize a CUDA kernel to use device memory.

### Recover the evidence

These are local Git references in the research repository. The parked
experiments are outside the Pilot 5 branch. Inspect them without switching
the checkout.

```bash
git show f289183:qualification/v3/auto-buffer/FIRST.md
git show f289183:qualification/v3/auto-buffer/audit/README.md
git show 9076217:qualification/v3/span-lab/README.md
git show 9076217:qualification/v3/campaign-06d80e6/README.md
```

The automatic Buffer branch is `experiment/p5-automatic-buffer`. The
cumulative lab branch is `experiment/p5-5-layout`. Its individual steps
were allocator control `dabe503`, hybrid road `75bf91b`, pool `a73b8be`,
iceoryx2 `2c4c51b`, Zenoh `c77da3c` and nested layout `9076217`.
The [hybrid storage qualification](qualification/v3/nested/storage/hybrid/README.md)
explains what Pilot 5 already avoids when a publisher mixes private and
shared allocations. Use the measured revision when quoting old results.

## Design to test

Keep three decisions independent. A **schema** describes values and their
evolution. A **layout** describes how to locate fields in a particular
representation. A **provider** supplies storage, reservations and completion
tracking. Select a common local and recording format only if it earns its
place in both measurements. A process-local pointer or a live pool handle
cannot stand in for recorded data.

### Ownership and generated access

For an example type `Path`, retain the owning type for compatibility.
Generate a writable `PathBuilder` and a read-only `PathView`. A publisher
builds the final representation directly in a reservation. Publishing
consumes the builder. A subscriber takes a sample that owns a lease and
borrows its fields for as long as that sample lives.

| Operation | Rust reference design | C++ binding |
|---|---|---|
| Construct or cancel | Exclusive loan, consumed by publish or cancel | Move-only builder with RAII cancellation |
| Inspect host data | Borrowed slice or string rooted in the sample | Const span or string view scoped to a handle |
| Traverse dynamic records | Iterator of borrowed field views | Generated range of record views |
| Keep beyond callback | Move or explicitly retain the sample | Retain an owning handle, then obtain a fresh view |
| Modify published input | Explicit owned copy or new output loan | Explicit materialization or new output builder |

A nested sequence of strings cannot be exposed as a span of ordinary
`std::string` objects in a relocatable layout. The parked generator used
checked 32-bit offsets and lengths relative to a mapping at a different
address in each process. Specify alignment, bounds, overflow handling,
byte order, schema identity and size limits. Permit a typed span only for
compatible contiguous elements. Reject or convert unsupported layouts.

Use Rust as an executable reference for local borrowing. Compile-fail
tests should reject a view escaping its sample, mutation during a live
read and use after publication. Match the behavior in C++ with explicit
ownership, scoped access, sanitizer tests and documented alias rules.
A bare C++ span can escape. Foreign code and raw device access require
their own review. Neither binding can prove another process keeps a slot
alive.

### Queue ownership and verification

Represent each slot by its generation, writer state, queued reservations,
active and retained readers, and outstanding device operations. Several
readers can be queued and active at the same time.

1. Grant one writer exclusive access to a free generation.
2. Seal the payload and record any producer completion dependency. Reserve
   a reference for each accepted queue entry **before** it becomes visible.
3. Transfer the queue reservation to the reader on take without a gap.
   Eviction releases only that queue's reservation. A retained sample
   survives callback return, endpoint removal and publisher exit.
4. Reuse a slot only after the writer, queues, readers, retained handles and
   device operations have all relinquished it. Reject stale descriptors.
   Define a generation wrap policy before using bounded counters.

Start with [TLA+ and TLC](https://lamport.azurewebsites.net/tla/tools.html).
Use two slots, two readers and one writer, then add a competing writer.
Model delayed take, overwrite, cancellation, duplicate release, late join,
crash, restart and asynchronous completion. First reproduce two known bad
designs by removing the reservation before enqueue and by recycling on
callback return while device work is in flight. Save the counterexample
traces and turn each into an implementation regression test.

Check exclusive mutation, immutable publication, valid generations, no
premature reuse and bounded occupancy. State progress assumptions separately.
A finite pool cannot offer unlimited retention and unconditional publishing.
Test backpressure, explicit failure, permitted queue eviction and private
fallback against the requested QoS. Time elapsed alone cannot establish
that a reader has finished. Require evidence of owner death and device
quiescence before crash reclamation. Define what happens when either
cannot be established.

Report the model bounds, fairness assumptions and explored states. A
bounded check, a proof of an invariant and conformance of an implementation
are separate claims. Later, consider inductive proofs for slot accounting,
[RustBelt and Iris](https://plv.mpi-sws.org/rustbelt/) for the safety of
unsafe abstractions, and [Aeneas](https://arxiv.org/abs/2206.07185) for
suitable safe Rust functions. Do not rely on [destructors always running](https://doc.rust-lang.org/nomicon/leaking.html).

### GPU access and asynchronous completion

Keep metadata on the CPU when useful. An Image can hold its timestamp,
dimensions, encoding and stride in an evolvable record, with pixels in a
separately leased allocation. Distinguish the **allocation lifetime**,
the **application borrow** and the **execution lifetime** of submitted
work. Include the last one in the initial model, even before testing CUDA.

A host view can expose a slice. A CUDA view can expose a checked subrange
and a stream-scoped device access guard. It needs a device and context,
extent, element layout, access rights, owner and ordering dependencies.
Only compatible host memory may be dereferenced by the CPU. For interprocess
use, exchange a [CUDA IPC or VMM handle](https://docs.nvidia.com/cuda/cuda-programming-guide/04-special-topics/inter-process-communication.html)
and import a process-local mapping. Keep allocation, mapping, synchronization
and reclamation in the provider. A generic view could replace the application
interface of ROSIDL Buffer while reusing this backend work.

- Record a producer event after the last write. A consumer stream must
  wait on it before reading, even when publication precedes completion.
- Register every consuming stream. Transfer the lease to the runtime until
  its last submitted access completes. Returning from a callback, dropping
  a future or recording an event does not establish completion.
- Exercise delayed kernels, multiple streams, cancelled operations, process
  exit and pool pressure. Check for early overwrite and for hidden global
  synchronization. Measure host enqueue and device completion separately.
- Make CPU promotion, device transfer and network or recording copies
  observable. Test a strict mode that rejects an unavailable zero-copy
  path. Compare with the [ROS CUDA Buffer backend](https://github.com/ros2/rosidl_buffer_backends/blob/main/cuda_buffer_backend/README.md)
  using the same GPU, workload and stream dependencies.

Study [cudarc views](https://docs.rs/cudarc/latest/cudarc/driver/index.html)
and [stream guards](https://docs.rs/cudarc/latest/cudarc/driver/safe/trait.DevicePtr.html)
first. Compare [cust device pointers](https://docs.rs/cust/latest/cust/memory/struct.DevicePointer.html)
and NVIDIA's [device operations](https://nvidia.github.io/cuda-rust/cuda-oxide/async-programming/the-device-operation-model.html).
Use [DLPack](https://dmlc.github.io/dlpack/latest/python_spec.html) as a
candidate tensor adapter for shape, strides, dtype, ownership and stream
handoff after mapping. It does not supply the cross-process reservation.
[Descend](https://arxiv.org/abs/2305.03448) and
[Fearless Concurrency on the GPU](https://arxiv.org/abs/2606.15991)
address the separate question of safe execution inside GPU kernels.

### Schema evolution, sum types and recording

Start with the existing iceoryx2 FlatBuffers examples for
[Rust](https://github.com/eclipse-iceoryx/iceoryx2/blob/main/examples/rust/flatbuffer_publish_subscribe/README.md)
and [C++](https://github.com/eclipse-iceoryx/iceoryx2/blob/main/examples/cxx/flatbuffer_publish_subscribe/README.md).
Pin the tested versions and verify whether construction writes directly
into loaned storage. Compare three layouts on the same provider.

| Candidate | Main question |
|---|---|
| [FlatBuffers](https://flatbuffers.dev/evolution/) | Can a backward-growing builder stay inside the loan? Compare evolvable tables and fixed-layout structs. |
| [Cap'n Proto](https://capnproto.org/language.html) | Can readers traverse unpacked segments in place? Measure alignment, padding, segment growth and framing. |
| Generated relative offsets | Do simpler direct builders justify maintaining a separate verifier, generator and evolution policy? |

Use ordinary ROS CDR for interoperability and Protobuf as an evolution
reference. Keep field IDs and variant discriminants stable. Distinguish
schema compatibility from the native C++ ABI and from the meaning of a
value to an application.

Use a tagged `MotionCommand` with `Stop`, `FollowTrajectory`,
`MaintainSpeed` and `EmergencyBrake`. Generate a Rust enum, an owning C++
variant and a borrowed tagged view. Avoid constructing inactive payloads.
Require an explicit unknown-tag policy. An old controller must not silently
interpret an unknown command as a known command. A relay should preserve
the original bytes when forwarding without interpretation.

Record four versions of a topic. V1 contains position and velocity. V2
adds covariance. V3 adds the command union. V4 adds `PullOver`. Run every
writer version against every reader version in both languages. Check
missing-field defaults, deprecated fields, unfamiliar variants, unchanged
forwarding and intentional rejection of incompatible changes.

The [MCAP registry](https://mcap.dev/spec/registry) defines schema and
message encodings for FlatBuffers, Cap'n Proto, Protobuf and ROS CDR.
Record the correct schema and channel for each version. Confirm actual
reader and tooling support. Test historical decoding with the embedded
schema, cross-version reading with generated bindings and explicit semantic
migration independently. A successful decode establishes only the first
property when it uses the original schema.

Record portable payload bytes, including external GPU data, so a fresh
process can replay the recording after all providers exit. Compare direct
serialization from a view with reconstruction followed by CDR. Validate
with an ordinary ROS subscriber and recorder. Track bytes transferred
through host memory and verify that local readers still share their input.

## Experiment order and decisions

| Stage | Work | Evidence needed to continue |
|---|---|---|
| 0 | Preserve Pilot 5 | Pin source, applications, generated code, driver, hook, configuration and measured results. Keep soak evidence separate. |
| 1 | Model loans and abstract device operations | Reproduce the broken protocols, then check corrected invariants and conditional progress. |
| 2 | Rust reference and C++ host handles | Compile-fail tests, retained reads, cancellation and the same protocol traces in both bindings. |
| 3 | iceoryx2 and FlatBuffers | Exchange Path both ways, then Image, PointCloud2 and a tagged command. Verify storage identity, pressure and crash behavior without the Agnocast driver or hook. |
| 4 | CUDA views | Compare with the ROS CUDA backend. Demonstrate cross-process producer and consumer ordering and safe recycling after callback return. |
| 5 | Cap'n Proto and generated offsets | Repeat matched host tests. Add DiagnosticArray, Trajectory and PredictedObjects. Compare multiple readers and retained samples. |
| 6 | Versioned replay | Complete the MCAP matrix and CDR fallback tests. Choose a layout or stop if the benefits do not justify migration. |
| 7 | ROSIDL and ROS integration | Generate bindings during ordinary interface builds. Demonstrate typed pub/sub, manual take, CIE, EventsCBG and a gateway without per-type plugin builds. |
| 8 | Autoware and endurance | Recheck aliases, three-LiDAR, fine and coarse road, GPU processing, recording, shutdown, memory stability and an independent endurance run. |
| 9 | Targeted proofs | Prove selected stable invariants and document what remains assumed at the FFI, kernel and device boundaries. |

Stages 1–3 form a useful standalone result. GPU work can run independently
of the format comparison once the ownership contract exists. Stop after
the model if a required combination of guarantees is impossible. Stop
after the prototype if an existing implementation already meets the need.
Defer a new IDL language, discovery system, kernel module, Rust rewrite of
ROS, Bazel integration and upstream API proposals.

## Performance hypotheses and controls

The strongest opportunity is avoiding work that a consumer never needs.
For 512 poses, the parked layout took 3.68 µs median to construct directly,
7.11 µs to pack an already populated message, 1.60 µs to traverse selected
fields, 9.34 µs to reconstruct a full owning message and 136.93 µs to
serialize that owning message. These operations do different work. Packing
excludes creating its source. The direct builder was hand-written and the
two-slot prototype allowed only one retained prior sample. A mapping owner
alone cannot prevent slot reuse.

Treat 5–20 µs less publisher work on suitable nested workloads as a
hypothesis to test. Do not add these isolated timings or infer a delivery
speedup. Pilot 5 already repairs mixed allocations selectively and uses
typed copying for wholly private loans. An already shared Image or cloud
may gain little. Wakeup and executor scheduling need separate evidence.

| Control | What it isolates |
|---|---|
| Pilot 5 explicit views, private copies and split native client | Existing application compatibility and cost of losing sharing |
| Reserved memfd pool and iceoryx2 native slices | Storage and reservation costs without process-wide allocation routing |
| Existing shmem_buffer | Import caching, pool pressure and reuse grace periods versus explicit reservations |
| Native Zenoh SHM and TCP | Device-independent shared byte delivery versus transport copies |
| Ordinary ROS paths | Cyclone DDS, Zenoh default and verified SHM, typed iceoryx2 where supported, and same-process composition |

For a 4 MiB Image the raw memfd and iceoryx2 probes reached a readable
view in 8.10 and 8.93 µs median after fill. They omitted normal ROS
dispatch. The tested iceoryx2 ROS adapter serialized dynamic messages.
The shmem_buffer burst test incurred page faults despite borrowed reads.
Pacing changed both reuse and scheduling. Do not treat any of these as
a matched middleware comparison.

Run matched, alternating Release builds. Keep payload contents, placement,
pacing, QoS, history and reader count fixed. Compare private allocation,
hook loaded with routing off, shared allocation, publisher loan and reused
storage. Make initialization observable. Distinguish direct construction
from packing existing data. Include cold starts, retained readers and
slow consumers. Verify the actual shared allocation, generation, offsets
and byte contents across processes. Virtual addresses may differ.

Report preparation, publication, first readable view, completed private
copy, full traversal, GPU completion, serialization, callback dispatch and
end-to-end latency separately. Keep per-run median and p95, paired variation,
CPU, memory, page faults, bytes copied, recording size, losses and failed
launches. Compare the default application path with explicit copy controls.
Any claim of improvement must identify which work disappeared, which
boundary still copies and whether the application contract changed.
