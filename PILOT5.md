> **Historical plan for the earlier 2.4.1 prototype.** For the Agnocast 3.0.0 branch use the [evaluation record](EVALUATION.md) and [tutorial](TUTORIAL.md).

# Pilot 5 rewrite plan

Pilot 5 is an AI-authored engineering pilot for ROS 2 Lyrical. Its goal is a
middleware implementation whose resource lifetimes and concurrency rules
a maintainer can explain, test and change independently. Human review is
deferred to a possible Pilot 6. Automated review and passing tests do not
establish safety or production readiness.

## Reference and scope

Work on `rewrite/pilot5` from `v0.1.0-pilot.4`
(`0524b75ed75186acfac412e5a9e4c1ecab3b40df`). Keep that tag runnable.
[Pilot 4](PILOT4.md) records the deployment and qualification boundaries.
Keep patched rcl and rclcpp, agnocast_buffer, the shared transport,
native client, heap hook and kernel ABI fixed initially. Preserve the
native client's ability to build without the RMW and vice versa.
Defer Bazel changes, new network backends, kernel redesign and changes to
persistent-reader pool reuse. Treat a demonstrated lower-layer defect as
a separate change with its own reproducer and native compatibility check.

Migrate one responsibility per commit behind the existing C ABI. Write
the contract first, run it against the reference, then replace the code
and rerun it. Use a separate change for a deliberate behavior correction
and explain the ROS contract it restores. Keep one implementation per
operation in the candidate. Use the tag for comparisons. Never dispatch
between old and new code on a per-topic basis.

## Sequence and exit criteria

Stages 0–7 are complete for continued development. Stage 8 is next.
Carry the 50 Hz loan ready p95 and launch-order sensitivity into Stage 9.
The Stage 4 timing data predates the graph and RPC changes.

| Stage | Work | Evidence to proceed |
|---|---|---|
| 0 | Freeze the reference and test inventory | All 31 named scenarios run with the matched driver, with no skips |
| 1 | Map ownership, thread entry points and failure paths | [Design and contract map](qualification/pilot5/DESIGN.md) identifies the missing checks for each area |
| 2 | Rebuild initialization, context lifecycle and shutdown | Options survive failed copies, partial startup rolls back, shutdown wakes blocked waiters and finalization drains work |
| 3 | Separate message representation, loans, writers and readers | Typed, serialized and Buffer paths pass handoff, cancellation, retained-view and pressure tests |
| 4 | Separate admission from wait-set registration, notifications and events | Independent acquisition under slow callbacks, multiple waiters, self-destruction and executor coverage |
| 5 | Isolate graph registry, leases, recovery and QoS policy | Match, deadline, expiry, domain isolation, crash recovery and churn checks |
| 6 | Rebuild request/reply and audit the remaining API | Concurrent clients, late replies, cancellation, documented unsupported operations and full contract suite |
| 7 | Review gateway lifecycle and routing independently | Four gateway tests plus explicit and discovered routes, outage recovery, recording and an offline local process |
| 8 | Review error paths and resource bounds | Driverless fault injection, deterministic concurrency checks, applicable sanitizers, clean installs and an eight-hour integrated rehearsal |
| 9 | Compare frozen implementations | Durable baseline, repeated paired timings, delivery counts, CPU and memory, separate view-ready and completed-copy timestamps |
| 10 | Package an evaluation release | Reproduce from the tag candidate, document deviations and provide a Pilot 6 review guide |

Keep a runnable baseline throughout. Capture new **Pilot 4 RMW** timings
before changing performance-sensitive paths. The native refactor data
cannot substitute for that baseline. Run timing only in a quiet window.
Use complete, matched endpoints per deployment. Record source revisions,
compiler and flags, module version and source ID, hook and loaded library
hashes, topology, executor, resource pressure and suspension. Preserve
per-round data outside temporary directories and commit compact summaries.
Accept no unexplained delivery or ownership failures. Aim for at most
1.05× Pilot 4 median and p95. Against native Agnocast aim for 1.10× and
retain 1.20× as an engineering milestone. Investigate reproducible misses
with absolute differences and variation across paired rounds. Include
Cyclone DDS, Zenoh and intra-process composition where semantics match.

Proceed without scheduled approval pauses. Escalate incompatible public
behavior, significant unresolved regressions or a need for privileged
host changes. Keep the current release intact until a separate promotion.
See the [implementation journal](qualification/pilot5/JOURNAL.md).

## Unattended qualification

Stage 9 can precede the Stage 8 endurance run while the Pilot 4 and
Pilot 5 binaries remain frozen. Use the [overnight instructions](qualification/pilot5/overnight/README.md)
for the comparison and automatic handoff. Keep the shared Pilot 4 driver
for both RMWs and the split native client. Defer coupled 2.4.1 to a
separate driver window. Record each result independently. A later
implementation change requires repeating the affected qualification.
