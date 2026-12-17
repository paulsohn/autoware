# Pilot.2 ownership and recovery audit, 2026-12-17

> **Evidence correction.** The original measurements below used the stock
> driver and are excluded from pilot qualification. Use the [matched pilot
> replay](matched/README.md) for conclusions. Compatibility mode is reserved
> for explicit comparisons with native Agnocast.

**The frozen pilot.2 has three confirmed defects.** This first pass covers
publisher ownership, shutdown, Buffer replacement and reader admission errors.
It leaves a full concurrency review, kernel cleanup review and gateway audit open.

Target standalone v0.1.0-pilot.2 (4b3a265835a482e38ac35fdee0fd6aa49c8f7841).
All source references below are relative to its src directory. Test-only
code lives here in the experiment checkout. The baseline uses the unchanged tag.

## Reproduce

Use the [composition preflight environment](../composition/README.md).
Build the frozen overlays once if they are absent. Use an exclusive test
environment on ROS domain 89. The runner starts an isolated child for
each case. On pilot.2 some children terminate abnormally or time out.
The suite returns nonzero if any case fails.

```bash
bash experiments/rmw-agnocast/composition/run.sh build
bash experiments/rmw-agnocast/audit-pilot2/run.sh
```

[Observed results](observations.txt) cover 22 cases, 15 passing and seven
failing. Repeated the failure cases with the controls. The stock 2.4.1
driver reported compatibility mode. The evidence concerns userspace paths.
Recheck on the matching patched driver before accepting any fixes.

## 1. Critical — an outstanding publisher loan crosses shutdown

[Shutdown probe](probe/lifecycle.hpp). Keep the publisher alive. Borrow,
shut down the context, let the unpublished loan go out of scope, then reset
the publisher. UInt64 terminated with SIGSEGV and PointCloud2 with SIGABRT
and an invalid free. Returning before shutdown passed for both types.
An initial probe saw can_loan_messages change from true to false. Removing
that extra query reproduced both crashes.

- rclcpp/include/rclcpp/loaned_message.hpp lines 65, 113–125 and 173
  decide ownership from current capability at each operation.
- rcl/src/rcl/publisher.c lines 258–267, 418–434 and 477–487 reject an
  invalid context. After shutdown the destructor selects the application
  allocator even though the middleware supplied the storage.
- rmw_agnocast/src/endpoints.cpp lines 518–528 and endpoints.hpp still own
  outstanding typed and Buffer loans. Cleanup can run a second time.

The two client source files are byte-identical to their respective upstream
bases 9a1e199a and 3266126f. No claim of a crash on another middleware.
Track allocation origin across move, destruction and release. Also allow
return of a previously issued loan with a live publisher after shutdown,
while keeping borrow and publish disabled. Verify exactly one return and
no allocator mismatch, including fallback loans and moved loans. Audit an
attempt to publish during shutdown separately.

## 2. Critical — handing off a typed publisher loan terminates the process

[Handoff probe](probe/ownership.cpp). Move one loan to a worker and join
before publisher destruction. No concurrent access to the message.
UInt64 and String both exited 1 on publish and on automatic return.
All same-thread controls passed. PointCloud2 also passed on the worker.

rmw_agnocast/src/rmw.cpp lines 557–588 and 630–641 keep a transport loan
open across application code. agnocastlib/src/agnocast_publisher.cpp lines
21–42 and 115–128 increment a thread-local allocation counter at borrow.
agnocastlib/include/agnocast/agnocast_publisher.hpp lines 45 and 66 decrement
the completing thread's counter. A fresh worker observes zero and exits.
BufferLoan::reserve in rmw_agnocast/src/endpoints.cpp limits the allocation
scope to a single operation instead.

Keep the shared allocator scope inside middleware calls. For fixed types
evaluate a pool allocation with scoped accounting. For dynamically allocated
members use a local staging message and copy into shared storage at publish,
or disable unsupported loan types until portable. Simply removing the
counter check leaves the originating thread in shared allocation mode.
Verify cancellation, cross-thread publication and actual remote contents
for dynamic fields before performance testing.

