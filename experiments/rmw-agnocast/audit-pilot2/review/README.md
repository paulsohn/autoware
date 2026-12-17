# Pilot disclosure audit

Scope begins at experiment 14d030186 and standalone 12c9fb3.
Track each area by evidence, severity and disposition. A blocker prevents
responsible pilot use. Recommended work improves the pilot with limited
risk. Deferred work requires a separate design or qualification run.

- [x] Ownership, shutdown and error propagation
- [x] Gateway ownership and recovery
- [x] Dynamic discovery and domain separation
- [x] Driver reclamation after abnormal exits
- [x] Architecture and responsibility boundaries
- [x] Readability, duplication and maintenance
- [x] Test coverage and reliability
- [x] Developer instructions and implementation consistency

Endurance, timing and physical multi-host qualification are separate.

## Decision

Adopt inventory withdrawal and retry expiry. [Replay results](adopted.txt)
cover both networks and both ownership modes. At 75,430 bytes the configured
route delivered all three samples while the discovered route delivered the
first and last. At 230 bytes discovery resumed without restarting the owner.
Narrowing the namespace preserved all samples on both routes. A Cyclone DDS
peer in a second IPC namespace confirmed withdrawal and recovery. The
gateway package test covers equality at the limit and repeated overflow.
The automatic supervisor kill separately delivered 223/240 on this replay.

## Reproduce

Use the experiment root and the current candidate overlay from the
[reader adoption](../retire/README.md). Reserve domains 89 and 90. The
[runner](run.sh) uses the existing network-isolated Lyrical container,
sequential Release builds, a 2700 MiB limit and the host memory watchdog.
The preflight checks driver 2.4.1+rmw.1, srcversion D4B462B6C139F3CCA296C16,
the registered hook and deferred history. The new gateway build uses the
candidate overlay. The gateway and discovery sources, RMW, Buffer, transport,
rclcpp and staged rcl compared equal to the standalone packages with diff -qr.

```bash
cd experiments/rmw-agnocast/audit-pilot2/review
bash run.sh build
bash run.sh discovery
bash run.sh groups
bash run.sh domains
bash run.sh routes
bash run.sh exits
bash run.sh size
bash run.sh retry
bash peer.sh
bash run.sh manual
```

The [original audit records](results.txt) cover functional behavior. Only the native
transport and the driver participate in the exit probe. The new routes
probe checks mapped local libraries. Network peers intentionally use
Cyclone DDS or Zenoh. Each container represents one shared-memory island. peer.sh adds a second
container limited to 900 MiB on the same loopback network.
This pass does not establish physical network behavior, an endurance
bound, or full source verification.

## Reliability

1. **Ownership and errors — retain the adopted fixes.** Reused the unchanged
   [31-test result and lifetime controls](../retire/adopted.txt). The
   notification owns no application captures after their wrapper is gone.
   Final context cleanup can wait for a retiring worker. Transport count
   failures can still exit the process in agnocast_publisher.cpp and
   agnocast_subscription.cpp. Keep that distinction from recoverable take
   errors in the pilot limitations. A broader conversion requires an
   explicit unknown-count state so service readiness cannot mistake a
   failed query for no peer. No new count failures were observed.
2. **Ownership and recovery — pass with loss during outage.** Manual and
   automatic owners delivered 40 ordered samples each. An automatic
   supervisor kill produced one replacement and 224/240 ordered deliveries.
   Both publishers delivered their last ten. The manual kill left the
   applications running with forwarding stopped. Four automatic kills
   exhausted three replacements in both contexts. The grouped tests passed
   all 240 deliveries across imports and exports, two launch modes and both
   networks. Conflict and reverse-route checks rejected competing routes.
3. **Discovery — pass for ordinary graphs.** Twelve simultaneous elections
   covered compatible, conflicting and mixed starts across both networks.
   Each backend delivered 30 distinct ordered values over three create and
   withdraw cycles. The local observer also received 30, then reported zero
   graph and subscription matches after publisher death. Two simultaneous
   Cyclone domains each received only their 20 values and own control marker.
   Two mismatched context initializations failed before gateway launch.
   Aligned contexts then delivered 10/10.
4. **Driver reclamation — capacity recovered.** When a reader died with a
   loan, the surviving writer recovered its payload exactly once in 20/20
   trials. When the publisher died, its loan remained readable in 20/20.
   The initial probe incorrectly required an immediate zero native count.
   In agnocast_internal.c, pre_handler_publisher_exit marks the record
   removed. agnocast_ioctl_get_publisher_num still counts it. All 20
   observations returned one both before and immediately after loan release.
   The final trial admitted 1,024 simultaneous replacement publishers on the
   same topic and returned to zero after they closed. This exercises
   reclaim_released_publishers under registration pressure. Public topic
   counts use count_compatible in rmw.cpp. The separate graph test used
   ordinary rclpy receivers, without an explicitly retained loan. Defer
   filtering retired records in native introspection to a driver review.
   No claim of immediate memory return or coverage of exit queue overflow.

## Discovery findings before adoption

