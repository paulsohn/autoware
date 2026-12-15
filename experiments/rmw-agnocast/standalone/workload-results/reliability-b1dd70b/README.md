# Discovery handoff and Python service shutdown

Lyrical on one laptop, standalone b1dd70b, domain 175, private Docker IPC.
The gateway candidate is standalone commit be99292. The test overlay replaced
only the installed topic_gateway executable with that revision of gateway.py.

## Changing discovery namespace during shutdown

The original 18 s election timeout did not recur in 36 ordinary Cyclone DDS
elections. The original logs cannot establish its cause. The following test
demonstrates a specific way both compatible contenders can fail.

In an isolated Linux PID and IPC namespace, source the installed RMW, gateway,
discovery messages and network RMW. Set TEST_HEAPHOOK to the absolute hook
library path and TEST_GATEWAY_EXECUTABLE to the installed topic_gateway path.
From experiments/rmw-agnocast run with unused output directories.

```bash
export ROS_DOMAIN_ID=175
export TEST_HANDOFF=1
export TEST_RACE_NETWORK=rmw_cyclonedds_cpp
python3 islands/cold-race.py /tmp/handoff-cyclone
export TEST_RACE_NETWORK=rmw_zenoh_cpp
python3 islands/cold-race.py /tmp/handoff-zenoh
unset TEST_HANDOFF
```

The test pauses the retiring native worker for 1.5 s and verifies that the
wire publisher has disappeared while the domain lock remains held. Two new
automatic contexts request /race/b instead of /race/a. On b1dd70b both
Cyclone DDS contenders reported an existing owner. Each configuration had
a different phase lock even though discovery ownership spans the domain.

The candidate shares the phase lock within a domain. Both replacements
joined one generation on each network and the surviving lease kept publishing.
Active incompatible owners still reject conflicts. The existing bounded
startup wait remains in effect. Ordinary elections passed 18/18 on Cyclone
DDS plus six per network in the gateway suite and six on Cyclone DDS with
the final harness. Unit checks passed 2/2. All eight individual route cases
and four grouped cases delivered 20/20 per route. Manual and automatic
ownership checks passed. Forced owner death delivered 223/240 unique ordered
samples with recovery in 450.5 ms. Messages can be lost during replacement.

## Service shutdown

Run signal_probe.py from this directory with RMW_IMPLEMENTATION set and
LD_PRELOAD set to the hook for rmw_agnocast only. Use a fresh process for
each invocation. The injection uses a private Lyrical rclpy binding for testing.

```bash
python3 signal_probe.py default inject
python3 signal_probe.py ordered inject
```

The probe models a background shell job inheriting ignored SIGINT. It sends
SIGINT just before WaitSet construction and allows the signal handler 50 ms
to run. Default rclpy shutdown invalidated the context before construction
in 5/5 attempts on each of rmw_agnocast and rmw_cyclonedds_cpp, producing
RCLError at rcl/wait.c:110. Ordered shutdown passed 5/5 on each. The handler
only requests a stop and the spinning thread owns cleanup after spin_once
returns, with a 100 ms idle timeout.

For live calls use the executable built from ../../service_timing.cpp as
PROBE. Run in Bash with rmw_agnocast and the hook active.

```bash
python3 signal_probe.py ordered &
server=$!
"$PROBE" client /bench 8192
kill -INT "$server"
wait "$server"
```

Alternate default and ordered, reversing their order every pair. Across
24 pairs all 48 clients completed 100 warmup and 1,000 measured calls each.
Default exits 9 and 23 failed at the same wait-set initialization. All 24
ordered exits succeeded. This tests SIGINT handling in the fixture only.
It does not change rclpy, prove every shutdown path safe or establish an
RMW-specific service delivery fault.