## 3. High — a reused receive Buffer can block its ROS context

[Reuse probe](probe/lifecycle.hpp). An application-owned Buffer releases
its last storage reference by triggering an rclcpp guard condition. Clearing
the destination before take passed. Replacement inside take entered the
deleter and did not return within six seconds. No other thread is needed.

rmw_agnocast/src/rmw.cpp lines 451–452 hold the context mutex through
take_locked and restore (lines 406 and 123–129). Resetting the old backend
invokes cleanup. Triggering the guard in context.cpp line 207 reacquires
that same non-recursive mutex. Batch take holds the same lock at line 511.
This test covers a custom release callback, not ordinary CPU destruction.

Keep queue selection and sample lifetime protected. Move application
cleanup and backend operations outside the context lock. Preserve ordered
takes, failed-take retry semantics and the batch contract. Test repeated
destination reuse, batch reads and shutdown with retained owners.

## Recovery controls and remaining work

All four reader_failure_check.cpp cases passed. Both background and direct
acquisition reported injected admission exceptions and allocation failures
and accepted a replacement subscription on the existing wait set. This
does not exercise kernel resource exhaustion. The transport still calls
exit on some failed publish, mapping and reference-release operations.
Review those paths separately before claiming recoverable driver failures.

## Candidate validation

For the candidate, keep the sibling standalone checkout at ../rmw_agnocast
with the patched rcl package. After building the frozen overlays, run

```bash
bash experiments/rmw-agnocast/audit-pilot2/candidate.sh
```

This builds a separate Release overlay with the sibling rcl, the experiment’s
rclcpp and rmw_agnocast, and pilot.2 agnocastlib and agnocast_buffer. It runs
the 22 baseline cases, an additional check of library paths and allocation
scopes on both threads, then the RMW contract suite. Use a free domain 89
and leave 90 free for the domain isolation check.

### Client layers

