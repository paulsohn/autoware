# Transparent dynamic publisher loans

Research patch for e6a649f. Apply only inside an isolated copy of the
verified workspace. The production checkout stays untouched. The base
and split native references use their existing libraries. The trial
changes two libraries, agnocast_transport and rmw_agnocast. The stock
3.0.0 heaphook, extended driver, rcl, rclcpp and ROS interfaces stay
unchanged. No type or topic names select the loan path.

## Hypotheses

* **Route** uses the hook's existing thread-local selection interface.
  A counter belongs to the borrowing thread. The loan keeps that
  counter alive and can release it on another thread. The hook looks
  up a raw pointer in initial-exec TLS, without allocating. This cannot
  distinguish message allocations from unrelated work on the same
  thread. The allocation test checks the scope of this behavior.
* **Reserve** temporarily resizes one unbounded sequence of flat
  generated messages to the last observed length and back to zero
  before returning a loan. This relies on the generated resize keeping
  vector capacity. It skips overlapping reservations and lengths above
  8 MiB of elements. This is a speculative element budget. It does not
  cap retained history, allocations in flight or total memory.
* Both validate the actual message before transferring it. The plan
  walks dynamic fields using C++ introspection. For a well-formed
  contiguous vector the first and last live element and nested
  allocations must all be in the one local writable mapping. Check
  string storage including its terminator. Empty sequences always
  fall back because introspection cannot expose unused capacity.
  Unsupported layouts retain the pilot path. A failed membership
  check copies to a fresh loan before cancelling the original. Address
  membership assumes valid generated C++ objects and exclusive access.
  It does not prove ownership, alias freedom or allocator provenance.

## Allocation caveat

In the experimental **Route** policy, the heap hook can place unrelated
allocations in the shared pool while the borrowing thread has an open
routed loan. This follows the [Agnocast 3.0.0 allocation heuristic](https://github.com/autowarefoundation/agnocast/blob/3.0.0/docs/shared_memory.md#memory-allocation-for-shared-memory).
Moving a loan to a worker does not move the allocation scope. Routing
on the original thread ends when its last routed loan is published or
returned, even if another thread completes it.

Keep the interval short. Allocate large scratch buffers and long-lived
caches before borrowing or after returning the last loan. An allocation
in the pool consumes space until freed and may be readable by processes
that map the pool. Keep sensitive data out of that interval.

For pilot evaluation, this is an accepted tradeoff. Routing that persists
after the last loan closes, unsafe delivery of private pointers and
incorrect reclamation remain defects. The [reliability checks](stress/README.md)
found a required rclcpp fix. When the pool is full, constructing a logger
before returning the loan can terminate the process. Rebuild consumers
with the corrected header when evaluating Route under pressure.

## Reproduce

Use the [construction workspace](../construction/README.md), including
the planning fixture and the earlier Path runner. Keep the matching
driver loaded. Run sequentially from the repository root in a fresh
build area with the prerequisite overlays.

```bash
q=$PWD/qualification/v3/transparent
bash "$q/stage"
python3 "$q/fixture.py"
python3 "$q/runner.py"
cd build
bash ownership-run/run smoke | tee transparent/smoke.log
SMOKE=$(head -1 transparent/smoke.log) bash ownership-run/run measure | tee transparent/measure.log
python3 "$q/report.py" "$(head -1 transparent/smoke.log)" "$(head -1 transparent/measure.log)"
cd ..
python3 "$q/variation.py"
python3 "$q/diagnostics.py" "$(head -1 build/ownership-vary/smoke.log)"
bash "$q/replay"
python3 "$q/diagnostics.py" "$(head -1 build/transparent/replay.log)"
```

The guest contracts run with the default experimental route policy.
Smoke compares the addresses of the root, header string, array and
each nested string or lane-ID sequence plus boundaries. Each callback
also verifies the previous message. Fault frames 0–7 exercise normal
fill, moving a private vector, moving one private string, empty with
private reserve, cross-thread fill, cross-thread publish, clear and
shrink. The helper checks unrelated 32 KiB allocations during two
outstanding loans, cancellation on a worker, exception unwinding and
a loan returned after the originating thread exits.

The timing campaign disables the full address walk in the application,
retains array identity checks and rotates the four arms. Each launch
checks 60 frames and times the last 50. Ratios are medians of
within-round ratios. The replay interleaves original Path binaries
(base, route, native) with the new instrumentable binaries (fresh,
candidate, client). It only checks for large fixture effects.

## Narrow follow-up

After variation, run the independent RMW-only patch from the same
verified baseline. It keeps the transport binary identical, uses no
ambient routing, and uses the previous element count only for one
flat sequence. It remembers the loan, initial element address and
requested length. It copies if the sequence moved, grew beyond the
request, or shrank below half the request. This last threshold follows
the existing byte Buffer policy. It bounds speculation in this fixture,
not all memory in arbitrary application-controlled containers. Recheck
the unmodified contracts and replay variable sizes.

```bash
bash "$q/flat"
python3 "$q/diagnostics.py" "$(head -1 build/flat-loan/smoke.log)"
```

In variation.csv and flat.csv the frame at index 10 holds a second
loan open. At index 11 a different thread fills the message. Empty
sequences always use fallback. Fallback can require a second root and
the initial allocation can still fail under pressure. No new heap
allocation policy should be inferred from the nominal throughput runs.
