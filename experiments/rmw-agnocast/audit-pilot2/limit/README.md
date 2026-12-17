# Lowering the soft descriptor limit during a wait set's lifetime

Use the current candidate, the matched pilot driver and domain 89.
From the experiment root run
`bash experiments/rmw-agnocast/audit-pilot2/limit/run.sh`.

This repeats the 2026-12-16 Bazel wait_descriptor_limit observation
independently in colcon. Each child changes only its own soft limit.
An idle reliable reader polls two routes plus a wake descriptor. At
limit zero a fresh worker-backed wait cannot allocate an eventfd, so it
uses the existing condition variable. A normal wait then caches that
descriptor. Lowering the limit to zero again causes ppoll to fail even
though the descriptors are still open. A second idle test at two slots
checks the same condition with a finite timeout. All six lower slots are
occupied in the six-slot control. The poll array fits in this case.

| Build and reader | Guard at zero | Idle at two | Total poll errors in 20 cycles |
|---|---|---|---:|
| Current worker | Error | Error | 40 |
| Fallback worker | Ready | Timeout | 0 |
| Current direct | Error | Error | 40 |
| Fallback direct | Error | Error | 40 |

The [fallback](fallback.patch) handles EINVAL on opportunistic ppoll by
registering a condition-variable waiter under the context lock. It rechecks
readiness and uses the original deadline. It also passed an untimed guard
wait with an external watchdog. Direct readers lack an independent worker.

## Why defer this change

A separate child holds the soft limit at two across a publication and
the worker's next three-descriptor poll. Both builds report a persistent
poll IPC routes error on take after the limit is restored. Changing the
waiter alone therefore covers guard delivery and timeouts but cannot
guarantee continued reception. It also handles any EINVAL from that poll
as a limit problem. Avoid shrinking the limit below active poll sets.
Changing the polling mechanism would require broader validation.

See the [results](results.txt). These are functional checks. They do not
measure latency or memory consumption.