Searched ros2/rcl and ros2/rclcpp for loan return, shutdown, allocator and
move issues. [rclcpp #1806](https://github.com/ros2/rclcpp/issues/1806)
and [#2671](https://github.com/ros2/rclcpp/issues/2671) concern adjacent
ownership questions. No matching rcl return fix surfaced.
Tried the LoanedMessage header from [rclcpp #3485](https://github.com/ros2/rclcpp/pull/3485)
at 8ea47c8e against the frozen Lyrical probe first. The compiler dependency
list confirmed the header override. Both return-first controls passed.
Shutdown-first still exited 139 for UInt64 and 134 for PointCloud2.
This isolates the header change and does not test the whole PR.

- [rcl 7495d4a](https://github.com/paulsohn/rcl/commit/7495d4a)
  allows returning an existing loan until publisher finalization. Borrow
  and publish still require a valid context. On Rolling 11dbc295 the
  new test failed before the change and all 19 publisher tests passed after.
- [rclcpp 2480733e](https://github.com/paulsohn/rclcpp/commit/2480733e)
  remembers the allocator origin across move, destruction and release.
  It also returns the released loan if RCL rejects publication before
  dispatch due to shutdown. Both new tests failed on Rolling 27d420d7.
  All six LoanedMessage and 29 publisher tests passed after the change.
  Rebuild consumers together because the template layout changed.

Rolling checks used the Release colcon targets test_publisher in both
packages and test_loaned_message in rclcpp, Cyclone DDS, and mocked loan
operations. Each test binary loaded its own freshly built package library.
The Lyrical check below exercises actual publisher loans across both layers.

### Middleware

Fixed-size typed loans stay in shared storage. End the transport's
thread-local allocation scope before handing a loan to the application
and pair completion with a scope on the completing thread. Dynamic typed
messages, including nested strings and sequences, use local staging and
a copy on publish. This costs a copy even when the same thread publishes.
The existing byte Buffer transfer path remains separate.

Move displaced non-CPU backends into a list that outlives the context
lock during a single or batch take. Deserialization still happens in queue
order. Application cleanup can then trigger the same context safely.

### Lyrical results

[Candidate results](candidate-results.txt) show 22/22 baseline cases,
the allocation scope and library check, and 27/27 RMW contract scenarios
passed with no skips. The new topic_handoff case fills a long string on
the worker and verifies the bytes in another process. The buffer_roundtrip
case now checks reentrant cleanup during single and batch reads. Both
passed ten additional runs each. To repeat those checks inside the
candidate environment, use

```bash
ctest --test-dir candidate/build/rmw_agnocast -j1 --output-on-failure -R '^(buffer_roundtrip|topic_handoff)$' --repeat until-fail:10
```

These are userspace correctness results on stock 2.4.1 in compatibility
mode. Deferred history reclamation was unavailable. Repeat on the matched
driver and hook before promotion. Measure dynamic typed loan costs separately.

## Quick comparison of dynamic publisher loans

After both builds above, use a quiet host and exclusive ROS domain 89.

```bash
bash experiments/rmw-agnocast/audit-pilot2/path.sh
```

The runner reuses the existing payload matrix C++ probe with extra timestamps
and an ordinary publication control. All arms run one Release executable
with the candidate client libraries, standalone CIE, the same agnocastlib,
and the same hook and driver. Only the old arm selects the frozen RMW
library. Each process checks its mapped libraries. The historical CIE
override limits only the callback group announcement history to 16.
The Path topic uses reliable KeepLast(4).

For each of 10 and 50 Hz, run all six orders of the three arms in separate
process pairs. A writer fills 64 poses with 80-character frame IDs.
A reader checks order, contents and retention through the next callback.
Compare addresses for the message, pose vector and last string. All three
must match on the old loan path and differ on the staged and ordinary paths.
The writer and reader use a shared monotonic clock. Exclude ten warmups
from each 60-frame launch. Output columns are median and p95 in microseconds
for borrow plus fill, publish call, publish entry to callback, and start of
construction to callback. The publish call overlaps the delivery interval.
Ordinary publication times construction on the stack and excludes subsequent
destruction. Paired differences subtract the old arm within each block.

### 2026-12-17 results

[Per-frame samples](path-samples.csv) and [summary](path-summary.txt).
The host used stock 2.4.1 in compatibility mode. All 2,160 frames passed
the checks. Each cell pools 300 warmed samples. Values are median/p95 µs.

| Hz | Path writer | Build message | Publish call | Publish to callback | Build start to callback |
|---|---|---:|---:|---:|---:|
| 10 | pilot.2 loan | 8.97/15.24 | 13.57/22.03 | 52.52/69.52 | 61.52/81.26 |
| 10 | staged loan | 6.48/12.86 | 21.24/31.50 | 60.57/81.61 | 68.19/93.33 |
| 10 | ordinary | 3.63/6.22 | 21.02/29.57 | 57.57/76.53 | 61.02/81.71 |
| 50 | pilot.2 loan | 6.93/9.95 | 10.50/14.22 | 45.07/68.07 | 52.13/74.86 |
| 50 | staged loan | 3.78/5.85 | 17.57/22.41 | 52.59/70.39 | 57.10/74.44 |
| 50 | ordinary | 2.48/3.86 | 16.14/21.87 | 49.70/68.94 | 52.45/71.31 |

Every paired block showed lower median fill time and higher median publish
and delivery times with staging. The median of paired delivery differences
was +12.52 µs at 10 Hz and +6.46 µs at 50 Hz. Timing varied between
launches, particularly the 50 Hz tail. The control does not establish a
benefit for the staged loan over ordinary publish. This comparison covers
one dynamic type and excludes a new transport design and native Agnocast.

See the [scoped allocation experiment](scoped/README.md) for two isolated
alternatives to staging and their worker and latency checks.

The [portable fill experiment](portable/README.md) tests the same application
binary on three RMWs and compares optional dispatch with the direct helper.

## Adoption and follow-up

The staged implementation is in experiment commit 610ed7b6b and standalone
b77c02f. Use the standalone rcl package including 4a4a060. The scoped and
portable variants remain test-only. See the [reader lifetime audit](lifetime/README.md)
for retained handle costs and the remaining concurrency questions.
