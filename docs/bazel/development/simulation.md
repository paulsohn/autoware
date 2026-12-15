# Simulators and sensor replay

[Developer guide](../DEVELOPING.md) · [Adoption plan](../PLAN.md) · [Experiment journal](../JOURNAL.md)

Use the sections relevant to the target you are changing. These are development procedures for targets with Bazel support.

- [External simulator fixtures](#external-simulator-fixtures)
- [Simulation primitives](#simulation-primitives)
- [Universe planning simulator](#universe-planning-simulator)
- [LiDAR sensor replay](#lidar-sensor-replay)
- [Composed LiDAR replay](#composed-lidar-replay)
- [Declared-rate replay load](#declared-rate-replay-load)

## External simulator fixtures

Keep a simulator's installation, process and host/GPU provisioning outside the
Autoware product dependency closure. The repository owns the client, tests,
scenarios and fixture contract. The operator supplies and reserves the server.
A native installation is sufficient; an OCI image is an optional fixture format.
Keep server archives and installations outside the checkout.

Live checks observe state that Bazel cannot hash. Give these tests the external
tag to require execution on every invocation, and no-cache/no-remote/no-sandbox
for local external-service access without action-cache reuse. Keep ordinary
client/unit tests cacheable. The exclusive tag serializes tests within one
Bazel invocation; the operator must reserve the instance against other users
and runners. See [Bazel's test-tag semantics](https://bazel.build/reference/be/common-definitions#common.tags).

### CARLA live-test contract

The selected profile uses a specifically identified CARLA 1.0-family server built with ROS 2 and started
with --ros2 and -rmw=cyclonedds. The pinned client is typesafe-carla 0.8.15.
The root live profile selects its embedded ue58-dev backend, with client
1.0-f522b4626 and server 1.0-d795c0dc1.
Use the same ROS domain for the server and test; the test defaults to 103.
Check the server's UDP buffers and DDS network configuration before starting
its ROS sockets. The live suite changes world settings, advances time, spawns
and destroys actors. Reserve a dedicated instance with no other tick owner.

The gate takes these external inputs:

| Variable | Meaning |
| --- | --- |
| CARLA_HOST | Required explicit host of the reserved server; there is no implicit localhost selection. |
| CARLA_PORT | RPC port, default 2000. |
| CARLA_SERVER_ARTIFACT | Required sha256:<64 lowercase hex digits>, identifying the selected native archive or OCI manifest. |
| CARLA_SERVER_VERSION, CARLA_CLIENT_VERSION | Exact clean 1.0-family versions selected in the root live-test profile. The generic preflight defaults both to 1.0. Dirty revisions and mutable names are rejected. |
| ROS_DOMAIN_ID | Test domain, default 103; override with --test_env when the reserved server uses another domain. |

Verify the native archive or OCI manifest against the selected digest before
starting it. Keep the source URL/image reference, digest, startup command and
installed maps with the experiment result. The test records the supplied digest
as operator-declared provenance; CARLA RPC cannot attest the running binary's
checksum or middleware. A digest string alone does not prove artifact identity.

Start the qualified native server from its external installation:

```sh
"${CARLA_ROOT:?Set CARLA_ROOT to the external installation}"/CarlaUnreal.sh \
  --ros2 -rmw=cyclonedds -ros-domain-id=103 -carla-rpc-port=2010 -nullrhi -nosound
```

Export CARLA_HOST, CARLA_PORT and CARLA_SERVER_ARTIFACT for that installation, then
request the live gate explicitly:

```sh
bazel test --config=runtime --config=cyclonedds --config=expensive \
  --test_output=errors //bazel/tests/autoware_carla_interface_v2:server_test
```

The driver first validates the inputs, contacts the server with a five-second
RPC timeout and reads its version, current map and required blueprints. This
probe does not spawn actors or change the world. It requires the exact selected
client/server versions and the native Autoware vehicle attribute.
An explicitly selected revision still needs the full live gate; matching its
version string alone does not establish protocol compatibility. It then
runs all four unchanged original live checks and the native transport companion,
retaining the no-skips gate.
It never starts, downloads or stops the server.

The test emits carla_server.json in its Bazel undeclared outputs with the
declared artifact, observed versions/map, endpoint, test RMW/domain and UTC
start time. Retain that file alongside test.log and the operator's startup
record. Missing prerequisites fail the gate. Neither a preflight pass nor the
original actor-lifecycle tests alone qualify actual DDS sensor/control delivery,
closed-loop behavior or camera recognition. See the qualification scope in
[Phase 9.21.2](../PLAN.md#phase-921-full-modular-runtime-acceptance-complete-for-selected-profiles).

The transport companion uses bazel/runtime/carla_sensor_kit.yaml. This root-owned
LiDAR/IMU/GNSS profile matches the generated AWSIM sensor frames, including the
VLP-16 scan frame's 0.0377 m mounting offset. Original upstream tests keep their
own default kit. The companion checks actual message delivery, advancing stamps,
XYZIRCAEDT field offsets, native vehicle status and acceleration/braking with both
volatile and transient-local control publishers. It checks increasing in-ring
azimuth and the [0, 2*pi) range, so schema and frequency alone cannot qualify
incompatible point data. It writes counts, timestamps
and measured vehicle motion to carla_native_transport.json. Run these checks
against the reserved external instance; offline passes do not replace them.

The selected native sensor profile requires CARLA's LiDAR azimuth attributes from
[carla-simulator/carla#10206](https://github.com/carla-simulator/carla/pull/10206):
clockwise direction with a 0–360 degree range. The 1.0 release lacks them; its
default decreasing azimuth causes Autoware's ring filter to discard every point.
Use a specifically identified fixed server for that profile and qualify its
client/server pair in the root live-test profile. The qualified archive has SHA-256
37a91d06600453b8509b2613c77a008994946c752d283077b7275722f7a11b40
and reports source d795c0dc1fd63818aaaadf442114ab36114bcc72.
Keep an already verified copy outside the checkout. The official
https://downloads.carlasim.com/Linux/Dev/CARLA_UE5_Latest.tar.gz URL is mutable;
a later download must be verified and qualified separately. Do not infer
useful point data from topic frequency alone. Native transport acceptance
still does not establish computed localization or full driving.

The map/sensor resource gate is independent of the external server:

```sh
bazel test --config=runtime --config=cyclonedds --test_output=errors \
  //bazel/tests/autoware_carla_interface_v2:resources_test
```

autoware_carla_map_asset exposes the pinned Town10HD data through its own index.
The AWSIM description and launch packages expose their original resources.
This gate checks the map's Local projection and binary PCD, expands the actual
xacro with indexed dependencies, and compares the product's sensor poses to
the generated TF joints. Resource acceptance does not qualify NDT or driving.

### Modular CARLA driving gate

Reserve the qualified server described above, then export CARLA_HOST,
CARLA_PORT and CARLA_SERVER_ARTIFACT. Run the bounded driving test explicitly:

```sh
bazel test --config=runtime --config=cyclonedds --config=expensive \
  --test_output=errors //bazel/tests/autoware_carla_interface_v2:product_test
```

The test starts //bazel/runtime:modular_carla and owns the simulator ticks.
It selects Town10HD spawn index 10, a straight-road goal 30 m ahead and a
physical obstacle 18 m ahead. It seeds localization once, waits for computed
NDT/EKF and perception, sets a route and engages through AD API. It requires
motion, a stop with body clearance, continuation after obstacle removal and
arrival near the goal. Do not run another bridge or tick owner concurrently.
The test cleans up the product and its actors. The operator owns server shutdown.
Retain product.log and carla_product.json from Bazel's test undeclared outputs.
The report includes milestones, sensor-stage counts, diagnostic graph levels
and sampled physical/computed positions and speed.

The root product uses carla_adapi.param.yaml, which preserves the source defaults
with a half-second diagnostic period. Publishing at the graph's one-second
stale threshold causes periodic availability loss. Keep the faster publication
and the health checks together. The simulator supplies traffic-light states
directly for this LiDAR-only profile. This gate does not qualify image-based
traffic-light recognition, arbitrary junctions, additional maps or real-time
performance.

### CARLA failure and recovery gate

Use the same reserved fixture and exported endpoint/artifact variables. Run the
fault sequence with the positive driving control and native interface suite:

```sh
bazel test --config=runtime --config=cyclonedds --config=expensive \
  --local_test_jobs=1 --test_output=errors \
  //bazel/tests/autoware_carla_interface_v2:failure_test \
  //bazel/tests/autoware_carla_interface_v2:product_test \
  //bazel/tests/autoware_carla_interface_v2:server_test
```

failure_test interrupts LiDAR delivery, replays frozen-stamp data, restores
native sensing, and terminates the owned NDT process. It requires diagnostic
failure, blocked engagement, braking and physical stopping. Input recovery
holds STOP until explicit engagement and renewed motion. Process recovery uses
a complete product restart, fresh localization, routing, engagement and arrival.
The test does not install a supervisor or enable automatic node respawning.

For runtime recovery tests, match diagnostic structure/status IDs across
restarts. Require output stamps newer than the restart boundary and renewed
physical motion, so retained messages or an earlier stop cannot satisfy recovery.
Check both diagnostic leaf freshness and the composed mode graph. Record the
rejected API response and command/physical response, rather than treating a
warning alone as successful fault handling. Keep faults confined to owned
processes and actors. Assert process cleanup before restarting and actor cleanup
afterward. carla_cleanup.json records owned and remaining actor IDs.
carla_product.json records the fault snapshots, initialization seeds, product
exit codes and sampled physical/computed state. These gates cover the selected
LiDAR/NDT failures at 0.2x simulation speed. They establish no real-time deadline,
physical actuator-fault coverage or general recovery guarantee.

## Simulation primitives

The simulator, dummy perception and door simulator expose their original native
executables and launch/parameter resources through package-owned ament indexes.
Run each module's complete original suite and its root launch gate together:

```sh
bazel test --config=runtime --config=cyclonedds --local_test_jobs=1 \
  --nocache_test_results --test_output=errors \
  @autoware_simple_planning_simulator//... \
  @autoware_dummy_perception_publisher//... @autoware_vehicle_door_simulator//... \
  //bazel/tests/autoware_simple_planning_simulator:launch_test \
  //bazel/tests/autoware_dummy_perception_publisher:launch_test \
  //bazel/tests/autoware_vehicle_door_simulator:launch_test
```

Use the separate embedded-Python command above for the learning connector.
When including simple_planning_simulator.launch.py, supply its caller-owned
initial_engage_state, motion_publish_mode and vehicle_model_pkg configurations,
and the vehicle_info_param_file from the selected indexed description. Keep
these choices in launch composition. The primitive fixture uses the core
sample description; original AWF workflow adoption belongs to the
[simulator milestone](../PLAN.md#awf-planning-simulator-milestone).

## Universe planning simulator

The original simulator product uses sample_vehicle/sample_sensor_kit,
CPU/Cyclone DDS and Agnocast off. Run these commands from the repository root;
no host ROS environment needs to be sourced. Build first:

```sh
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel build --config=runtime --config=cyclonedds \
  //bazel/runtime:planning_simulator
```

Then launch the original RViz window, keeping waiting messages in a log:

```sh
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  DISPLAY="$DISPLAY" XAUTHORITY="${XAUTHORITY:-}" \
  XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-}" ROS_DOMAIN_ID=108 \
  bazel run --config=runtime --config=cyclonedds \
  //bazel/runtime:planning_simulator -- rviz:=true \
  > "${TMPDIR:-/tmp}/autoware-planning-simulator.log" 2>&1
```

Keep that terminal running. If no window appears, inspect the last 80 lines of
that log. The desktop must expose an authenticated X11/XWayland display and a
compatible OpenGL driver. The camera panel displays No Image in this simulated
rule-based profile. For manual lane driving:

1. Wait for the point-cloud/vector map and AutowareStatePanel to load.
2. Select **2D Pose Estimate**. Click a lane and drag along its direction;
   release and wait for Localization to become Initialized. For the first
   example, use the slanted straight road southwest of the central junction
   and drag northeast along it. The original
   adaptor fits the pose height to the indexed map.
3. Select **2D Goal Pose**. Click a reachable lane ahead, drag along the lane
   direction and release. Keep the first goal about 17 m ahead and before the
   junction. Wait for a route/trajectory and available **Auto**.
4. Click **Auto** in AutowareStatePanel. Observe the vehicle move and stop at
   its goal. Press **Ctrl+C in the launching terminal** to stop all nodes;
   the original launch can respawn RViz if only its window is closed.

The repeatable short scenario is recorded in
bazel/tests/planning_simulator_resources/scenario.yaml: start
(3717.2395, 73720.8438), goal (3732.0, 73728.6), heading about 28 degrees
counterclockwise from map +X, on lanelets 9102/9540. The typed equivalent is
//bazel/tests/universe_launch:lane_driving_test. It initializes through the
same /initialpose adaptor, sets a route through the public API, requests Auto,
and requires actual displacement, autonomous control, bounded arrival and stop.
The original GUI pose/goal/Auto workflow and this typed gate are validated.
Use **Clear Route** before selecting another route. The expected arrival state
is shown below; camera placement and mouse precision can differ.

![Original RViz after lane-driving arrival](../images/planning-simulator-arrived.png)

For a headless session, use the same target with rviz:=false. The target supplies
original launch/config resources, real default rule-based planners/safety nodes,
native SDK runtime files and caller-selected sample model indexes. The map
resolves through autoware_map_asset; no map_path/data_path or absolute checkout
path is needed. Root planning_simulator_rviz composes the selected original
plugin indexes. The wrapper and YAML/XML frontends belong to the actual runnable
target's Python dependencies; test-only imports must not hide missing inputs.

The shared root configuration in bazel/runtime/cyclonedds.bzl sets
MaxAutoParticipantIndex=119. RMW's default of 32 is insufficient for this
single-host process graph. This controls discovery capacity, not kernel/network
provisioning or communication isolation. A different deployment topology must
select and validate its own domain/discovery configuration.

Run //bazel/tests/universe_launch:all with --config=expensive, the same build
configs and --local_test_jobs=1 --test_output=errors when changing this product
composition.
It exercises the original seven subsystem launches, full headless XML and the
closed-loop driving case. Component/standalone readiness, retained map/vehicle/
diagnostic resources, API version and clean shutdown remain part of the gate.
Routine component work keeps its own scoped suite. Existing core distribution
products retain their own scope; they do not package this simulator automatically.

## LiDAR sensor replay

The checksum-pinned official recording is @official_sensor_replay//:bag.
Its matching indexed map is @autoware_replay_map_asset//:ament_index. These
resources coexist with the planning simulator's map. Resolve map/calibration
resources through their owning indexes; use no HOME or workspace fallback.

Inspect the actual packet types, calibration/frame contract and timebase before
selecting a replay launcher. This recording contains three raw Velodyne streams,
IMU, GNSS and vehicle feedback. Its recorded /clock agrees with sensor headers;
database envelope timestamps use another epoch. Preserve recorded /clock and
omit ros2 bag play --clock, which would create a competing timebase. The native
replay CLI declares C++ :rosidl_libraries and package indexes in addition to
Python interface bindings; Python imports alone do not supply native typesupport.

Regenerate the input inventory with the declared inspector:

```sh
bazel run --config=runtime --config=cyclonedds --config=expensive \
  //bazel/tests/modular_replay:inspect_bag > /tmp/replay-inventory.json
diff -u bazel/tests/modular_replay/inventory.json /tmp/replay-inventory.json
```

The following sequential batch checks the complete current input/decoder scope.
It does not establish full modular Autoware acceptance. The original Nebula
suites use their original fixtures; the root companion additionally runs three
production nodes with live acquisition disabled.

```sh
bazel test --config=runtime --config=cyclonedds --config=expensive \
  --local_test_jobs=1 --test_output=errors \
  //bazel/tests/modular_replay:map_test \
  //bazel/tests/modular_replay:inputs_test \
  //bazel/tests/modular_replay:nebula_interfaces_test \
  //bazel/tests/modular_replay:decoders_test \
  @pngpp//:original_test @pngpp//:comparator_test \
  @nebula_core_common//:all @nebula_core_hw_interfaces//:all \
  @nebula_core_decoders//:all @nebula_core_ros//:all \
  @nebula_velodyne_common//:all @nebula_velodyne_decoders//:all \
  @nebula_velodyne_hw_interfaces//:all @nebula_velodyne//:all
```

The native command is //bazel/runtime:replay_cli, using the existing ROS CLI
bootstrap and ros2bag. For manual playback pass bag play and a materialized bag
directory. Recorded input compatibility includes twelve published topics and
all 8262 readable records. The decoder companion uses calibrated VLP16/VLS128
nodes and canonical velodyne_points outputs. Newly added verification lives
under bazel/tests/modular_replay; component build targets preserve repository
boundaries. PNG++'s [test adapter](../../../third_party/pngpp/README.md) explicitly
defines codec compatibility for its original golden vectors.

## Composed LiDAR replay

//bazel/runtime:modular_replay composes the original source-owned module launchers
with the indexed replay map, sample kit, NDT/gyro/EKF localization, CPU clustering,
tracking/prediction, rule-based planning, MPC/PID control, system diagnostics and
AD API. Its RCR launch executable takes the launch XML as its first argument.
The root-owned entry XML is bazel/runtime/modular_replay.launch.xml.
Source launcher modules expose resource indexes; the product declares the selected
implementation indexes. Keep the default planning-simulator index separate from
@autoware_launch//:launch_resources.

Keep model-resource defaults conditional on their active backend. Disabled neural
backends must not resolve their indexes. The component owns indexed defaults;
root owns concrete backend, provider and preparation policy. Preserve caller
overrides and declare the selected runtime indexes together with the launchers.

Run the affected stage gates with the ordinary GNU/Cyclone ROS profile:

```sh
bazel test --config=runtime --config=cyclonedds --config=expensive \
  --local_test_jobs=1 --test_output=errors \
  //bazel/tests/modular_replay:sensing_test \
  //bazel/tests/modular_replay:perception_test \
  //bazel/tests/autoware_multi_object_tracker:zero_clock_test \
  @autoware_multi_object_tracker//:test_autoware_multi_object_tracker
```

sensing_test checks calibrated preprocessing, concatenation, IMU, velocity and TF.
perception_test adds actual NDT poses, odometry, obstacles, occupancy and nonempty
detected/tracked/predicted objects. modular_test additionally sets a real route,
plays the whole recording, and checks trajectories, follower/gated commands,
diagnostics, late-trace freshness and clean shutdown. Run the full gate only when
its composed behavior is affected:

```sh
bazel test --config=runtime --config=cyclonedds --config=expensive \
  --test_output=errors //bazel/tests/modular_replay:modular_test
```

To separate building from a long runtime check, let Bazel generate the test's
launcher, including its declared arguments, runfiles and test setup. Batch mode
exits the builder before the generated launcher runs:

```sh
bazel --batch run --config=runtime --config=cyclonedds --config=expensive \
  --script_path=/tmp/autoware-modular-replay-gate \
  //bazel/tests/modular_replay:modular_test
RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ROS_DISTRO=lyrical \
  /tmp/autoware-modular-replay-gate
```

The generated script is a local build-tree launcher, not a deployment artifact.
The selected trace uses 0.2x playback, recorded /clock and a 1000-message read-ahead
queue. The test supplies one GNSS/heading initialization seed with lanelet road
elevation and requests the declared scenario goal. It preserves recorded vehicle
feedback. It asserts computed outputs without requesting autonomous mode or
substituting ongoing ground truth. Camera/radar inputs, neural accuracy,
closed-loop motion and throughput budgets need their own profiles.

Apply the product's Cyclone discovery capacity to subprocesses as well as Bazel
run targets. A target's run-environment metadata is not applied automatically
when another program directly starts its executable. Reuse the existing
single-host configuration and test environment; do not hide failed node loads
behind outputs from other components. Preserve simulated-clock startup at zero
and verify shutdown after the complete selected trace.

When changing process shutdown support, run //third_party/launch:shutdown_test
and the complete original @launch//... suite. The regression checks actual
interrupt-delivery grace, escalation and direct-signal behavior. Launch's timeout
warning alone does not establish how long the child received to clean up.

## Declared-rate replay load

Use //bazel/tests/modular_replay:load_test for the fixed LiDAR/CPU-algorithm
profile in [load_profile.json](../../../bazel/tests/modular_replay/load_profile.json).
It uses the same complete recording and functional checks as modular_test at
1.0x playback. Keep the clock, map, sensor kit, compiler/runtime flags and node
thread settings fixed. This is a warm-file-cache test with fresh product
processes, not a cold-start or maximum-throughput benchmark. The selected NVIDIA
host also needs nvidia-smi for resource telemetry. CPU algorithm selection does
not promise zero CUDA context allocation.

For load measurements the observer waits for the launch confirmations of the
three recorded LiDAR filters and the downstream components before starting the
bag. Each report records time to readiness and the observer's actual RMW.
Keep middleware and startup protocol consistent within each cohort.

The replay product defaults to OMP_WAIT_POLICY=PASSIVE and OMP_NUM_THREADS=1,
exposed as openmp_wait_policy and openmp_threads launch arguments. Explicit
node settings still take precedence: NDT requests four registration threads.
Passive waiting lets idle OpenMP workers sleep between recorded inputs; this
profile does not measure maximum OpenMP throughput.

The replay Cyclone profile requests an 8 MiB UDP receive buffer, including for
test peers and subprocesses. Large best-effort pointcloud bursts can otherwise
lose fragments before the callback sees a sample. The runtime OS must permit
that socket-buffer request; Cyclone fails explicitly if the minimum is
unavailable. The launcher does not modify host sysctls. Check downstream stamps
as well as observer delivery when diagnosing missing frames.

Validate the collector, then run five fresh trials sequentially:

```sh
bazel test --config=runtime --config=cyclonedds \
  //bazel/tests/modular_replay:load_metrics_test
bazel test --config=runtime --config=cyclonedds --config=expensive \
  --local_test_jobs=1 --runs_per_test=5 --runs_per_test_detects_flakes=false \
  --test_output=errors //bazel/tests/modular_replay:load_test
```

Every trial must pass. Keep budget failures and functional failures separate;
load.json marks functional completion only after the complete trace and clean
shutdown. Summarize the five reports with their median and range:

```sh
bazel run --config=runtime --config=cyclonedds --config=expensive \
  //bazel/tests/modular_replay:load_report -- \
  "$PWD"/bazel-testlogs/bazel/tests/modular_replay/load_test/run_*/test.outputs/load.json
```

For measurement without a resident builder, use the generated-launcher method
in [Composed LiDAR replay](#composed-lidar-replay), selecting load_test and a
different script path. Stop an existing idle Bazel server before the batch
invocation. Run that launcher five times sequentially. It uses the same
test.outputs directory each time, so copy the complete directory into a distinct
trial directory after every run, including failed runs. Pass those five
load.json paths to load_report. Compare only trials with the same input checksum,
profile and hardware. Retain the complete cohort; a passing subset does not
qualify a failed cohort. Record other host activity that limits interpretation.

Retain load.json, events.json, resources.json, gpu.csv and the product/player
logs. The report records the database checksum, hardware, fixed profile, raw
input delivery, NDT/cloud stamp coverage, stream rates/gaps, clock-relative
p50/p95/p99 output age, drain time and resource samples. Header age includes
sensor acquisition and synchronization. Control/planning publishers can stamp
outputs with their current clock, so this is not causal sensor-to-actuator
latency. Negative ages record asynchronous clock-delivery ordering; inspect them
instead of clamping them into a zero-latency claim. Observed frame coverage does
not attribute every internal DDS drop.

The collector reads CDR1 stamps/counts for every measured frame and checks those
fields against typed messages at first/final samples outside the timed window.
The peer samples diagnostics before and after that window; the product's own
diagnostic graph remains subscribed throughout. Product/playback CPU ticks are
sampled each second, PSS every five seconds, and global GPU telemetry each second.
CPU deltas use each process counter's actual read time; delayed sampling must
not inflate a counter interval into impossible CPU usage.
The load observer disables rclpy's unused default subscription QoS warning
callbacks to bound wait-set work. It keeps the explicit QoS policies and all
required-delivery/type checks; missing or incompatible streams still fail the
gate. Ordinary functional peers retain their default callbacks.
The observer budget includes its sampler and GPU monitoring process. Sampled
peak PSS can miss shorter memory spikes. Global GPU utilization includes desktop
and other applications; the product's terminal compute-memory snapshot is
reported separately. No neural/GPU throughput is established by this profile.

Use load_probe only for unreported measurement/profiling checks. It reports
budget violations without treating them as acceptance. Change workload or
budgets before acceptance, with an explicit reason, then rerun all five trials.
Do not infer a speedup or real-time safety guarantee from one successful run.

For collector diagnosis, load_probe accepts AUTOWARE_REPLAY_PROBE_SAMPLING=cpu
to retain process ticks and GPU telemetry while disabling PSS reads. Its default
is full. Missing PSS is recorded explicitly and cannot satisfy the memory gate.
The acceptance test always uses full sampling, regardless of this probe setting.

Profiling normally retains an additional NDT diagnostic subscription to explain
rejected scans. Set AUTOWARE_REPLAY_PROBE_DIAGNOSTICS=0 when matching the
acceptance observer's subscriptions. Otherwise the additional reader changes
the observed workload. Both probe settings are recorded in load.json.

Generate a load_probe launcher using the builder-free procedure above, then
compare fresh processes with matched diagnostics. For example:

```sh
mkdir -p /tmp/replay-probe-cpu
AUTOWARE_REPLAY_PROBE_SAMPLING=cpu AUTOWARE_REPLAY_PROBE_DIAGNOSTICS=0 \
  TEST_UNDECLARED_OUTPUTS_DIR=/tmp/replay-probe-cpu /tmp/replay-load-probe
```

Keep separate output directories for each profiling run. Retain every result;
these diagnostic variants do not replace the complete acceptance gate.

Profiling runs also write observer_profile.prof and observer_profile.txt for
standard-clock function timing and call counts. The resources report includes
profiled_read_costs for reads started inside the measurement window: counts,
total wall/thread CPU time, maximum wall time and its path. These distinguish
blocked observation from CPU work. Function profiles include waiting; use their
call counts and scoped resource counters before attributing CPU cost. Acceptance
runs disable this instrumentation and retain the complete resource sampler.
