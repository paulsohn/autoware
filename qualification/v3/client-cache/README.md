# Coordinating access to the node type cache

The [upstream discussion](https://github.com/ros2/rcl/pull/1384) asks which
layer should serialize cache operations. We tested Sudarshan Sridhar’s
[client-side proposal](https://github.com/sudarshan-sridhar/rclcpp/commit/c8f54231d36b5e8be2d96c7ffb54403abd3138a8)
on Lyrical. This branch uses his original deleter lookup, lock sites and concurrent
entity test. The pilot also calls C functions directly in its native
service bridge. Those calls need the same guard.

A node owns its registered types. Creating or destroying an endpoint
changes that set. Configuring service introspection can create or destroy
an internal publisher. The type-description service needs the guard until
it has copied both the description and sources. The same rule applies
when the last retained loan releases a subscription on another thread.
Ordinary publication, taking samples, waiting and application callbacks
do not acquire this guard.

## How the two implementations differ

The [node handle](../../../src/rclcpp/src/rclcpp/node_interfaces/node_base.cpp)
returned to callers aliases the NodeBase control block. Looking up the
inner handle’s deleter through that alias failed for two independently
created nodes. Both selected the fallback mutex. Pilot 5 at `06d80e6` associates the
underlying node address with a lock from initialization to finalization.
The registry lock protects only lookup and membership. Release it before
waiting on the node or calling rcl. Foreign nodes share a fallback lock.

A thread repeatedly toggling introspection could reacquire an ordinary
mutex while creators waited. The queued lock in Pilot 5
assigns tickets under a short mutex and blocks until the caller’s turn.
It orders requests after ticket assignment. It makes no guarantee about
OS scheduling or deadlines. Waking all waiters can cost CPU under
contention. Avoid calling back into the client layer with the guard held.
Build all consumers of client and service headers against the selected
overlay. The internal mutex types differ even though the exported lookup
symbol has the same name.

## Reproduce the checks

Use a fresh colcon workspace under the same Lyrical image as the
[executor qualification](../power/paths/qualification/README.md).
Use the extended 3.0.0 driver, matching stock hook and isolated network.
Run the [split build](../split-build) with the four rclcpp packages.
Provide the executor test dependencies including test_msgs. The test
package here is a plain CMake project selected explicitly from the pilot
root. In the Lyrical shell use the same Clang 21 Release flags as the
split build.

```bash
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CC=clang-21 CXX=clang++-21 CMAKE_BUILD_PARALLEL_LEVEL=2
flags=(-DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_POLICY_VERSION_MINIMUM=3.5)
colcon build --paths src/rclcpp --executor sequential --cmake-target test_node_type_cache_concurrency --cmake-args "${flags[@]}" -DBUILD_TESTING=ON
colcon build --paths qualification/v3/client-cache --executor sequential --cmake-args "${flags[@]}"
stress=build/rclcpp/test/rclcpp/test_node_type_cache_concurrency
probe=install/client_cache_checks/bin/cache_checks
timeout 50 "$probe"
timeout 20 "$probe" identity
timeout 15 install/client_cache_checks/bin/late_subscription
timeout 125 "$stress"
```

Repeat with rmw_zenoh_cpp and a local router. For rmw_agnocast, run in
a fresh process with the verified hook path available in HOOK.

```bash
export RMW_IMPLEMENTATION=rmw_agnocast
export ROS_DISABLE_LOANED_MESSAGES=0
timeout 50 env LD_PRELOAD="$HOOK" "$probe"
timeout 20 env LD_PRELOAD="$HOOK" "$probe" release
timeout 20 env LD_PRELOAD="$HOOK" "$probe" shutdown
timeout 20 env LD_PRELOAD="$HOOK" "$probe" observe
timeout 20 env LD_PRELOAD="$HOOK" "$probe" identity
timeout 15 env LD_PRELOAD="$HOOK" install/client_cache_checks/bin/late_subscription
timeout 125 env LD_PRELOAD="$HOOK" "$stress"
```

Run each command independently. The identity probe checks two unrelated
node handles. A shared fallback lock fails this probe even if mutual
exclusion works. The [late release probe](late.cpp) registers a static
owner before creating the first node. It holds a subscription past
`main` and observes the cache mutex through a weak pointer. Exit 10
means the mutex expired before the subscription. The probe stops before
finalization could access destroyed state. A backend may also impose
its own restrictions on calls at process exit.

The concurrency test stops its background threads only after the
creators finish. For a diagnostic control, copy the test and cap both
`!done` loop conditions with `i < 2400 && !done`. Do not substitute
this control for the original test.

The bridge exercise constructs actual vendored clients and services,
checks the last registration with all workers joined and queries a
changing type 300 times. Require both presence and absence. Successful
responses must include every source.

The three loan checks use a private context. Each retains the original
message after the executor and C++ node are gone and drops the caller’s
last context reference. A second thread returns the loan. Subscription
finalization must wait for the node guard and then release both the node
and its context.

* `release` checks normal teardown.
* `shutdown` shuts down the private context before returning the loan.
* `observe` keeps a weak reference to the C subscription handle. Its
  control block may keep the deleter alive after the subscription is
  finalized. The deleter must release the node at finalization, even if
  the observer remains in scope.

For the Path comparison apply [the paired harness](paired.patch) to a
disposable copy of [measure.py](../power/paths/measure.py). Use identical
Path control sources, rebuilding the old executable in /ws/compare against
the previous client headers. Mount the previous pilot install at /old,
the previous CIE install at /prior and the candidate at /ws/install.
Pass measure and a round number from 1 to 6, creating the corresponding
/ws/latency/measure directory and numbered child before each launch.
Use a local Zenoh router and the same host checks as the Path study.
For the follow-up use the single group `[("cyclone", "events")]`, pass
repeat and a round number from 1 to 10 and create the corresponding
numbered directories under /ws/latency/repeat. Reduce each run using
`python3 report.py /ws/latency/measure` or `python3 report.py /ws/latency/repeat`. The experimental unit
is a paired launch. Keep 5 and 35 ms intervals separate. The central
48 samples contribute 24 per interval. Report nearest-rank p95 within
each launch and the median across launches.

See the [journal](../JOURNAL.md) for results, failures and sanitizer scope.