**Blocker for unrestricted mixed deployments.** The native scan in
gateway_discovery.py raises above 65,536 serialized bytes. The supervisor
treats that exit like any worker failure and tears down all routes.
[The live probe](size.py) added 450 long, distinct Int32 topic names.
The failing boundary is bytes, not a universal topic count.

| Design | Fixed values | Discovered values | Cost |
|---|---|---|---|
| Installed, broad namespace | 0 only | 0 only | Supervisor exited |
| Installed, narrow namespace | 0, 1, 2 | 0, 1, 2 | Excludes other names |
| [Withdraw oversized inventory](size.patch) | 0, 1, 2 | 0, 2 | Temporary gap in discovery |

Values 0, 1 and 2 denote before growth, during growth and after shrinkage.
The isolated worker measured 75,430 bytes then 230 bytes. It logged state
transitions and sent empty inventories while overloaded. This lets the
existing reconciler retire stale routes and resume on the next fitting
inventory. Prefer withdrawal plus a scoped namespace. Sending a partial
inventory could silently select an ambiguous type or direction. Pagination
needs generation-level assembly and expiry. Defer that design. See the adoption replay above.
The initial test harness waited for a dead gateway to release an application
barrier. The final replay explicitly releases that barrier on teardown.

**Recommended — expire retry entries.** network_loop removes active routes
but retains retry timestamps indefinitely. [Virtual-time replay](retry.py)
invokes the actual reconciliation callback with simulated route selection,
time and processes. After 500 distinct retirements the installed callback
retained 500 expired keys. [Expiry](retry.patch) retained zero. Both
suppressed reactivation after half a second and allowed it at one second.
The candidate scans recent retries each tick. This test measures entries,
not resident memory. Live churn passed on both networks.

## Maintainability and test review

- **Architecture, recommended.** Keep registration and polling in transport.cpp
  and queue admission in reader.cpp. Document the one exceptional ownership
  transfer in TransportReader::start next to the ReaderRetirement declaration.
  The lambda deletes the containing Reader and must use only the saved context
  afterward. The final handoff can delete that context too. Replace the
  boolean argument to begin with named operations when next touching this code.
  Preserve the external finalization barrier and the last-peer test.
- **Readability, recommended.** gateway.py combines CLI parsing, endpoint
  forwarding, owner election and supervision. Extract the deployment parser
  first. Today configured_routes produces argv and the caller parses it back,
  while discovery builds another argv list. Use one validated route definition
  and serialize only at process launch. Keep the current on-wire settings.
  Defer broader decomposition of rmw.cpp until loan and copy behavior have
  equivalent coverage on every path.
- **Duplication, recommended.** Python forward and receive and C++ read_exact
  callers enforce the same 64 MiB frame maximum independently. Add a shared
  boundary test across both receivers. Keep the 64 KiB discovery limit
  separate. The experimental standalone directory has two identical and six
  diverged counterparts of package C++ tests. Treat package tests as current
  contracts and keep pinned replay fixtures historical.
- **Tests, recommended.** The two gateway CTest programs passed. They cover
  sender framing and schema examples. Election, crash, dynamic policy and
  live route withdrawal currently live outside the standalone suite.
  Move the pure matching and retry checks first, then a device-gated process
  test with deadlines. Keep matched-driver identity checks. Replace sleeps
  in the route probes with positive readiness conditions before using them
  as release gates. The private graph-cache check in retirement_check.cpp
  deliberately couples that test to the internal layout.
- **Configuration, recommended.** The installed discovery-only parser
  accepted misspelled input and output reliability values. Fixed routes
  subsequently use argparse choices. Discovered routes derive reliability
  from the writer and only consume configured depth. Reject invalid enum
  values at the JSON boundary and explain which defaults apply. Also
  validate network selection there instead of splitting checks across
  configured_routes, CLI choices and discovery launch.

## Manual audit

Both tutorials had 30 Bash blocks each passing bash -n. Local Markdown
paths resolved after excluding C++ lambda syntax. The installed sample
files produced the expected two directions including the import from
/to_robot/commands to /commands. The first audit assertion reversed the
import and was corrected. ros2 run located topic_gateway and check_runtime.
The strict check and runtime_check.py ready controls passed. This was a
sourced-overlay check, not a clean install, recording or boot rehearsal.

Suggested additions to both tutorials before disclosure

- A manually started gateway needs a manual restart. Joining it from a
  local context leaves that policy intact. Each automatically supervised
  context gets three recovery attempts across its lifetime. Successful
  rejoins consume attempts. After exhaustion check the configuration and
  start a fresh context. Local publishers can continue during an outage.
- Discovery covers visible volatile topics with unambiguous direction,
  matching type identity and compatible reliability. Explicit routes take
  precedence. Scope discovery to the smallest useful namespace. Both manuals now cover
  the 64 KiB limit and automatic recovery.
- A serialized payload above 64 MiB exceeds the gateway frame limit.
  Gateway recovery does not replay missed volatile samples. Final service
  responses still need client coordination as described in step 8.
