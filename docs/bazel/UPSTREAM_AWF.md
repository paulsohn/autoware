# Findings for the Autoware Foundation

This document collects source and package findings that are useful to Autoware
independently of this Bazel experiment. Add an entry only after isolating the
behavior from the Bazel rule that exposed it.

For each finding, record:

- repository, package, and source revision;
- compiler, ROS distribution, and platform;
- minimal build or test reproducer;
- symptom, confirmed cause, and compatibility of the proposed fix;
- validation against the current Autoware build where practical;
- suggested issue, documentation change, test, or patch.

Each finding has an upstream-association task. Check it only when a linked
upstream issue or PR tracks that specific finding; related feature or transition
links alone leave it unchecked. A checked item means associated, not submitted
by us, merged, or locally adopted. State whether an unchecked item has been
searched or still needs review.

The [libc++ cleanup](PLAN.md#libcpp-cleanup) reassesses findings tied only to
that former runtime profile. Their recorded libc++ results do not imply a
failure with libstdc++. Validated reversals are separated into
[former-profile findings](#findings-limited-to-the-former-libc-profile); retain
broader portability and correctness findings in their active sections.

## Lyrical alignment

Reviewed on 2026-11-15. AWF is independently developing Lyrical support in
[autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404),
with core work tracked in
[autoware_core#1538](https://github.com/autowarefoundation/autoware_core/issues/1538).
The core tracker requires preserving Humble and Jazzy builds. Its Ubuntu
26.04/GCC work complements this experiment's Ubuntu 24.04/Clang/RCR validation;
neither environment's results substitute for the other's.

Continue compatibility work when a local target exposes a failure. Inspect
the tracker, linked issues, and relevant PRs before settling the source fix;
align semantics and compatibility guards where supported by local evidence.
Record the local commit, upstream link, reviewed date, exact overlap, and
remaining checks. Recheck open PRs before updating or submitting a patch.
An association below is not a claim that the upstream patch was applied or
that the local change has been submitted upstream.

| Local work | Upstream association, reviewed 2026-11-15 | Alignment action |
| --- | --- | --- |
| Wrapper generic pub/sub test setup, `1d0cd537` | [core#1442](https://github.com/autowarefoundation/autoware_core/pull/1442) is the merged feature introducing generic pub/sub; [core#1415](https://github.com/autowarefoundation/autoware_core/pull/1415) is the merged context-selection API. Neither is the test fix. | Offer a focused test patch against current upstream sources; search found no matching executor-test fix. See the finding below. |
| Explicit Agnocast context initialization in that test patch | Open [agnocast#1517](https://github.com/autowarefoundation/agnocast/pull/1517) introduces lazy context initialization for nodes/executors in ROS processes. | Related lifecycle work. Revisit the test's explicit initialization if that PR is adopted: its contract rejects explicit init after lazy init. Do not combine the two approaches without lifecycle tests. |
| Agnocast rclcpp override compatibility, `c9051afc` | [callback_isolated_executor#64](https://github.com/autowarefoundation/callback_isolated_executor/issues/64) discusses the same shared-pointer override API transition; it is an issue, not a merged PR. | The issue proposes a different version threshold from our rclcpp-major-32 guard. Compare actual supported headers and validate older distributions before upstreaming; no equivalent Agnocast Lyrical PR was found in the reviewed search. |
| Wrapper message-filter header/template compatibility, `ac766b72` | Draft [core#1257](https://github.com/autowarefoundation/autoware_core/pull/1257) changes the same header's fallback API surface. | Related work, not the Lyrical include/template fix. Preserve its intended API parity if reconciling the patches; no matching Lyrical subscriber fix was found. |
| Wrapper message-filter subscription QoS conversion, `b5d19a6c` | Upstream `main` still forwards the raw profile as of 2026-11-15; draft [core#1257](https://github.com/autowarefoundation/autoware_core/pull/1257) does not fix this path. | Offer a focused Lyrical compatibility patch with the existing include/template adaptation and a subscription-path regression. Reuse upstream's profile-preserving `detail::to_qos` helper. See the finding below. |
| Direct Bazel compile/shared dependency declarations | Draft [core#1540](https://github.com/autowarefoundation/autoware_core/pull/1540) replaces the removed CMake helper with explicit linking, including wrapper CMake helpers. | Same dependency-boundary concern, different build implementation. Compare exported/public dependencies when a target needs them; no CMake patch is required merely to build the Bazel target. |

The tracker also links the toolchain issue
[universe#13590](https://github.com/autowarefoundation/autoware_universe/issues/13590).
Core [PR #1539](https://github.com/autowarefoundation/autoware_core/pull/1539)
has merged the expected-header transition. These are references for targets
that later expose those dependencies, not instructions to patch unused areas
or satisfy Bazel dependencies with distribution packages.

Search scope: the tracker and its comments, the core transition issue,
repository-scoped PR searches for Lyrical, wrapper/message-filter work, and
generic executor/test fixes, plus the PRs and issue linked above. “Not found”
describes that review, not proof that no other upstream work exists.

## Findings

<a id="unused-tensorrt-major-definition"></a>

### Unused TensorRT major-version compile definitions

- [ ] Associate with a specific upstream cleanup. Reviewed 2026-12-09:
  [Autoware #5560](https://github.com/autowarefoundation/autoware/issues/5560)
  documents the historical empty-macro failure; merged
  [Universe #9762](https://github.com/autowarefoundation/autoware_universe/pull/9762)
  removes the common library's old guards. These explain the history but do not
  remove the leftover compile definition. Scoped issue/PR searches found no
  matching cleanup proposal.

In CUDA snapshot ee709ac98b4e5d6105288d7ace9062281d52dfb7 and Universe snapshot
62a5739d4d5a34f27f6aa15702c8ff59fa4d862c, source no longer reads
TENSORRT_VERSION_MAJOR. CMake still passes it as a compiler definition in
TensorRT common and several perception packages. Local blame reaches the
squashed imports; upstream history shows that #9762, merged 2025-01-10,
requires TensorRT >=8.5 and deletes the common library's pre-8 guards without
removing its CMake definition. Current
[upstream CMake](https://github.com/autowarefoundation/autoware_cuda/blob/main/autoware_tensorrt_common/CMakeLists.txt#L53-L55)
still exports it; the
[implementation](https://github.com/autowarefoundation/autoware_cuda/blob/main/autoware_tensorrt_common/src/tensorrt_common.cpp)
uses SDK-owned NV_TENSORRT_* macros for engine-version checks instead.

Reproduce the static finding by searching implementation/header files for
TENSORRT_VERSION_MAJOR, then comparing the CMake target_compile_definitions
and the selected NvInferVersion.h. Propose removing only compiler definitions
with no source readers. Preserve TensorRT discovery, version checks and library
linking. Apply SDK header macros directly if a future source-level guard is
needed; do not introduce another independent version pin.

The Bazel cleanup removes these unused definitions from five packages without
changing source or CMake. Compilation with Clang 21.1.8/libstdc++ 13.3.0,
Lyrical, x86_64 and TensorRT 10.16.1.11 reports no errors. All 25 affected
native check targets pass: 23 through bazel test and the complete YOLOX cache/
PTv3 runtime suites through standard exported launchers. The existing ARM
common/plugin gate builds all 17 targets; ARM GPU execution remains unverified.
See the [journal](JOURNAL.md#tensorrt-unused-major-definition) for scope and
execution modes. A separate upstream colcon build is not qualified, so this
remains a cleanup candidate,
not a validated CMake patch. No issue or PR is submitted.

### Vehicle-description command splits relocated paths containing spaces

- [ ] Associate with a matching AWF change. Reviewed 2026-12-04: the
  [published vehicle launcher](https://github.com/autowarefoundation/autoware_launch/blob/main/tier4_universe_launch/tier4_vehicle_launch/launch/vehicle.launch.xml)
  retains the unquoted model_file/config_dir command. Repository-scoped issue/PR
  searches for xacro space and xacro quote identify no matching association.

In autoware_launch snapshot 45bd52eb298a9700c51eef556734c6cb0e4af364,
tier4_vehicle_launch concatenates file paths into a Command substitution.
On POSIX, launch applies shlex.split; a space-containing description or calibration
path becomes extra xacro arguments and prevents robot_state_publisher startup.
Quote those two path values, preserving argument order and all other behavior.
This is a generic launch-path correction, not a Lyrical-only defect.

The standalone //bazel/tests/tier4_vehicle_launch:description_test copies actual
indexed vehicle/sensor resources into plain and space-containing directories and
executes the source XML's command with the real xacro executable. The spaced case
fails before the one-line correction, then both renders produce the expected
robot/joints. Validation uses GNU/Cyclone and pinned Lyrical launch; older ROS
releases and a separate colcon build are not qualified. See the
[experiment](JOURNAL.md#phase-9221-vehicle-xacro-paths). No issue/PR is submitted.


### Dilemma-zone plotter resource ownership and cursor sequences

- [ ] Associate with a matching AWF change. Reviewed 2026-12-01:
  [current source](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_velocity_planner/autoware_behavior_velocity_traffic_light_module/scripts/dilemma_zone_plotter.py)
  retains both autoware_launch/config/planning lookups and scalar Line2D setters.
  A repository-scoped dilemma_zone_plotter PR search finds no matching fix.

Resolve traffic-light/common YAML through its actual autoware_planning_config
index and exec_depend. After that correction, cursor events fail with
RuntimeError: y must be a sequence. Give each guide line two matching coordinates;
this preserves the plotted position and curve formulas. Actual indexed command,
YAML/formula/region/cursor/render checks pass with the complete original/plugin
module gate. These are resource/API corrections, not planner policy changes or
a uniquely Lyrical defect. See the [reproducer](JOURNAL.md#phase-9202-traffic-plotter-source).

### Crosswalk plotter uses the obsolete aggregate-launcher parameter path

- [ ] Associate with a matching AWF change. Reviewed 2026-12-01:
  [current plotter](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_velocity_planner/autoware_behavior_velocity_crosswalk_module/scripts/time_to_collision_plotter.py)
  retains autoware_launch/config/planning and its unhandled spin shutdown.
  A repository-scoped time_to_collision_plotter PR search finds no matching fix.

The actual YAML now belongs to autoware_planning_config under
config/scenario_planning. Resolve that indexed package, declare its exec_depend,
and retain the existing TTC/TTV policy. Catch normal ROS/keyboard shutdown,
destroy the node and close figures. The current Lyrical/Python 3.14 plotting gate
passes all three actual message/render/process cases plus all five originals and
both plugin profiles. This is configuration ownership/lifecycle drift, not a
Lyrical algorithm change; older ROS/colcon behavior is not qualified.
See the [source correction and reproducer](JOURNAL.md#phase-9202-crosswalk-plotter-source).

### Goal-planner plotting examples use obsolete local APIs

- [ ] Associate with a matching upstream fix. Reviewed 2026-12-01: current
  [case 1](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_path_planner/autoware_behavior_path_goal_planner_module/examples/plot_map_case1.cpp)
  and [case 2](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_path_planner/autoware_behavior_path_goal_planner_module/examples/plot_map_case2.cpp)
  retain the stale calls. Scoped plot_map_case and GoalSearcher/examples PR
  searches find no matching correction.

With BUILD_EXAMPLES enabled, the current sources fail on transformVector,
case 1's undefined vehicle_info, the old GoalSearcher constructor/search call
and the obsolete BezierPullOver boundary-checker argument. Use the current
transform_vector helper and public searcher factory, initialize vehicle info,
preserve the configured bus-stop search flag and let BezierPullOver own its
checker. This is local API drift hidden by the default-disabled example option.

Both actual native examples build and render their indexed maps and candidate
paths with the selected Python/Matplotlib providers. All three package runners
pass, including the 15 active original cases and existing plugin lifecycle check;
two pre-existing source-disabled cases remain unchanged. Both saved figures
were inspected. Colcon and older source revisions were not executed.
See the [source diagnosis and verification](JOURNAL.md#phase-9202-goal-example-source).

Scope update, 2026-12-08: those optional C++ examples are deliberately excluded
from current Bazel coverage. The prior diagnosis remains useful for upstream
users enabling BUILD_EXAMPLES; the historical rendering gate is no longer a
current target. A [future Python feature](PLAN.md#future-python-goal-planner-visualizations)
is separate from the retained planner module gate.

### Smart MPC legacy whole-model checkpoints with current PyTorch

- [ ] Associate an upstream issue or PR; a repository-scoped smart_mpc/weights_only
  search found none on 2026-11-29.

Repository/package: autoware_universe 0.53.2 snapshot
62a5739d4d5a34f27f6aa15702c8ff59fa4d862c,
autoware_smart_mpc_trajectory_follower. Verified with CPython 3.14, CPU PyTorch
2.15.0, NumPy 2.4.6, ROS Lyrical and Clang 21.1.8/libstdc++ 13.3.0 on Linux
x86_64. This is PyTorch serialization compatibility, not a ROS API change.
Local compatibility commit: 96c6bb81e.

Both original neural trainers save torch.save(self.model, ...), and the original
sample checkpoint contains a DriveNeuralNetworkWithMemory object. The runtime's
plain torch.load call now takes the restricted weights-only path and raises
UnpicklingError before native model conversion. This failure is independent of
Bazel: saving a whole torch.nn.Linear object and loading it with the current
default reproduces the format mismatch. See the
[PyTorch load contract](https://docs.pytorch.org/docs/2.15/generated/torch.load.html).

Preserve the existing trusted whole-object format by explicitly passing
weights_only=False at the runtime load call, with a trust-boundary comment.
Do not globally disable the restricted loader or silently regenerate the model.
A future state-dict format would need coordinated producer/consumer migration.
Current upstream main e7b5ec13a0a3bf9deecb089fada12b79e6cdc9e4 still uses the
plain call (checked 2026-11-29); no matching fix was adopted. The local change is
validated by loading the tracked sample checkpoint through the real controller,
converting its model to the native implementation and predicting finite outputs.
All seven package behavior cases pass; older Torch releases and colcon execution
are not qualified by that result. [Experiment](JOURNAL.md#phase-916-smart-mpc-checkpoint).


### Nearest-lanelet tests assume unspecified tie ordering

Local source test fix: `ffc328da`, separate from the Bazel definitions.

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-16: repository
  PR searches for `lanelet2_utils nearest distance`, `nn_search Lyrical` and
  `find_nearest tie` found no matching test fix. Actual
  [core#839](https://github.com/autowarefoundation/autoware_core/pull/839)
  introduces the nearest-search API and hardcoded-ID tests; it is related
  feature history, not a fix. Current main still has those assertions, test
  blob `b67ceb31dbccb7334d85bbf93b0b5d4c8c6e57a2`, implementation blob
  `58bed08550cbe9eeed6d9c52a5b0bf5b5f41e508`.
- Scope: autoware_core/common/autoware_lanelet2_utils/test/nn_search.cpp.
  Reproduce with the full utility command in the Phase 5.2.4 JOURNAL entry,
  Ubuntu 24.04, LLVM 21.1.8/libc++, C++23, Lanelet2 1.2.1-8.rcr.2 and the current
  local extension 1.3.0. Four ID assertions fail while all other cases pass.
- Confirmed diagnosis using temporary distance logging (removed from final
  code): fixture 001 P1 reference 2267 returns 2262; P2 reference 2262 returns 2281;
  fixture 002 P0 reference 2270 returns 2305; P2 reference 2268 returns 2282. Every
  returned/reference pair has distance 0: both polygons contain the query point.
  The production nth_element/sort compares only distance and specifies no
  tie-break by lanelet ID. Those results satisfy the current API.
- Fix the nine nearest-search fixture assertions to retain count 1 and verify
  both reported score and actual returned-polygon distance against the known
  reference lanelet. Positive-distance cases also retain exact distance checks.
  Do not introduce a production ID tie-breaker merely to match one STL's order.
  All 173 existing cases across all eleven suites then pass with no skips;
  production code is unchanged. This is portable test behavior, not a new
  Lyrical algorithm or an older-ROS compatibility claim. No upstream submission
  was made by this experiment.


### Ground filtering needs portable float constants and subscription QoS

Local source fix: `fd3c132e`, separate from the Bazel build definitions.

- [ ] Associate with matching upstream fixes. Reviewed 2026-11-16: searches for
  `ground_filter M_PI`, `ground_filter lyrical` and `ground_filter QoS` find no
  matching PR. Current main still has both paths: grid.hpp blob
  `8157550bf4ce838c677cc9fa93fcaefab746ac81` and ground_filter_node.cpp blob
  `ed442301962611e0d02c0423319f1fb8dfd1f243`. The Lyrical trackers are related,
  not specific associations for these two findings.
- Scope: autoware_core/perception/autoware_ground_filter, Ubuntu 24.04 with
  LLVM 21.1.8/C++23, glibc 2.34 ABI toolchain, Lyrical RCR/Cyclone DDS. Run the
  module command in the Phase 5.2.3 JOURNAL entry to reproduce.
- First compile failure: nonportable `M_PIf`, `M_PI_2f` and `M_PI_4f` macros
  are undeclared in grid.hpp. Derive float pi/half-pi/quarter-pi constants from
  existing autoware_utils_math::pi and replace those uses. Preserve the float
  precision and original arithmetic; no global compiler macro or C++20-only
  constant is needed. This keeps the source language requirement compatible
  with the existing C++17 project convention.
- Next compile failure: both indexed input message-filter subscribers pass
  rmw_qos_profile_t, but the current Subscriber API accepts rclcpp::QoS. For
  rclcpp major >=32 pass the SensorDataQoS object with the same queue depth;
  preserve the legacy profile on the older branch. This follows the wrapper's
  existing local compatibility boundary without making this component depend
  on that wrapper. The old branch remains unverified on older distributions.
- Verification: all 24 existing cases pass with no skips, including both exact
  and approximate indexed synchronization, grid/radial algorithms, and sanity
  rejection. No colcon, Humble/Jazzy or Ubuntu 26.04/GCC result is claimed.
  No upstream issue/PR has been submitted by this experiment.


### Test-helper relay test must shut down its ROS context

Local source fix: `5086091b`, separate from the Bazel module definitions.

- [ ] Associate with a matching upstream issue or PR. Reviewed 2026-11-16:
  repository-scoped search for `autoware_test_utils shutdown` finds
  [core#1181](https://github.com/autowarefoundation/autoware_core/pull/1181),
  but its actual fixture patch changes autoware_planning_test_manager, not
  this relay test. Related lifecycle work is not this specific fix.
- Current main's test_autoware_test_manager.cpp blob
  `9e0e00d199f6716d6c01afafc399e2cf4ace9718` still initializes ROS without
  shutdown. Scope: autoware_core/testing/autoware_test_utils, relay test only.
- Reproducer: the complete module command in the Phase 5.2.3 JOURNAL entry
  on Ubuntu 24.04, LLVM 21.1.8/C++23 and Lyrical RCR/Cyclone DDS. All 21
  assertions pass, then the process exits with SIGSEGV. GDB shows
  `DefaultContext` destruction -> `Context::shutdown` ->
  `rcl_logging_external_shutdown` -> spdlog logger registry access during
  static destruction. The relay test is the only suite member that calls init.
- Fix: give that test a GTest fixture with SetUp init and TearDown shutdown.
  This also handles assertion/exception exits instead of leaving the context
  initialized. After the change the complete 21-case suite passes and exits
  normally. No production helper API or logging-library patch is needed.
  The upstream planning fixture uses the same ownership pattern; its graph
  discovery changes are unrelated and are not applied here.
- This demonstrates an exit-order failure in the pinned environment, not proof
  of failure on every ROS distribution/link layout. No colcon or older-ROS
  validation and no upstream submission are claimed.

### Downsampling uses the native expected header

- [x] Associated with merged [core#1539](https://github.com/autowarefoundation/autoware_core/pull/1539).
  Reviewed its actual patch and current main on 2026-11-16. Main's downsampling
  header blob is `2b087d9c20ae47cb25c293eda1314adf26eefa3b` and already
  includes `tl/expected.hpp`; this is an existing upstream fix, not a new
  submission opportunity.
- Local source fix: `92256b96`, kept separate from Bazel build definitions.
- Package: `autoware_core/sensing/autoware_downsample_filters`. The source
  snapshot includes `tl_expected/expected.hpp`, but RCR's native tl_expected
  provider exports `tl/expected.hpp`. On Ubuntu 24.04 with pinned LLVM 21.1.8,
  C++23 and Lyrical RCR, the full module build fails with that legacy header
  not found before executing any tests.
- Change the include to `tl/expected.hpp` and replace the manifest's ROS
  `tl_expected` dependency with `libexpected-dev`, matching that package's
  upstream transition. Bazel supplies the native library through
  `@rosdistro//cc:tl_expected`; the manifest change does not authorize a host
  apt dependency for Bazel.
- Reproducer/verification: run the downsampling module command in the Phase
  5.2.3 JOURNAL entry. After the header change, all twelve existing tests pass
  without skips. The PR also changes three string-literal error returns to
  `tl::make_unexpected`; the pinned C++23 toolchain compiles and tests the
  original returns, so that extra change is not needed by this target. Other
  packages touched by the PR are outside this package's fix. No colcon,
  Humble/Jazzy or Ubuntu 26.04/GCC validation is claimed.


### Lyrical message-filter subscriptions need explicit QoS conversion

- [ ] Associate this finding with a matching upstream issue or PR. Reviewed
  2026-11-15: no matching fix found in repository-scoped PR searches for
  `Lyrical message_filters`, `Lyrical subscriber`, `message_filters QoS`, and
  `message_filters subscribe`. The Lyrical trackers are related, not a specific
  association for this finding. No issue or PR was submitted by this experiment.
- Repository/package: `autoware_core`, `autoware_agnocast_wrapper`,
  `include/autoware/agnocast_wrapper/message_filters.hpp`.
- Local source fix and regression: `b5d19a6c`; the prerequisite include/template
  adaptation is `ac766b72`. The source fix is kept separate from Bazel rules.
- Current upstream status: inspected
  [main's subscription forwarding](https://github.com/autowarefoundation/autoware_core/blob/main/common/autoware_agnocast_wrapper/include/autoware/agnocast_wrapper/message_filters.hpp#L77)
  on 2026-11-15. File blob SHA:
  `a1dcb4bcd039c4a4094e8c80149cdbe861300cb3`. It still passes `qos` directly
  and uses the pre-Lyrical two-parameter Subscriber template. This finding is
  not already fixed on the inspected default branch.
- Related PR: inspected draft [core#1257](https://github.com/autowarefoundation/autoware_core/pull/1257),
  head `7e008dfec3a290bbe251fd04566a2de5f00e1bc9`. Its actual patch curates the
  non-Agnocast-build API; it does not change the enabled-build subscription path
  or add Lyrical QoS conversion. Preserve its API intent without treating it
  as this fix. [core#1538](https://github.com/autowarefoundation/autoware_core/issues/1538)
  and [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
  remain the overall Lyrical transition trackers.
- Reproducer: after the include/template compatibility fix `ac766b72`, instantiate
  the public method rather than only default-constructing its class:

  ```cpp
  using Subscriber = autoware::agnocast_wrapper::message_filters::Subscriber<
    geometry_msgs::msg::PoseStamped>;
  void reproduce(autoware::agnocast_wrapper::Node * node) {
    Subscriber subscriber;
    subscriber.subscribe(node, "/example", rmw_qos_profile_sensor_data);
  }
  ```

- Confirmed symptom on Ubuntu 24.04/LLVM 21.1.8/Lyrical rclcpp 32: compile error
  at the forwarding call, with no conversion from `rmw_qos_profile_t` to
  `const rclcpp::QoS &`. The existing test only default-constructed the class,
  leaving the template method body uninstantiated. A default-construction test
  passing does not establish that the public subscription path compiles.
- Fix: on rclcpp 32+, forward `detail::to_qos(qos)` to the ROS subscriber.
  The helper already exists in upstream
  [node.hpp](https://github.com/autowarefoundation/autoware_core/blob/main/common/autoware_agnocast_wrapper/include/autoware/agnocast_wrapper/node.hpp#L55)
  (inspected blob `42183b25f3644034637b11f94b61334f923dc7d3`). It preserves
  the profile's history/depth instead of normalizing them through
  QoSInitialization::from_rmw. Retain the original pre-32 call and leave
  Agnocast's raw-profile call unchanged. This is wrapper API compatibility,
  not an Agnocast transport modification.
- Regression: `SubscriberForwardsRmwQosOnConstructionAndResubscription` creates
  real subscriptions through the constructor and subscribe method, checks
  topic/history/depth/reliability/durability, changes depth and topic, and
  verifies unsubscribe releases the endpoint. The enabled run uses the real
  heap hook and kernel module. Both backend selections pass the complete
  37-case wrapper suite without skips on Cyclone DDS.
- Validation commands:

  ```bash
  env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
    bazel test --config=no-agnocast --nocache_test_results \
    @autoware_agnocast_wrapper//...
  env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
    bazel test --strategy=TestRunner=local \
    --run_under=//bazel/agnocast:with_heaphook --nocache_test_results \
    @autoware_agnocast_wrapper//...
  ```

- Before submission: validate the ordinary CMake/colcon build, older supported
  distributions, and AWF's Ubuntu 26.04/GCC toolchain. The pre-32 call is
  preserved but not tested here. Our runtime fallback is not a separate build
  with USE_AGNOCAST_ENABLED absent. Combine with the include/template fixes
  when proposing a complete upstream Lyrical wrapper compatibility change.

### Wrapper generic pub/sub tests need backend-aware executor setup

- [ ] Associate this finding with a matching upstream issue or PR. Reviewed
  2026-11-15: no matching repair found; related PRs are listed below.

- Repository/package/source: `autoware_core`, `autoware_agnocast_wrapper`,
  imported snapshot `384bcd47e6d2fd21e5954a915153aa5303b34a53` with the local
  Lyrical compatibility changes. Source-only patch: `1d0cd537` (changes
  `test/main.cpp` and `test/cases/generic_pubsub.cpp`).
- Environment: Ubuntu 24.04 x86-64, Clang 21.1.8, Lyrical RCR
  `lyrical.2026-10-05.rcr.3`, Agnocast 2.4.1 heap hook, and the execution host's
  existing Agnocast kernel device. The setup defect follows executor/context
  APIs; it is not specific to Bazel or established as a Lyrical-only defect.
- Reproducer: compile the existing wrapper C++ suite with
  `USE_AGNOCAST_ENABLED`, run with `ENABLE_AGNOCAST=1`, preload the real
  `libagnocast_heaphook.so`, and provide a compatible kernel module. At parent
  commit `a2714788`, the complete suite has four generic pub/sub failures.
  Omitting preload instead skips 35 cases and masks the defect.
- Symptoms/causes: Method 1's two message round trips time out because the
  tests spin RCLCPP rather than Agnocast callbacks. Method 2's two round trips
  throw by requesting `get_rclcpp_node()` from an Agnocast-owned node. An
  Agnocast-only executor also needs its context/signal handler initialized.
- Proposed patch: select `SingleThreadedAgnocastExecutor` for Method 1 and
  `AgnocastOnlySingleThreadedExecutor` for Method 2 when enabled; use RCLCPP in
  fallback. Pass the common node-base interface, run the selected `spin()` on
  a worker, then cancel and join before teardown. Initialize and shut down
  both contexts for this mixed test binary. Keep all payload assertions and
  test cases unchanged. No production behavior changes are needed.
- Upstream association: merged [core#1442](https://github.com/autowarefoundation/autoware_core/pull/1442)
  provides feature context and merged [core#1415](https://github.com/autowarefoundation/autoware_core/pull/1415)
  explains context selection. Open [agnocast#1517](https://github.com/autowarefoundation/agnocast/pull/1517)
  changes future context ownership; reassess explicit initialization against
  its final implementation. No matching executor-test repair was found in the
  searches above. No upstream submission has been made by this experiment.
- Reproduction commands, from an unsourced caller environment:

  ```bash
  env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
    bazel test --strategy=TestRunner=local \
    --run_under=//bazel/agnocast:with_heaphook \
    --test_env=ENABLE_AGNOCAST=1 --nocache_test_results \
    @autoware_agnocast_wrapper//...
  env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
    bazel test --config=no-agnocast --nocache_test_results \
    @autoware_agnocast_wrapper//...
  ```

  Repeat both commands with `--config=fastdds`. All four configurations passed
  the complete 36-case C++ suite with zero skips after the fix. Kernel tests
  use host PIDs because sandbox PID reuse collides with Agnocast's PID-named
  shared-memory objects; that runner setting is local validation plumbing,
  separate from the source-only patch.
- Before upstream submission: rerun the ordinary CMake/colcon wrapper suite
  against current AWF sources and supported Agnocast versions, including
  enabled/disabled builds on Humble and Jazzy as well as Lyrical. Those builds
  have not been validated here. Reconcile any merged context-lifecycle changes
  first. The Python launch suite was outside this C++ runtime gate.

### `autoware_node` omits its public RCUtils dependency

- [ ] Associate this finding with a matching upstream issue or PR. Targeted
  upstream review is pending.

- Repository/package/revision: `autoware_core`, `autoware_node`, source at
  repository revision `a1dd4c5d`.
- Environment: Lyrical RCR, hermetic Clang 21.1.8, x86-64 Linux.
- Reproducer: compare `package.xml` with
  `include/autoware/node/visibility_control.hpp`, then compile the library with
  direct dependencies as exercised by `bazel test @autoware_node//...`.
- Symptom: the public visibility header directly includes
  `rcutils/visibility_control_macros.h`, but the manifest declares only
  `rclcpp`. The Bazel library needs the RCUtils compile provider directly;
  RCLCPP's transitive dependency can otherwise hide the omission.
- Suggested fix: add `rcutils` as a `<depend>` entry in `package.xml`. This
  corrects metadata for a type already present in the public header. Validate
  with the normal colcon package build and dependency lints before proposing
  the change upstream.

### `autoware_utils_geometry` omits public message dependencies

- [ ] Associate this finding with a matching upstream issue or PR. Targeted
  upstream review is pending.

- Repository/package/revision: `autoware_utils`,
  `autoware_utils_geometry`, source at repository revision `7922787a`.
- Environment: Lyrical RCR, hermetic Clang 21.1.8, x86-64 Linux.
- Reproducer: compare `package.xml` with the output of `rg '^#include'` over
  `src/core/autoware_utils/autoware_utils_geometry/include`. Then compile the
  package with direct-dependency checking, as exercised by
  `bazel test @autoware_utils_geometry//...`.
- Symptom: public headers directly include `geometry_msgs`,
  `autoware_perception_msgs`, and `autoware_planning_msgs`, but the manifest
  declares none of those packages. The Bazel library needs all three as direct
  dependencies; an underlay can otherwise hide the omission from CMake.
- Suggested fix: add the three packages as `<depend>` entries in `package.xml`.
  The message types are already part of the public API, so this changes package
  metadata rather than source compatibility. Validate with the normal colcon
  package build and dependency lints before proposing the patch upstream.

### GCC-only warning pragma is active under Clang

- [ ] Associate this finding with a matching upstream issue or PR. Targeted
  upstream review is pending.

- Repository/package/revision: `autoware_utils`,
  `autoware_utils_geometry`, source at repository revision `7922787a`.
- Environment: Lyrical RCR, hermetic Clang 21.1.8, x86-64 Linux.
- Reproducer: run `bazel test @autoware_utils_geometry//...` and inspect the
  compilation of any source including `boost_geometry.hpp`.
- Symptom: Clang reports `unknown warning group '-Wmaybe-uninitialized'` at the
  header's diagnostic pragma.
- Cause: Clang defines `__GNUC__` for compatibility, so the existing
  `#ifdef __GNUC__` guard also enables a GCC-only warning name under Clang.
- Suggested fix: guard both diagnostic push/pop blocks with
  `#if defined(__GNUC__) && !defined(__clang__)`. This preserves the intended
  suppression for GCC while avoiding an unknown pragma under Clang. Validate
  with both compilers and the normal package tests before proposing the patch.

### Agnocast discovery warning paths and ioctl header self-sufficiency

Local fix: `9b277d8a`.

- [ ] Associate the logger API correction with a matching upstream PR.
- [ ] Associate the missing `<cerrno>` includes with a matching upstream PR.

Verified 2026-11-15 with Lyrical RCR rclpy 10.0.11, Clang 21.1.8/libc++,
Ubuntu 24.04 x86_64. These are source compatibility findings exposed during
Phase 4.2; they do not change bridge selection or delivery semantics.

The complete discovery-agent suite initially collected 147 cases and failed
`test_dispatch_service_reports_a_failure_through_a_real_logger` with
`AttributeError: 'RcutilsLogger' object has no attribute 'warn'`. The real
rclpy logger exposes `warning()`. Use that method in agent.py,
bridge_decider.py and type_registry.py, and update the existing mock
expectations. All 147 cases then pass. The same method also works with the
registry's standard Python logger; no compatibility shim is necessary.

Upstream main's
[bridge_decider.py](https://github.com/autowarefoundation/agnocast/blob/main/src/ros2agnocast_discovery_agent/ros2agnocast_discovery_agent/bridge_decider.py),
blob `8f6d4d81c833a42d84c98724158b4f933e993bf1`, still uses `warn()` in its
escalation and both dispatch-failure paths. Merged
[PR #1574](https://github.com/autowarefoundation/agnocast/pull/1574) fixes
rclpy-incompatible positional formatting arguments, but retains `warn()`:
related work, not a matching fix. Searches for Lyrical, warning/logger and
warn/discovery PRs did not find a matching API correction.

The ioctl wrapper separately fails compilation on undeclared `errno` and
`ENOENT`. Its node_info.cpp, topic_info.cpp and topic_list.cpp use them without
including `<cerrno>`; add the direct include in those translation units.
Other wrapper sources already include it. Upstream main's
[node_info.cpp](https://github.com/autowarefoundation/agnocast/blob/main/src/agnocast_ioctl_wrapper/src/node_info.cpp)
blob `bd80a485cf745c8db8926f8f09e334710a68af8b` and
[topic_info.cpp](https://github.com/autowarefoundation/agnocast/blob/main/src/agnocast_ioctl_wrapper/src/topic_info.cpp)
blob `556f9188931f0363dbd0d14d0e56f45a4f4defce` retain the omission. Searching
cerrno PRs found unrelated configurator/graph changes, not this include repair.

Reproduce with the Phase 4.2 module definitions and clean environment commands
in JOURNAL.md: `bazel test @ros2agnocast_discovery_agent//:tests
@agnocast_ioctl_wrapper//... --test_output=errors`. All ioctl targets build
and all agent cases pass after the fixes. The runtime gate also passes 11
cases, including actual automatic agent startup and a typed gossip endpoint.
No Humble/Jazzy, GCC, CMake/colcon, or Fast DDS validation was performed for
these corrections. AWF's broader Lyrical trackers remain
[autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404) and
[autoware_core#1538](https://github.com/autowarefoundation/autoware_core/issues/1538);
neither tracker is test evidence for these packages.

### CIE configurator adds nodes from different contexts to one executor

Local fix: `8c1c2afc`.

- [ ] Associate this Lyrical compatibility fix with a matching upstream PR.

Verified 2026-11-16: the existing multi-domain CIE launch test fails on pinned
rclcpp 32.0.3 with `add_node() called with a node with a different context from
this executor`. The prerun process exits 1 before collecting domain 0/1
announcements. Single-domain launches pass, so they do not cover this path.
`AnnouncementSources` correctly creates a context for each extra ROS domain;
both configurator entry points incorrectly add all those nodes to the default
context's executor. Pinned rclcpp's Executor::add_node explicitly rejects this.

Use one shared `spin_domain_nodes` helper from the normal configurator,
deprecated prerun CLI path, and standalone prerun entry point. Each extra
context gets its own executor. Drive their spin_some calls serially on one
thread, with a 1 ms idle interval, because callbacks and reapply handlers share
state under a single-executor assumption. Single-domain execution retains the
ordinary blocking spin. Creating parallel executor threads would require a
separate concurrency review; that is unnecessary for this configuration tool.

The complete configurator C++/Rust suite passes (137 C++ cases plus seven Rust
cases), and all seven existing functional launch scenarios pass 38 cases with
no skips. These include receiving announcements in both domains and applying,
reapplying, restarting and resolving wildcard/precedence configurations.
Reproduce with the Phase 4.3–4.4 Cyclone DDS commands in JOURNAL.md.

Upstream main's
[prerun_node_main.cpp](https://github.com/autowarefoundation/agnocast/blob/main/src/agnocast_cie_thread_configurator/src/prerun_node_main.cpp),
blob `37564990adcaeeeeab85fe64455e53736d4b3967`, still uses a single executor
for every domain node. Its newer init/shutdown exception handling is separate
from this defect. Searches for Lyrical and context/configurator PRs found
related scheduling, domain-ID parsing and capability work, but no matching
executor-context repair. Existing AWF Lyrical trackers are related context,
not evidence that this path has been fixed or tested upstream. GCC,
Humble/Jazzy, CMake/colcon and Fast DDS were not checked for this patch.

### Heap-hook version lookup misses ament overlays without preload

Local fix: `54410051`.

- [ ] Associate the overlay-prefix repair with a matching upstream PR.

Verified 2026-11-16: the built CLI reports kernel, library and CLI version
2.4.1, but reports the heap hook unavailable even though the selected ament
prefix contains lib/libagnocast_heaphook.so. With LD_PRELOAD unset, the command
only searches /opt/ros/$ROS_DISTRO/lib. That misses ordinary development
prefixes as well as Bazel's composed runtime.

Reuse the existing `_get_lib_path` helper to look under the selected
agnocastlib package prefix before the existing system-install fallback.
Preserve LD_PRELOAD priority and the warning that an inspected library is not
preloaded. No global allocator injection or Bazel-specific path is needed.
The actual command then reports 2.4.1 for all four components. Two regressions
cover overlay lookup and preload priority with a fake CDLL, while the complete
CLI suite passes all 95 cases. The product CLI behavior test also reaches and
passes these version assertions against the actual shared libraries.

Upstream main's
[agnocast_version.py](https://github.com/autowarefoundation/agnocast/blob/main/src/ros2agnocast/ros2agnocast/verb/agnocast_version.py),
blob `3b7e0bbdd242233a8dfe7d69c98011c93ba8a32c`, retains the /opt/ros-only
fallback. [PR #1224](https://github.com/autowarefoundation/agnocast/pull/1224)
introduced the version command; it is related history, not this prefix repair.
Searches for version/ament and heaphook/LD_PRELOAD did not identify a matching
fix. This is install-layout portability, not a newly introduced Lyrical API
change. Older distributions and CMake/colcon execution were not checked.


### Bridge-manager handoff retains the old abstract socket during DDS teardown

Local correction: `26f1d0ae`.

- [x] Associate the observed failure with [issue #1501](https://github.com/autowarefoundation/agnocast/issues/1501).
- [x] Align the source correction with [draft PR #1519](https://github.com/autowarefoundation/agnocast/pull/1519).

Observed 2026-11-16 in the complete nine-arrangement Fast DDS service suite:
a replacement BridgeManager reports `bridge UDS bind() failed: Address already
in use`; the synchronous Agnocast-client/ROS-server arrangement then times out
with no requests delivered. The kernel clears its manager role before the old
manager releases its abstract socket. DDS teardown makes that window visible.
This is a runtime lifecycle race, not a newly introduced Lyrical API change.

PR #1519 at head `be1c2b1dae9a2d5105026871f874ddb84d2305aa` is a matching
fix, reviewed as an open draft, not merged. Apply its four-file scope: close
the listener after the main event loop stops and before worker/DDS teardown;
retry only EADDRINUSE with a bounded 50 × 100 ms default budget; retain other
error paths and a zero-retry duplicate-bind test. Its new unit case holds and
releases an address to exercise the retry. No scenario is skipped or given
weaker assertions. The full Fast DDS library suite reports 673 cases: 668 pass
and five retain existing unsupported-behavior skips. The new retry test passes;
the previously failing service target passes all nine arrangements and 45
cases with its source unchanged. Product bridge and CLI behavior also pass.
The complete Cyclone 39-target regression and enabled-wrapper suite pass.
All ten Cyclone product behavior targets and both full Fast DDS matrices also
pass against the correction. JOURNAL.md records exact commands and scope.
The upstream PR remains a draft; local test evidence does not imply merger.

Inspected main still has the original single bind and late close:
[UDS helper](https://github.com/autowarefoundation/agnocast/blob/main/src/agnocastlib/include/agnocast/bridge/agnocast_bridge_uds.hpp)
blob `88c136e59eb933dd896f98b33369fe7e3ba30404`, and
[manager](https://github.com/autowarefoundation/agnocast/blob/main/src/agnocastlib/src/bridge/agnocast_bridge_manager.cpp)
blob `899689b7b08b0091aa18c148dea3c96ad2cbb5cb`.
[PR #1507](https://github.com/autowarefoundation/agnocast/pull/1507) is related:
its eventfd wakeup is already present locally, but does not release the listener
before slow teardown. Upstream PR test claims are not local validation.

## EKF launch test waits for discovery and first output

Local source correction: `5515a02e`.

Checked 2026-11-16. This is middleware/test readiness, not a Lyrical API fix.

- [x] Reproduce the original launch test failure with Cyclone DDS plus Agnocast:
  activation succeeds but `test_node_link` sees no odometry after a one-shot
  initial pose and a 200 ms observation window; process shutdown succeeds.
- [x] Preserve both assertions and verify the corrected test with RCLCPP and
  Agnocast. Subscribe to odometry first, wait for both topic endpoints before
  publishing the volatile initial pose, and use monotonic ten-second maximum
  deadlines that finish when ready. Observed tests complete in 1.4 and 3.3
  seconds, not ten-second sleeps. All 49 existing C++ cases also pass.
- [x] Inspect the current upstream
  [launch test](https://github.com/autowarefoundation/autoware_core/blob/main/localization/autoware_ekf_localizer/test/utils/test_ekf_localizer_launch.py),
  blob `1db0863636b041e18c653c3e049eeb4fa042ff89`: it still publishes before
  endpoint matching and waits only 0.2 seconds. The local pre-fix blob matches.
- [ ] Associate a matching upstream fix: none found in searches for the launch
  test, EKF discovery and EKF/Agnocast. Related
  [PR #1190](https://github.com/autowarefoundation/autoware_core/pull/1190)
  applies the Agnocast node wrapper and conditionally omits launch tests when
  enabled; its actual patch does not synchronize this launch scenario.
  [Core Lyrical tracker #1538](https://github.com/autowarefoundation/autoware_core/issues/1538)
  and [Autoware tracker #7404](https://github.com/autowarefoundation/autoware/issues/7404)
  track build/transition work, not a matching readiness correction.
- [ ] Submit/associate an upstream PR after review; none is opened by this task.

Scope: only test synchronization in test_ekf_localizer_launch.py; no production
node, timeout in its launch system, middleware setting or test assertion is
removed. The timeout bounds discovery/output failure rather than asserting
real-time latency. Local evidence uses Ubuntu 24.04/Clang/RCR Lyrical; it does
not establish Humble/Jazzy, GCC/Ubuntu 26.04 or hardware behavior. JOURNAL.md
contains the exact two launch commands and full-module gate.

## Trajectory headers and floating-point checks with Lyrical/LLVM

Local source correction: `a6a8f7ae`.

Verified 2026-11-17 on Ubuntu 24.04 x86_64, Bazel 9.3.2, LLVM/libc++ 21.1.8
and RCR Lyrical. The complete trajectory gate builds all 19 original examples
and passes all 293 original cases with plotting enabled; route-handler's 158
active cases also pass. Exact commands and setup are in the Phase 5.2.5 journal.

- [x] Match the trajectory subset of merged
  [core#1539](https://github.com/autowarefoundation/autoware_core/pull/1539),
  merged 2026-11-13 as 0b817ca557ea7839d3f352c7b24b32ac0d55d829.
  Compared the actual patch: four installed headers switch from
  tl_expected/expected.hpp to tl/expected.hpp and package.xml switches to
  libexpected-dev. The former include fails with the current Bazel provider;
  use the existing pinned tl-expected 1.3.1 through rosdistro, without installing
  an apt package. Other packages changed by that PR are outside this task.
- [ ] Associate the TF header correction with a matching upstream PR. Searches
  found no matching trajectory correction. Upstream main still has the doubled
  tf2_geometry_msgs include in pose.cpp (blob
  030020859c7ef8e3bd4bfdde50d87fde15e3d994) and removed .h TF includes in
  add_offset.hpp (blob 448d851def01538b07a6edba347d304f621e43a5).
  Use tf2_geometry_msgs/tf2_geometry_msgs.hpp in pose.cpp and the .hpp forms of
  Quaternion, Vector3 and utils in add_offset.hpp and its existing test.
  Each old spelling produces a missing-header error with the selected Lyrical
  providers. This changes include spelling only; PR #1539 does not cover it.
- [ ] Associate the lateral-distance test correction with an upstream PR.
  Upstream main still uses EXPECT_EQ(result, check_distance), blob
  7a11adb1e4cecd065713e1d31b2e667859e90475; a search for the named test found
  no PR. ParabolicTrajectoryNotNearest compares a cross-product distance with
  an independently projected Euclidean distance: 0.15676701343069127 versus
  0.15676701343069119, three ULPs apart. EXPECT_DOUBLE_EQ uses GTest's four-ULP
  comparison rather than requiring identical rounding. No production formula,
  expected geometric result or test group is removed.

The related Lyrical trackers are
[autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404) and
[core#1538](https://github.com/autowarefoundation/autoware_core/issues/1538).
Their Ubuntu 26.04/GCC work is not local test evidence. The implementation also
uses deleted default constructors on aggregates in reference_path.cpp, valid
under its upstream C++17 contract but not under the workspace's C++23 default.
A package-local C++17 compilation setting resolves that issue without a source
patch. Humble/Jazzy, GCC and colcon/ament/CMake were not run locally.


## Planning-factor test must dispatch the selected backend

Local source correction: `2c3383fd`.

- [ ] Associate with a matching upstream PR. Checked 2026-11-17: no matching
  planning-factor executor PR was found. Main test_planning_factor_interface.cpp
  (blob 578b369eefb5ea0f3441289d30c43f1d793c132c) spins a wrapper Node through
  rclcpp::spin_some, regardless of the runtime backend.

With ENABLE_AGNOCAST=1, a built/preloaded heap hook and matching 2.4.1 kernel
module/device, six cases pass but PublishStampsAndForwardsFactors times out
without receiving its message. RCLCPP spin_some does not dispatch Agnocast's
callback queue. Select SingleThreadedAgnocastExecutor when use_agnocast() is true,
otherwise the ordinary RCLCPP executor. Run spin asynchronously, use an atomic
receive flag, cancel/join before assertions and endpoint destruction, and
propagate executor exceptions through the future. Keep the five-second receive
deadline and every payload assertion. Conditional compilation retains builds
without USE_AGNOCAST_ENABLED.

All seven original cases pass in both RCLCPP and enabled Agnocast configurations
after the correction. A heap hook declaration/launch is a separate runtime
prerequisite, not the fix for callback dispatch. No production behavior, timeout,
assertion or test group is removed. See the planning-factor journal for exact
commands; this is an executor-test correction rather than a Lyrical-only fix.

## Path-generator endpoint comparison after quaternion interpolation

Local source correction: `d9ae1378`.

- [ ] Associate with a matching upstream PR. Checked 2026-11-17: a search for
  connectPathToGoal found no PR; main test_goal_connection.cpp, blob
  731452d4d5b65044da6435bc09d536f469911cb8, still compares the whole interpolated
  starting point with the raw fixture using ASSERT_EQ.

Observed: UtilsTest.connectPathToGoal fails exact orientation equality after
repeated trajectory interpolation. Position and other fields match; the largest
quaternion-component difference is about 3.09e-13 (z:
-0.9705764902527797 versus -0.9705764902524712). Compare the four orientation
components with a 1e-12 absolute tolerance, then compare every remaining field
exactly. Keep the original goal-position/orientation assertions and all test
cases. No production interpolation or fixture changes are required.
All 38 original path-generator cases and the executable's generated-parameter/
readiness check pass with this correction on the same LLVM/Lyrical platform.
The package journal records the complete gate; this does not establish other
compiler/platform behavior.

## Mission-planner arrival test uses a removed TF header

Local source correction: `b806740a`.

- [ ] Associate with a matching upstream PR. Checked 2026-11-17: no matching
  arrival-checker/TF PR was found, and upstream main test_arrival_checker.cpp
  (blob 5fbf1d51f3fb914dab73550f598f43a83cb7c0e0) still includes
  tf2/LinearMath/Quaternion.h. Use Quaternion.hpp, as supplied by the selected
  Lyrical TF package. This is the same header-removal category as the trajectory
  finding above, not part of expected-header PR #1539.

Observed: the arrival test cannot compile with the old spelling. The one-line
correction preserves every assertion. All 40 original mission-planner cases
then pass across plugin geometry, arrival checks, reroute safety and node API
transactions; both actual executables pass their root behavior checks. The
module journal contains exact commands. Verified on Ubuntu 24.04, LLVM/libc++
21.1.8 and RCR Lyrical; upstream GCC/CMake and Humble/Jazzy were not run.

## Velocity-smoother tests: Lyrical TF headers and empty-input fixture

Local source correction: `b1c0b446`.

- [ ] Associate the two TF header corrections with a matching upstream PR.
  Checked 2026-11-17: no matching velocity_smoother/Quaternion.hpp PR found.
  Upstream main still uses Quaternion.h in
  [test_resample.cpp](https://github.com/autowarefoundation/autoware_core/blob/main/planning/autoware_velocity_smoother/test/test_resample.cpp)
  (blob 0e066d206aa1f3b30c178fa8158d8736a60eb3d7) and
  [test_pseudo_jerk_smoothers.cpp](https://github.com/autowarefoundation/autoware_core/blob/main/planning/autoware_velocity_smoother/test/test_pseudo_jerk_smoothers.cpp)
  (42b267ea35a01a1b0fd9cbc03bda8e0ee2d61996). The selected Lyrical TF provider
  removes that spelling; use Quaternion.hpp without changing assertions. This
  matches the removed-header category above, rather than an OSQP API migration.
- [ ] Associate the empty-input fixture correction with a matching upstream PR.
  Checked 2026-11-17: no EmptyTrajectoryCase PR found. Main
  [test_stop_velocity_calculation.cpp](https://github.com/autowarefoundation/autoware_core/blob/main/planning/autoware_velocity_smoother/test/test_stop_velocity_calculation.cpp)
  (blob 12d1d65676eb3e48d11dde7710e3be92bf5ff890) still pushes one point into its
  supposedly empty trajectory. The current builder legitimately accepts that
  singleton, so the assertion fails. Remove that push to test empty input as
  named; keep the rejection assertion. This is a fixture bug, not Lyrical-only
  compatibility. The file exists upstream but is omitted from CMake registration;
  exposing it in Bazel revealed the failure.

Evidence: the corrected complete smoother suite passes all 67 cases across six
Bazel targets, including all nine stop-velocity cases. All four actual smoother
algorithms additionally pass in both RCLCPP and enabled Agnocast configurations.
No production code changed. The package journal gives exact commands and
symptom/cause/fix details. Verified with Ubuntu 24.04, LLVM/libc++ 21.1.8 and RCR
Lyrical; upstream GCC/CMake and Humble/Jazzy were not tested.

## Object-recognition transform test uses a removed TF header

Local source correction: `ea4a5a80`.

- [ ] Associate with a matching upstream PR. Checked 2026-11-17: no matching
  object_recognition_utils/Quaternion PR found. Main
  [test_transform.cpp](https://github.com/autowarefoundation/autoware_core/blob/main/common/autoware_object_recognition_utils/test/src/test_transform.cpp)
  (blob c35e2dd42a1e4eec1726f223d2026754fa5353c1) retains Quaternion.h.

The full module fails to compile against the selected Lyrical TF provider.
Use tf2/LinearMath/Quaternion.hpp; retain every assertion and buffer.h, which
is still provided. All 33 original cases across eight sources pass with the
one-line correction. No production source changes. The module journal records
the complete clean-environment command; this is the removed-header category
already identified above, not a new solver/API transition.

## Behavior-common smoothing test needs explicit ROS shutdown

Local source correction: `20950a32`.

- [ ] Associate with a matching upstream PR. Checked 2026-11-17: a
  smoothPath/shutdown PR search found no match. Main
  [test_trajectory_utils.cpp](https://github.com/autowarefoundation/autoware_core/blob/main/planning/behavior_velocity_planner/autoware_behavior_velocity_planner_common/test/src/test_trajectory_utils.cpp)
  (blob c43a390befa3df5ba5acecab482cbadcccf941b6) initializes RCLCPP in
  smoothPath.nominal without shutting it down.

All 43 assertions pass, followed by a SIGSEGV during process exit. Gdb shows
spdlog registry find/drop called from rcl_logging_external_shutdown and the
global RCLCPP context destructor. Add a local shutdown guard immediately after
init, so node/planner locals destruct before ROS shutdown and shutdown precedes
static teardown, even on early test return. All 43 original cases then pass with
successful exit; no assertions, cases or production source are changed.
This is a test-lifecycle correction exposed by this LLVM/libc++/Lyrical build,
not evidence of a production logger bug. See the module journal for the complete
command and stack-capture environment. Both findings were verified on Ubuntu
24.04, LLVM/libc++ 21.1.8 and RCR Lyrical/Cyclone DDS; upstream GCC/CMake and
Humble/Jazzy were not run.

## Motion planner cannot reload an unloaded plugin

Local source correction: `c8a3e8fe`.

- [ ] Associate with a matching upstream PR. Checked 2026-11-17: repository
  searches for motion_velocity_planner/reload and isClassLoaded found no match.
  Upstream main
  [planner_manager.cpp](https://github.com/autowarefoundation/autoware_core/blob/main/planning/motion_velocity_planner/autoware_motion_velocity_planner/src/planner_manager.cpp)
  (blob 21ca3ddca6d157cb1ff833294141e205fdc45727) still uses
  plugin_loader_.isClassLoaded to reject duplicate module loads.

Reproduce with the actual planner and ObstacleStopModule: configure its original
YAML inputs and class name, start the node, call unload_plugin with that name,
then load_plugin with the same name. Unload logs success; reload warns "already
loaded" and creates no new module. The services have empty responses, so a
reply alone does not prove success. pluginlib retains class/library availability
after the active instance is erased. Duplicate detection must inspect the
manager's loaded_plugins_ instance list, not its loader cache. Use std::any_of
with get_module_name(), retaining duplicate rejection and the rest of both
service paths. This is a lifecycle bug rather than a Lyrical-only issue.

The root-owned executable regression proves initial loading/mapped library,
original parameter values, rejection of an active duplicate, unload, successful
reload and clean shutdown. Before the correction it times out on the second
successful-load log; afterward it passes in 1.4 seconds without relaxing its
25-second bound. All 14 original planner and 39 obstacle-stop cases also pass,
with no skips or assertion changes. See the motion-planner journal for exact
commands and declared resources. Verified on Ubuntu 24.04, LLVM/libc++ 21.1.8,
RCR Lyrical and Cyclone DDS; upstream CMake/GCC and other ROS releases were not
run. No upstream submission has been made.

## Core planning launch omits vehicle parameters for three nodes

Local source correction: `acf8878f`.

- [x] Associate related upstream evidence: merged
  [core#1327](https://github.com/autowarefoundation/autoware_core/pull/1327)
  explicitly reports the same wheel_radius startup failure for mission planner,
  path generator and velocity smoother. Its inspected diff changes NodeAdaptor
  endpoints and corresponding remaps; it does not supply vehicle parameters.
- [ ] Associate a matching fix. Checked 2026-11-17: upstream main XML (blob
  381a878cc439d98a5af4aa53bf06ddf18950a875) retains all three omissions; the
  repository-scoped core-planning/vehicle PR search found no matching fix.

Reproduce by launching the original autoware_core_planning XML with a valid
vehicle_param_file override. Behavior/motion planners receive that file, but
mission planner/path generator abort on uninitialized wheel_radius and smoother
fails construction with an unset double. Add the existing vehicle_param_file
as a param-file input to exactly those three missing consumers. Preserve vehicle
values, XML defaults, node logic and topic names; do not hide the omission with
global test parameter injection or fallback values in VehicleInfoUtils.

The original six-process XML launch then passes configuration/graph checks and
clean exit assertions under Bazel/Cyclone DDS. The complete affected suite gate
passes all 167 original C++ cases and existing executable checks; see the core
planning journal for exact commands and separate Bazel resource-name fixes.
This is a launch configuration bug, not a Lyrical-only correction. Ubuntu 24.04,
LLVM/libc++ 21.1.8 and RCR Lyrical were used; upstream CMake/GCC, other ROS
releases and closed-loop driving were not tested. No upstream submission made.

## Optional RViz in the top-level core launch

- [ ] Associate with an upstream issue or PR. Reviewed 2026-11-18; no matching
  RViz/headless or launch_rviz issue/PR found. This finding has not been submitted.

Package: autoware_core, original launch/autoware_core.launch.xml. Local pre-fix
branch revision: 9080cb68582a1816b62d634734a0f134a5903746. Inspected upstream
[launch source at 9799c6d](https://github.com/autowarefoundation/autoware_core/blob/9799c6da7cdf4cb0bd9d9766e62acb406fd2f73c/autoware_core/launch/autoware_core.launch.xml)
still starts RViz unconditionally, unlike its eight switchable functional groups.

Reproducer: assemble the core runtime and model/map resources without a GUI
runtime, then include the original top-level launch with all functional groups
enabled. Supplying launch_rviz=false has no effect because the argument/node
condition is absent. The launch fails trying to resolve rviz2 before its behavior
tests finish. This applies to a headless deployment regardless of build system.

Proposed fix: add a default-true launch_rviz argument and condition only the
existing RViz node on it. Existing GUI callers retain the same default. Related
precedent: [autoware_launch's RViz option](https://github.com/autowarefoundation/autoware_launch/blob/main/autoware_launch/launch/autoware.launch.xml),
which is not a matching core fix. This issue is independent of Lyrical support;
[AWF's Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
does not supply evidence for this launch behavior.

Local validation: Ubuntu 24.04, LLVM/libc++ 21.1.8, RCR Lyrical and Cyclone DDS.
The original full launch failed before the change and passed afterward with
launch_rviz=false, actual map/model data, all eight functional groups, vehicle
parameters, typed velocity relay, API version request, planning/control graph
and clean shutdown. The added test also asserts the original XML keeps the GUI
option default true. Reproduce with
`bazel test --config=no-agnocast //bazel/tests:core_system_headless_launch_test`.
The final Phase 5.3.4 journal records the complete ten-target/204-case gate.
Upstream CMake/GCC, other ROS releases and default-on GUI rendering were not
run. Local source fix: `01f30be24d7bcea96d4059ea937e67159288ddef`. No corresponding upstream PR is currently
associated.

## TensorRT common standard-library header compatibility

- [ ] Associate with matching upstream fixes. Reviewed 2026-11-18; searches for
  filesystem/profiler PRs in autoware_cuda found none. These findings have not
  been submitted. The Lyrical tracker is related, not a matching fix.

Repository/package: autowarefoundation/autoware_cuda, autoware_tensorrt_common.
Inspected upstream main a5929dde0bacecae60c5f32dc34416f784a60cb4 still contains
both patterns in
[utils.hpp](https://github.com/autowarefoundation/autoware_cuda/blob/a5929dde0bacecae60c5f32dc34416f784a60cb4/autoware_tensorrt_common/include/autoware/tensorrt_common/utils.hpp)
and
[profiler.cpp](https://github.com/autowarefoundation/autoware_cuda/blob/a5929dde0bacecae60c5f32dc34416f784a60cb4/autoware_tensorrt_common/src/profiler.cpp).
Local source correction: `5b78266c1158f7731a77423b701f5eee4ecef675` (pre-fix branch revision 7eac2d98).
It is separate from SDK/Bazel definitions.

Reproducer: build the two-source library and its complete original native test
using LLVM/libc++ 21.1.8, Ubuntu 24.04 and the declared TensorRT 10.16.1.11 /
CUDA 13.2.2 SDK. profiler.cpp instantiates std::ostringstream without including
`<sstream>`; libc++ supplies only a forward declaration through its other headers.
Add the direct include. Compiling the real test consumer then fails because
utils.hpp selects experimental/filesystem. Its compiler check references
nonexistent `__GNUC_MAJOR__`, and Clang's GCC compatibility version would be a
poor standard-library capability check even with a corrected spelling. Use
`__has_include(<filesystem>)` and retain the existing experimental fallback.
Neither fix changes inference or tensor-reconciliation behavior.

Validation: the actual shared-library export and all 13 original TensorRT tests
pass, including ONNX parsing/GPU engine builds; all 17 CUDA-utils cases also
pass, with no skips/failures. Reproduce with
`bazel test --config=no-agnocast --nocache_test_results --test_output=errors @autoware_tensorrt_common//... @autoware_cuda_utils//...`.
The Phase 6.2 journal records complete inputs, SDK/runtime audit and commands.

[AWF's Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
reported a core build excluding CUDA, so it does not establish these fixes or
our validation. These are compiler/standard-library compatibility findings,
not Lyrical-only behavior changes. Upstream CMake/GCC, Humble/Jazzy, other SDK
versions and ARM were not tested. Suggested upstream action: the two small
source corrections and compilation with a standard library that does not
provide incidental transitive includes. No upstream PR is currently associated.

## CUDA blackboard example drops image headers

- [ ] Associate with a matching upstream PR. Reviewed 2026-11-19; no matching
  correction found in the related PRs inspected below. Not submitted upstream.

Local source correction: `8c5dc049d5f93d5de384c6e811622db13220f6c8` (separate from Bazel definitions).

Repository/package: autowarefoundation/cuda_blackboard. The original example
subscriber manually reconstructs output_image from a CudaImage but omits its
header. The actual GPU pipeline produces correct image bytes with an empty
frame and zero timestamp, losing the publisher's camera_frame and acquisition
stamp. Copy ros_image->header = cuda_msg->header before publishing; no transport
or GPU allocation changes are required. This is a general metadata bug, not a
Lyrical-specific compatibility change.

[Inspected upstream source](https://github.com/autowarefoundation/cuda_blackboard/blob/a4f330e5c228d713774450b0331b83b94c55a466/src/cuda_blackboard_subscriber_node.cpp)
still lacks the assignment. Compared the actual subscriber-file patches in
PRs [14](https://github.com/autowarefoundation/cuda_blackboard/pull/14),
[21](https://github.com/autowarefoundation/cuda_blackboard/pull/21),
[22](https://github.com/autowarefoundation/cuda_blackboard/pull/22),
[27](https://github.com/autowarefoundation/cuda_blackboard/pull/27) and
[29](https://github.com/autowarefoundation/cuda_blackboard/pull/29); none adds it.
The [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
is related platform work, not a matching metadata fix.

Reproducer: bazel test --config=no-agnocast --nocache_test_results
//bazel/tests:cuda_blackboard_component_test. The added test runs the original
example.launch.py with a tiny PPM, checks exact output pixels and image metadata,
and asserts clean shutdown. It fails on the unmodified source (empty frame),
then passes both cases after the one-line copy on CUDA 13.2.2 / NVIDIA 595.99.02.
The Phase 6.3.4 and source-fix journal entries record the full commands and
prerequisites. Upstream CMake and other platforms were not tested.

## TensorRT classifier uses experimental filesystem

- [ ] Associate with a matching upstream PR. Reviewed 2026-11-19; none found
  in the filesystem/TensorRT search and related tracker inspected. Not submitted.

Repository/package: autowarefoundation/autoware_universe,
autoware_tensorrt_classifier. fileExists explicitly uses
std::experimental::filesystem even though the package compiles as C++17.
Clang/libc++ 21.1.8 rejects both references: no member experimental in std.
Include <filesystem> directly and use std::filesystem. The full package build
and all five added GPU inference/preprocessing cases pass with this correction;
the journal records the reproducible build and behavior gate.

[Inspected upstream source](https://github.com/autowarefoundation/autoware_universe/blob/3f14a7bbba980fb6c337f4c55608f6b9ea81c88c/perception/autoware_tensorrt_classifier/src/tensorrt_classifier.cpp)
still contains the experimental namespace. The
[Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
and its related [toolchain tracker](https://github.com/autowarefoundation/autoware_universe/issues/13590)
cover broader platform/compiler work, not a matching classifier correction.
This is standard-library compatibility, not a Lyrical-only behavior change.
Upstream CMake/GCC, older ROS distributions, INT8 calibration and ARM remain
untested. Suggested action: the two-line correction plus a libc++ compilation
check. Local source correction is separate from the Bazel integration commit.

## Image decompressor assumes std::vector message storage

- [ ] Associate with a matching upstream PR. Reviewed 2026-11-19; none found
  by the decompressor/Buffer and decompressor/Lyrical searches. Not submitted.

Repository/package: autowarefoundation/autoware_universe,
autoware_image_transport_decompressor. The expression
cv::Mat(compressed_image.data) requires a std::vector-specific OpenCV overload;
Lyrical message data is rosidl Buffer. The real module compilation fails with
no matching conversion. Use a contiguous one-row CV_8UC1 data()/size() view as
cv::imdecode input, retaining the source message's ownership and lifetime.
The decoder reads the input; no vector copy or encoding behavior change is
needed. The complete original decoder and ROS-node suites pass after the fix.

[Inspected upstream source](https://github.com/autowarefoundation/autoware_universe/blob/3f14a7bbba980fb6c337f4c55608f6b9ea81c88c/sensing/autoware_image_transport_decompressor/src/image_transport_decompressor.cpp)
still contains the vector-specific construction. The
[Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
and [toolchain tracker](https://github.com/autowarefoundation/autoware_universe/issues/13590)
are related platform work, not matching corrections. Searches also returned
PRs 13167, 11222 and 8165 for other camera consumers; those search matches do
not establish a decompressor fix or local validation. Reproduce with the
Phase 6.4.4 complete module command in the journal. The source fix is committed
separately; older ROS/CMake and ARM have not been tested.

## YOLOX standard dependency and filesystem headers

- [x] Associate the expected header/manifest correction with matching merged
  [AWF PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622)
  ([commit c992af10](https://github.com/autowarefoundation/autoware_universe/commit/c992af10f4c463fda78a06348c139357b9f195ad)).
  Reviewed 2026-11-19; merged 2026-11-13. Its actual YOLOX changes use
  tl/expected.hpp and libexpected-dev, replacing the ROS tl_expected wrapper.
- [ ] Associate the filesystem/sstream corrections with a matching PR. No
  matching correction is associated; not submitted upstream.

Local source correction: `1b2f9a6679152fb3dcdf61476064d035f0f5c447`.

Local experiment: Clang/libc++21 cannot find experimental/filesystem; the
single-image node selects it through nonexistent __GNUC_MAJOR__. label.cpp
also lacks the direct sstream include needed to instantiate stringstream.
Use std::filesystem, __has_include for the existing conditional fallback and
the direct standard header. Separately align the expected include/package.xml
with #13622 after the actual build exposes the missing wrapper header. The
Bazel provider is pinned tl-expected 1.3.1, not a host libexpected-dev install.

Checked upstream main 3f14a7bbba980fb6c337f4c55608f6b9ea81c88c:
[label.cpp](https://github.com/autowarefoundation/autoware_universe/blob/3f14a7bbba980fb6c337f4c55608f6b9ea81c88c/perception/autoware_tensorrt_yolox/src/label.cpp),
[tensorrt_yolox.cpp](https://github.com/autowarefoundation/autoware_universe/blob/3f14a7bbba980fb6c337f4c55608f6b9ea81c88c/perception/autoware_tensorrt_yolox/src/tensorrt_yolox.cpp)
and the
[single-image node](https://github.com/autowarefoundation/autoware_universe/blob/3f14a7bbba980fb6c337f4c55608f6b9ea81c88c/perception/autoware_tensorrt_yolox/src/yolox_single_image_inference_node.cpp)
still have the filesystem/direct-header patterns. #13622 fixes the expected
layout; it is not evidence for those other corrections. The
[Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
and related [toolchain tracker](https://github.com/autowarefoundation/autoware_universe/issues/13590)
are broader platform work. These are dependency/standard-library compatibility
changes, not Lyrical-only algorithm changes.

Validation: the entire package builds and all fourteen original cases pass,
including real GPU detection/segmentation and ROS-node delivery, with zero skips.
The Phase 6.4.4 journal records the complete inputs, runtime fixes and commands.
Upstream CMake/GCC, older ROS, INT8 calibration and ARM are not tested. The local
source correction is committed separately from the build definitions.

## Packaged cumm TensorView conditional instantiation with Clang

- [ ] Associate with a matching upstream PR. Reviewed 2026-11-19; no matching
  fix is associated or submission made. Related reports are
  [cumm #23](https://github.com/FindDefinition/cumm/issues/23) and
  [spconv #658](https://github.com/traveller59/spconv/issues/658), not matching
  fix/test evidence.

Affected input: AWF spconv_cpp's spconv2.3.8/cumm0.5.3 cu130-rev1 amd64 SDK,
used by the complete local TensorRT plugin library. Clang21 instantiates invalid
std::copy conversions while forming Tensor::astype's callback-based conditional,
even for forbidden integer/half and half/bfloat pairs. The build fails before
plugin linking. The
[local dependency patch](../../third_party/spconv/patches/tensorview_clang_lambda.patch)
uses C++17 if constexpr with the same conversion predicate, preserving rejection
and the vendor binary API. The Phase 6.4.1 journal records exact artifacts,
checksums, compiler errors, GNU ABI selection and commands.

[Inspected cumm main](https://github.com/FindDefinition/cumm/blob/d971d02a0b29b7e6da46186564f37bde77b99dcc/include/tensorview/tensor.h)
still uses callback dispatch. This is Clang/header compatibility, not a
Lyrical-only algorithm issue. The SDK probe passes float/half round trips,
rejected int64-to-half conversion and actual allocator/container/GPU sorting;
all eighteen original plugin cases and both opaque TensorRT interop cases pass.
No vendor library binary is modified.

Suggested upstream action: avoid instantiating the discarded conversion branch
under Clang while preserving supported language versions. This local patch
requires C++17 or newer; do not assume it is suitable unchanged for upstream
C++14 consumers. Source-built spconv/cumm, upstream CMake and ARM are untested.

## Learning-based vehicle model finalizes Python before its objects

Local source corrections: `b0be9d2d` and `8e0efa8d`, separate from Bazel definitions.

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-21: no matching
  fix in the standalone simulator's inspected issue/PR list. Not submitted.

Repository/package: autowarefoundation/autoware_simple_planning_simulator,
autoware_learning_based_vehicle_model. Upstream main
087ff2c2867121a4807bdf7360a964aef40004f2 still declares submodels before guard
and has no destructor to release them first in
[interconnected_model.hpp](https://github.com/autowarefoundation/autoware_simple_planning_simulator/blob/087ff2c2867121a4807bdf7360a964aef40004f2/autoware_learning_based_vehicle_model/include/autoware/learning_based_vehicle_model/interconnected_model.hpp).
The inspected [clang-tidy PR #25](https://github.com/autowarefoundation/autoware_simple_planning_simulator/pull/25)
changes no learning-model lifetime code. The
[Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
is related platform work, not a matching correction.

Reproduce by constructing InterconnectedModel, creating a Python fixture class
inside its interpreter, adding that submodel and leaving the C++ scope normally.
The root regression at bazel/tests/autoware_learning_based_vehicle_model/test_embedding.cpp
also exercises parameter/dt dispatch, updates and state reset before teardown.
With Python 3.14.4, LLVM/libc++ 21.1.8 and Ubuntu 24.04, destruction segfaults:
_Py_Dealloc → pybind11::handle::dec_ref → SimplePyModel::~SimplePyModel →
InterconnectedModel::~InterconnectedModel. Reverse member destruction destroys
guard first; submodels then decref objects after interpreter finalization.

Clear submodels in an explicit destructor body before guard destruction, and
explicitly default move construction to preserve the original implicit move API.
The regression also moves and updates a live model before clean teardown. The
correction preserves member layout, API and calculations and requires no ROS
version guard. The complete four-source library builds and both root mapping/
embedding cases pass afterward, with no failure/skip and a normal process exit.
The Phase 7.3.1 journal records exact Bazel/run-under commands and the native
backtrace. These results establish the tested Python 3.14 configuration; older
Python/ROS versions and upstream CMake are untested. This is interpreter lifetime,
not a Lyrical-only algorithm change. Keep the source fix separate from its
package-local Bazel definitions.

## Universe mission-planner arrival test: tf2 header compatibility

Observed 2026-11-21 with the local autoware_mission_planner_universe 0.53.0
snapshot and Lyrical RCR lyrical.2026-10-05.rcr.3: building its original arrival
suite fails with `tf2/LinearMath/Quaternion.h file not found`. The selected tf2
exports Quaternion.hpp. Change the include spelling and preserve all 21
original arrival assertions; the complete suite passes after this correction.
This is test-source compatibility, without a planner behavior change.
Local source fix: f8acc3b6 (include spelling/grouping only).

- [ ] Associated with a matching AWF PR. Checked 2026-11-21: upstream
  [main test source](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_mission_planner_universe/test/test_arrival_checker.cpp)
  still includes Quaternion.h. Searches scoped to Universe for Quaternion.hpp
  and arrival_checker/Lyrical find no matching PR. Not submitted.
- [x] Related upstream work identified:
  [Autoware Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  and [Universe Lyrical tracker](https://github.com/autowarefoundation/autoware_universe/issues/13620).
  The linked dependency/CMake/Qt work does not correct this test include.
- [x] Local evidence: all 36 original mission-planner cases pass (15 planner/
  utility and 21 arrival), CPU/Cyclone DDS, ENABLE_AGNOCAST=0. See the
  [source-fix journal](JOURNAL.md#2026-11-21-phase-732--universe-arrival-checker-tf2-compatibility)
  for the command. No Humble/Jazzy or colcon validation is claimed.

## Boundary-departure checker: expected header/provider compatibility

- [x] Associated with matching merged
  [AWF PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622).
  Checked 2026-11-21: the PR is merged and its actual boundary-checker changes
  match these four tl/expected.hpp includes plus libexpected-dev in package.xml.
- [x] Independently reproduced locally: the initial library compile cannot find
  tl_expected/expected.hpp with the pinned native tl-expected 1.3.1 provider.
  The complete 66-case original suite passes after the package-scoped fix,
  CPU/Cyclone DDS with ENABLE_AGNOCAST=0; no assertions are edited or skipped.

The initial correction applies to autoware_deprecated_boundary_departure_checker.
On 2026-11-22 the selected motion boundary-prevention module independently exposes
the same missing header. Its two includes and manifest correction also exactly
match merged #13622 (all 41 PR files inspected), and the complete motion group
passes 16 targets including individual/joint module reload. See the
[module source-fix evidence](JOURNAL.md#2026-11-22-phase-732--boundary-prevention-expected-compatibility).
The selected trajectory-controller group independently exposes the same issue
on 2026-11-22: two follower-base headers, MPC mpc.hpp and PID's node header,
plus the three owning manifests, exactly match the merged PR. The full
139-active-case/seven-target group passes, preserving one original disabled
pure-pursuit case. See the
[controller source-fix evidence](JOURNAL.md#2026-11-22-phase-732--trajectory-follower-base-expected-compatibility).
The separate unused experimental/optional removal is not part of that association.
Other packages in that PR enter compatibility work only when a current target
exposes the need. No host libexpected-dev installation, older
ROS validation or colcon result is implied by this manifest alignment. See the
[source-fix journal](JOURNAL.md#2026-11-21-phase-732--boundary-checker-expected-compatibility)
for the failure, integration context and exact command.

## Freespace tests: removed rcpputils filesystem helper

- [ ] Associated with a matching upstream PR. Checked 2026-11-21: a scoped
  freespace/filesystem PR search found no match. The upstream main test source
  still uses rcpputils::fs::remove_all at blob
  [49b85f9a9017415a61b8a41d67159f2bbb21724b](https://api.github.com/repos/autowarefoundation/autoware_universe/git/blobs/49b85f9a9017415a61b8a41d67159f2bbb21724b).
  A broader Lyrical change may cover this; no matching association is asserted.
- [x] Reproduced locally: the original test does not compile against Lyrical's
  removed filesystem helper. Replacing its include/call with C++17
  filesystem/std::filesystem::remove_all permits all ten original freespace
  and both original RRT cases to pass, with no assertions changed or skipped.

The fix only affects the optional rosbag-output directory cleanup helper.
CPU/Cyclone DDS with ENABLE_AGNOCAST=0 is validated; optional bag export and
older ROS distributions are not. The
[journal](JOURNAL.md#2026-11-21-phase-732--freespace-test-filesystem-compatibility)
records the diagnosis and the following module entry gives the full command.

### Lane-change fmt::join needs its declaring header

Local source fix: `4120f86e`, separate from Bazel definitions.

- [x] Associated with merged [universe#13594](https://github.com/autowarefoundation/autoware_universe/pull/13594),
  reviewed 2026-11-22 (merge 0aca0ea44d6ebba9600f753bb561f423591459c8).
  The one-line source fix is identical. The broader
  [toolchain tracker #13590](https://github.com/autowarefoundation/autoware_universe/issues/13590)
  is also linked from the Lyrical transition tracker; no unrelated fixes are applied.
- Input: local Universe 0.53.2 snapshot imported by 7fbc81af,
  planning/behavior_path_planner/autoware_behavior_path_lane_change_module/src/interface.cpp.
  LLVM/libc++ 21.1.8, C++23, RCR Lyrical and fmt 12.2.0 on Ubuntu 24.04.
  Compiling the real module reports two missing fmt::join declarations in
  LaneChangeInterface::isExecutionRequested even with the fmt library declared.
- Include fmt/ranges.h next to fmt/format.h. The former declares the range join
  API with modern fmt; changing the Bazel dependency alone cannot provide that
  declaration. Preserve lane-ID formatting and runtime behavior. Upstream's PR
  reports older fmt compatibility; this branch does not claim an older-fmt run.
- Reproducer and local module-gate results are in the lane-change journal entry.
  This is alignment with an existing upstream fix, not a new upstream submission.

### Grid-map edge ordering must accept const operands

Local source fix: `73b37641`, separate from Bazel definitions.

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-22: PR/issue
  searches for grid_map_utils/const and PolygonIterator return no matching
  correction; current
  [upstream header](https://github.com/autowarefoundation/autoware_universe/blob/main/common/autoware_grid_map_utils/include/autoware/grid_map_utils/polygon_iterator.hpp)
  still declares a non-const member. The
  [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404) and
  [toolchain tracker](https://github.com/autowarefoundation/autoware_universe/issues/13590)
  are compatibility context, not a matching fix association.
- Input: Universe 0.53.2 snapshot imported by 7fbc81af,
  common/autoware_grid_map_utils/include/autoware/grid_map_utils/polygon_iterator.hpp.
  LLVM/libc++ 21.1.8, C++23, grid-map 2.5.0, Ubuntu 24.04/RCR Lyrical.
- Reproduce by compiling the real polygon_iterator.cpp through the complete
  local module gate in the corresponding journal entry. libc++'s std::__less
  compares const Edge references; operator< cannot be called on the const left
  operand, causing invalid-operands/no-matching-function errors in std::sort.
- Qualify operator<(const Edge &) as const. Its body only reads endpoint
  coordinates, so ordering and object layout are unchanged. The full original
  seven-case polygon suite passes and its original benchmark builds. This is
  source-level Clang/libc++ portability, not an older-GCC runtime claim.
  No upstream submission has been made; source fix and build definitions are
  committed separately.

### Intersection UUID construction with modern Boost

Local source fix: `67287e6e`, separate from Bazel definitions.

- [x] Associated with open [universe#13605](https://github.com/autowarefoundation/autoware_universe/pull/13605),
  reviewed 2026-11-22 at head c4e36a66e05eef83f000a4d28e59c9cab648c71d.
  Rechecked 2026-11-27 at the same head. Phase 9.11 exposes the roundabout
  constructor failure and applies the PR's matching roundabout hunk as well.
  Current main still contains the failing initializer. The
  [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404) and
  [toolchain tracker](https://github.com/autowarefoundation/autoware_universe/issues/13590)
  provide context. This is not a new upstream submission.
- Input: local Universe 0.53.2 snapshot, object_manager.hpp in the intersection
  module; Boost.UUID 1.90.0, LLVM/libc++ 21.1.8/C++23 and RCR Lyrical on Ubuntu
  24.04. Sixteen-byte brace initialization fails with no matching constructor.
- Value-initialize boost::uuids::uuid and copy the ROS message's sixteen bytes
  through begin(). Keep boost::hash and key semantics. The journal's complete
  module gate passes its original suite, added UUID lookup regression and both
  standard/experimental lifecycle checks with CPU/Cyclone DDS and Agnocast off.
  Older Boost builds and enabled-Agnocast runtime are not claimed.

Roundabout source fix: `de83c0539`. Its four added behavior cases preserve identity across all sixteen
UUID bytes, object/safety state and collision interval calculations. Both
standard/experimental factory lifecycles and their composed profiles pass
after the same value-initialize-and-copy correction. Its source fix is recorded
with the [roundabout module task](JOURNAL.md#2026-11-27-phase-911--roundabout-velocity-plugin-and-ttc-tool).

### Roundabout TTC recording: Matplotlib buffer API and shutdown

Local source fix: `de83c0539`.

- [ ] Associate with a matching AWF change. Reviewed 2026-11-27:
  [current ttc.py](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_velocity_planner/autoware_behavior_velocity_roundabout_module/scripts/ttc.py)
  still calls tostring_rgb and does not call cleanup from main. Scoped
  roundabout/Matplotlib and roundabout/TTC/cleanup PR searches find no matching
  correction. The Lyrical tracker remains related transition context.

With Matplotlib 3.10.9, Python 3.14/Tk 9.0 and Cyclone DDS, the indexed tool
receives real debug messages but --save raises AttributeError on FigureCanvasTkAgg.
The [Matplotlib 3.10 removal notice](https://matplotlib.org/stable/api/prev_api_changes/api_changes_3.10.0.html#rendereragg-tostring-rgb-and-figurecanvasagg-tostring-rgb)
recommends buffer_rgba. Read that buffer and retain its RGB channels before
constructing the recorded frame.

After correcting the API, interrupting the running command still produces no
GIF because main never invokes its writer. Handle keyboard/context shutdown
and call cleanup, destroy the ROS node and close the figure. Check rclpy.ok()
before context shutdown, and avoid encoding an empty frame list when no data
arrived. Both defects are independent of the Bazel rule.

The root executable gate launches the actual indexed command with a fresh font
cache, publishes the C++ producer's 57-field object records and ego samples over
Cyclone, interrupts it and decodes the resulting nonblank GIF. Help and no-data
shutdown also pass, along with the complete roundabout gate. See the
[module journal](JOURNAL.md#2026-11-27-phase-911--roundabout-velocity-plugin-and-ttc-tool)
for exact commands and the separate source/build commit boundaries. No upstream
submission or older ROS/colcon verification is claimed.

Intersection TTC reproduces the same removed canvas API and missing shutdown
cleanup on 2026-12-01. Its [current script](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_velocity_planner/autoware_behavior_velocity_intersection_module/scripts/ttc.py)
still has those calls; a scoped intersection/tostring_rgb PR search finds no
matching fix. Apply the same RGB-buffer, frame-list and context guards. All
three actual command cases and the complete native/plugin module gate pass.
See the [intersection reproducer](JOURNAL.md#phase-9202-intersection-ttc-source).
The association checkbox above remains open for this specific correction too.

### Path optimizer's production header includes unused GTest

Local source fix: `88b93365`.

- [ ] Associate with a matching upstream correction. Reviewed 2026-11-22:
  [current mpt_optimizer.hpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_path_optimizer/include/autoware/path_optimizer/mpt_optimizer.hpp)
  retains gtest/gtest.h. The path_optimizer/gtest PR search returns only the
  original feature PR #11479, which is not a fix association.
- Local Universe 0.53.2, LLVM/libc++ 21.1.8/C++23: compiling production
  debug_marker.cpp fails to find gtest/gtest.h through this public header.
  No production header or implementation uses GTest declarations/macros.
- Remove the unused include; retain the original node test's declared GTest
  dependency. The complete local optimizer suite and indexed startup/script
  checks pass with CPU/Cyclone DDS and Agnocast off. Exact commands are in the
  optimizer journal. This is production/test dependency separation, not a claim
  of a Lyrical-specific API change or a new upstream submission.

### Cruise PID plugin redeclares persistent node parameters on reload

Local source fix: `15352cbe`.

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-22: current
  [PID constructor](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/motion_velocity_planner/autoware_motion_velocity_obstacle_cruise_module/src/pid_based_planner/pid_based_planner.cpp)
  retains 22 node.declare_parameter calls. PR searches for cruise/reload and
  cruise/ParameterAlreadyDeclaredException return no matching correction.
- The real motion planner loads ObstacleCruiseModule using the default pid_base
  config. Unload succeeds; reload aborts with ParameterAlreadyDeclaredException
  at min_accel_during_cruise because parameters outlive their plugin object.
  The complete original planning-factor test alone does not expose this.
- Read-or-declare all PID-constructor parameters through the existing utility,
  preserving types and current node-owned values. The root lifecycle regression
  changes minimum acceleration to -1.25 and verifies its value after reload,
  duplicate-load handling and clean shutdown. The complete three-module group
  passes 11 cases across seven targets with Cyclone DDS and ENABLE_AGNOCAST=0.
  Exact commands/results are in the journal. This is a general plugin lifecycle
  defect; the optional optimization branch and other middleware configurations
  are not newly validated. No upstream submission has been made.

### Universe/core utilities duplicate a global TF conversion

Local source fix: `5eb05315`.

- [ ] Associate with a matching upstream correction. Reviewed 2026-11-22:
  [Universe geometry.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/common/autoware_universe_utils/src/geometry/geometry.cpp)
  retains a global tf2::fromMsg(PoseStamped, Stamped<Transform>) definition
  identical to local autoware_utils_geometry. Related
  [PR #11754](https://github.com/autowarefoundation/autoware_universe/pull/11754)
  is closed without merge and changes header/Galactic workarounds, not this
  implementation. It is not a matching fix association.
- The complete local Universe utility test executable, LLVM/libc++ 21.1.8/C++23,
  fails to link with duplicate strong symbols from the two geometry objects.
  Shared-library builds can conceal this source ownership conflict; this is not
  a claim that all CMake builds currently fail.
- Remove the duplicate Universe definition and depend explicitly on the identical
  canonical core geometry provider. Preserve the public declaration and all
  namespaced APIs. The existing manifest already depends on the compatibility
  utility package that declares core geometry. The full 118-active-case original
  suite and an added joint-library conversion/RPY regression pass. Four original
  disabled geometry cases remain disabled. See the journal for exact commands.
  CPU/Cyclone DDS and Agnocast off are validated; no new colcon or older-ROS claim
  is made, and no upstream submission has been made.

### Velocity-limiter plugin redeclares node-owned parameters

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: current
  [parameter source](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/motion_velocity_planner/autoware_motion_velocity_obstacle_velocity_limiter_module/src/parameters.hpp)
  retains unconditional declarations; a scoped limiter/reload PR search finds
  no matching fix. No new submission is claimed.
- Reproducer: load the limiter in the actual motion planner, set
  trajectory_preprocessing.downsample_factor=4, unload and reload through its
  services. First initialization passes; reload aborts on that existing key.
  Fixing scalars alone then aborts on obstacles.static_map_tags (string vector).
- Use read-or-declare initialization for all 22 header calls and the source's
  distance_buffer call. Retain current values and public names/types. All 19
  original cases plus standalone and joint nine-plugin reload/retention pass,
  CPU/Cyclone DDS, ENABLE_AGNOCAST=0. This is a persistent-node lifecycle defect,
  not a Lyrical-specific algorithm issue. See the
  [source-fix journal](JOURNAL.md#2026-11-22-phase-732--velocity-limiter-plugin-reload)
  for exact verification and scope.

### Motion factories publish incompatible internal C++ type identities

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: current
  [cruise types](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/motion_velocity_planner/autoware_motion_velocity_obstacle_cruise_module/src/types.hpp),
  [slow-down types](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/motion_velocity_planner/autoware_motion_velocity_obstacle_slow_down_module/src/types.hpp)
  and [road-user-stop types](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/motion_velocity_planner/autoware_motion_velocity_road_user_stop_module/src/types.hpp)
  retain common names in autoware::motion_velocity_planner. Scoped
  motion_velocity DebugData/ODR/segmentation PR searches find no matching fix.
- LLVM/libc++ 21.1.8, native ELF shared plugins, CPU/Cyclone DDS: every factory
  passes alone, but jointly unloading cruise segfaults in its destructor;
  gdb records free(0x3fc999999999999a). nm shows exported weak conflicting type
  destructors and shared_ptr control blocks. Different DebugData and filtering
  layouts share one C++ identity, also colliding with core stop types.
- Give Universe's conflicting CommonParam/ObstacleFilteringParam/DebugData and
  road-user StopObstacle distinct module-prefixed identities. Keep registered
  plugin classes/configuration unchanged. All complete affected native suites,
  individual lifecycles and joint nine-factory reload pass (49 active cases,
  16 targets). No source test assertions change. See the
  [diagnosis and command](JOURNAL.md#2026-11-22-phase-732--distinct-motion-plugin-internal-types).
  This is a composition/ODR defect, not a ROS release-specific API fix.

### Costmap generator includes removed message_filters forwarding headers

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: the
  [current header](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_costmap_generator/include/autoware/costmap_generator/costmap_generator.hpp)
  still includes subscriber.h/time_synchronizer.h. The Lyrical/toolchain trackers
  autoware#7404 and universe#13590 do not identify a matching fix; the scoped
  costmap/message_filters PR result #5954 concerns another feature.
- Lyrical message_filters exports the .hpp files and removes both .h forwarding
  headers. Building the original costmap node fails at subscriber.h. Change just
  these two includes to .hpp. All ten original costmap cases, its indexed
  executable lifecycle and the full parking/affected adapter gate pass with
  Cyclone DDS and Agnocast off (27 active cases/eight targets).
- No implementation/assertion changes or host installs; no older-ROS/colcon
  validation is claimed. See the
  [source-fix journal](JOURNAL.md#2026-11-22-phase-732--costmap-message-filter-header-compatibility).

### Planning evaluator needs current TF and rclcpp logging APIs

- [ ] Associate with a matching AWF change. Reviewed 2026-11-22: current
  [obstacle metric header](https://github.com/autowarefoundation/autoware_universe/blob/main/evaluator/autoware_planning_evaluator/include/autoware/planning_evaluator/obstacle_metrics_calculator.hpp)
  still includes removed tf2/utils.h; current planning/motion evaluator sources
  still call get_logging_directory(). Scoped evaluator/tf2 and logging-function
  PR searches plus the Lyrical/toolchain trackers identify no matching AWF fix.
- Reproducer: build all evaluator sources against TF Lyrical and rclcpp 32.0.3.
  The include is missing; after fixing it, both output destructors fail to find
  the old function. Use tf2/utils.hpp and version-gate the logging call: primary
  [rclcpp 29.0.0 declaration](https://github.com/ros2/rclcpp/blob/29.0.0/rclcpp/include/rclcpp/logger.hpp)
  offers get_log_directory; 30+ removes the old call. Preserve the older branch
  for Jazzy. No algorithms, output layout or test assertions change.
- All 30 original metric cases and both installed executable lifecycles pass,
  with the complete affected support/costmap gate (51 active cases/12 targets),
  CPU/Cyclone DDS and Agnocast off. Older ROS/colcon is not executed. See the
  [source-fix journal](JOURNAL.md#2026-11-22-phase-732--planning-evaluator-lyrical-apis)
  and following module entry for exact command and limits. No submission is claimed.

The same removed logging call also blocks control_evaluator. Its
[current source](https://github.com/autowarefoundation/autoware_universe/blob/main/evaluator/autoware_control_evaluator/src/control_evaluator_node.cpp)
still uses it, checked 2026-11-22; scoped PR results include the older logging
feature #9478 and release bumps, not a matching compatibility fix. Apply the
same version gate independently when this target exposes the failure. All nine
original control-evaluator cases, installed startup and the complete safety
group pass. [Control source-fix evidence](JOURNAL.md#2026-11-22-phase-732--control-evaluator-lyrical-logging-api).
No older-ROS verification or new submission is claimed.

### PID controller retains unused experimental optional headers

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: current
  [longitudinal utility header](https://github.com/autowarefoundation/autoware_universe/blob/main/control/autoware_pid_longitudinal_controller/include/autoware/pid_longitudinal_controller/longitudinal_controller_utils.hpp)
  and its source still include experimental/optional alongside standard optional.
  A scoped PID/optional PR search finds no matching fix. No submission is claimed.
- libc++ 21.1.8 removes that experimental header, blocking the original PID
  source/suite. All implementation uses standard optional already. Delete only
  the two unused experimental includes; retain the existing standard include,
  types, algorithms and assertions. This is compiler portability, separate from
  the expected-header changes matching merged AWF #13622.
- All 43 original PID cases and the full follower group pass (139 active cases
  in seven targets, one original disabled pure-pursuit case preserved),
  CPU/Cyclone DDS with Agnocast off. See the
  [source-fix journal](JOURNAL.md#2026-11-22-phase-732--pid-controller-dependency-headers)
  and following module entries for exact commands. No older-compiler/colcon
  runtime verification is claimed.

### Vehicle command filter uses an unavailable float math macro

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: current
  [filter source](https://github.com/autowarefoundation/autoware_universe/blob/main/control/autoware_vehicle_cmd_gate/src/vehicle_cmd_filter.cpp)
  retains M_PI_2f. Related merged PR #10532 corrected clamp assignment, not this
  libc++ portability issue; it is not a matching fix. No submission is claimed.
- LLVM/libc++ 21.1.8 cannot compile the existing half-pi comparison and assignment.
  Explicitly cast the existing M_PI_2 to float in both places. The six original
  gate cases plus added positive/negative/in-range steering regression and the
  complete command group pass, Cyclone DDS/Agnocast off. See the source-fix
  journal for exact commands; no older-toolchain/colcon result is claimed.

### External-converter heartbeat fixture needs explicit message-wrapper construction

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: current
  [original test](https://github.com/autowarefoundation/autoware_universe/blob/main/vehicle/autoware_external_cmd_converter/tests/test_external_cmd_converter.cpp)
  still passes the mutable shared pointer directly; the scoped heartbeat search
  finds unrelated JoyController work, not this fix. No submission is claimed.
- The wrapper callback argument uses an explicit constructor. Construct that
  wrapper at the test call without changing preparation or assertions and keep
  the wrapper API explicit. All four original cases pass (9.2 seconds), followed
  by installed startup and the whole sixteen-target command group. This is test
  API compatibility rather than a Lyrical-only fix; see the source-fix journal.

### Tracker dependency headers and covariance fixture portability

- [x] Associate the Boost hash include with merged
  [AWF #13592](https://github.com/autowarefoundation/autoware_universe/pull/13592).
  Reviewed its actual patch on 2026-11-22: add boost/functional/hash.hpp in the
  debugger header. The local correction matches it exactly; keep the original
  map/hasher. [Tracker #13590](https://github.com/autowarefoundation/autoware_universe/issues/13590)
  identifies the same Boost 1.86+ header change.
- [ ] Associate the separate TF-header/numeric-fixture corrections with matching
  upstream changes. Current odometry uses the removed Quaternion.h/utils.h;
  current test_vehicle_tracker.cpp retains the three strict mirrored-covariance
  checks, reviewed 2026-11-22. Related
  [#12347](https://github.com/autowarefoundation/autoware_universe/pull/12347)
  changes EKF stability and other covariance handling, not this test.
- Local input: Universe 0.53.2, LLVM/libc++ 21.1.8, Boost 1.90, Lyrical TF.
  Use the .hpp headers in odometry. The covariance pair differs by about 1.8e-15;
  use the neighboring tests' 1e-12 tolerance for its three symmetry checks,
  preserving positive correlation, propagation and PSD checks and production
  code. All 59 active original cases, including the recorded bag, pass; four
  original disabled benchmarks remain disabled. The whole perception gate
  passes 183 active cases in fourteen targets, Cyclone DDS/Agnocast off.
  [Exact reproducer and scope](JOURNAL.md#2026-11-22-phase-732--tracker-dependency-and-numeric-fixture-portability).
  No older-toolchain/colcon result or submission is claimed.

### Local Tier IV pointcloud converter needs current ROS filter APIs

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22:
  [Tier IV fork](https://github.com/tier4/pointcloud_to_laserscan/tree/tier4/main)
  retains removed .h forwarding includes and raw-rmw subscribe arguments;
  its scoped Lyrical PR search finds none. ROS perception rolling has the
  subscriber.hpp part, not the complete local correction.
- Input: local d969ec699f84fad827fbadfa3001c9c657482fbe, message_filters 7.4.2,
  Lyrical TF and LLVM/libc++ 21.1.8. Replace the ten relevant includes in both
  converters with .hpp and pass the existing SensorDataQoS object directly,
  preserving its depth and algorithms. New profiles exercise both actual
  conversion directions and the dummy executable, then clean shutdown.
- All affected perception targets pass (183 active cases/fourteen targets),
  CPU/Cyclone DDS/Agnocast off. Jazzy has a different subscriber header/API;
  older-ROS compatibility is not claimed. See the
  [source-fix reproducer](JOURNAL.md#2026-11-22-phase-732--pointcloud-converter-lyrical-apis).
  No new submission is claimed.

### Perception metric windows construct negative ROS timestamps

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-22: current
  [metrics calculator](https://github.com/autowarefoundation/autoware_universe/blob/main/evaluator/autoware_perception_online_evaluator/src/metrics_calculator.cpp)
  and [detection counter](https://github.com/autowarefoundation/autoware_universe/blob/main/evaluator/autoware_perception_online_evaluator/src/metrics/detection_count.cpp)
  retain absolute horizon/window/purge subtraction. Scoped negative/zero-time
  PR searches find no matching change; #6667 concerns an older yaw-rate feature.
- Universe 0.53.2, rclcpp 32.0.3, CPU/Cyclone DDS: all 38 original evaluator cases
  throw at valid ROS time zero before evaluating metrics. Compare durations for
  windows/retention and wait for the horizon before forming a prediction Time;
  preserve inclusive versus strict boundaries. This is an early-timestamp
  behavior defect, not a Lyrical-only API rename.
- All original cases pass unchanged in 134.5 seconds, plus two added epoch/
  exact-boundary regressions and the complete perception group. No dependency
  skips or timestamp shifting. See the
  [exact command and diagnosis](JOURNAL.md#2026-11-22-phase-732--perception-metric-windows-at-ros-time-zero).
  Older ROS is not executed and no submission is claimed.

### CPU occupancy mapping needs Lyrical filter and Nav2 raytrace APIs

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-22: current
  [CPU costmap source](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_probabilistic_occupancy_grid_map/lib/costmap_2d/occupancy_grid_map.cpp)
  retains the inherited raytraceLine call. Scoped occupancy/raytrace and
  message-filter PR searches find no matching change; #1217 removes logs.
- Universe 0.53.2, message_filters 7.4.2, Nav2 1.5.2, LLVM/libc++ 21.1.8:
  selected CPU compilation fails on removed filter/TF headers and the moved
  raytrace member. Use six .hpp includes and the existing QoS objects directly.
  Nav2's free helper needs size_x_ as its row stride; preserve the original range
  limit and declare nav2_util. Keep the old call when the helper is absent,
  without claiming complete older-ROS compatibility or changing GPU sources.
- The original CPU launch loads both real components and produces a 300x300,
  0.5 m grid with occupied wall/free cells, then shuts down cleanly. All 127
  original SDK/factory cases and both launch cases pass, Cyclone DDS/Agnocast
  off. [Exact source diagnosis/gate](JOURNAL.md#2026-11-22-phase-732--cpu-occupancy-lyrical-filter-and-raytrace-apis).
  No older ROS, GPU or full simulator result or submission is claimed for that
  original CPU experiment.
- Reviewed 2026-12-01: the same package's fusion header still uses four removed
  message_filters .h includes upstream. Use the corresponding .hpp headers.
  Fusion uses plain rclcpp subscriptions, so no filter QoS/template change is
  required. Its original three-case fusion launch suite and the complete
  eight-runner occupancy gate pass on Lyrical with Clang 21.1.8/libstdc++ and
  Cyclone DDS. The fusion and CPU laser-scan launch suites also pass with CUDA
  devices hidden. No matching PR was found in the scoped searches; #7404 tracks
  the overall transition and Universe #13590 addresses different errors.
  [Source diagnosis and verification](JOURNAL.md#phase-9202-fusion-headers).


### Processing-time checker needs the current rclcpp logging API

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: the
  [current source](https://github.com/autowarefoundation/autoware_universe/blob/main/system/autoware_processing_time_checker/src/processing_time_checker.cpp)
  still calls get_logging_directory; the scoped processing_time_checker/logging
  PR search returns no match. The [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  remains open. This has the same API cause as the evaluator findings above.
- Reproducer: compile the original CPP against rclcpp 32.0.3. Select
  get_log_directory at RCLCPP_VERSION_MAJOR >=29, preserving the old branch
  otherwise. No timing/statistics or file format changes.
- The installed monitor consumes an actual 12.5 ms Float64Stamped, publishes
  MetricArray and writes the expected JSON on shutdown; the complete system
  gate passes sixteen targets/92 cases with CPU/Cyclone DDS and Agnocast off.
  [Commands and limits](JOURNAL.md#2026-11-22-phase-732--dummy-diagnostic-publication-and-system-gate).
  No older-ROS/colcon execution or submission is claimed.

### System launch references a removed diagnostic directory

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-22: the
  [component launcher](https://github.com/autowarefoundation/autoware_launch/blob/main/autoware_launch/launch/components/tier4_system_component.launch.xml)
  still references config/system/tier4_diagnostics, while the
  [upstream directory](https://github.com/autowarefoundation/autoware_launch/tree/main/autoware_launch/config/system)
  contains diagnostics. No matching association or new submission is claimed.
- The original system launch exits its aggregator with code 1 before publishing
  the graph. Correct the two conditional graph paths to diagnostics, preserving
  graph content and all safety settings. This is independent of Lyrical.
- System launch passes both graph/shutdown cases (4.1 seconds), and the original
  full simulator passes both headless cases (12.4 seconds), CPU/Cyclone DDS and
  Agnocast off. [Local patch, commands and limitations](JOURNAL.md#2026-11-22-phase-733--diagnostic-graph-resource-paths).

### Predictor launcher preset misses required lane-change parameters

- [x] Associated with merged [autoware_launch #2002](https://github.com/autowarefoundation/autoware_launch/pull/2002),
  [29f046d2](https://github.com/autowarefoundation/autoware_launch/commit/29f046d2c76eec604a718b056d68684a60b1416d).
  Reviewed actual file patch 2026-11-22: it adds exactly the three parameter
  values and synchronized-source reference used by this local correction.
  Other updates in that PR are outside this patch. No new submission needed.
- The selected full launch exits map_based_prediction with expected [bool] got
  [not set]. Add lane_change_path_suppression defaults true/true/5.0 from the
  local provider, retaining preset overrides. This is snapshot synchronization,
  not Lyrical-only compatibility.
- All 43 original predictor cases, installed startup, two resource cases and
  both full headless launch cases pass, CPU/Cyclone DDS and Agnocast off.
  [Local patch and exact gate](JOURNAL.md#2026-11-22-phase-733--prediction-preset-parameter-synchronization).

## Planning-validator collision plugins share incompatible DebugData types

- [ ] Associate upstream: current rear-checker main still declares
  autoware::planning_validator::DebugData; the scoped planning_validator/DebugData
  PR search found no match on 2026-11-22. Not submitted. The
  [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  is related integration context, not a matching fix.
- Local source correction: ab3d1ca228e9d7f643a923e3cea95eb29f27070e.
  Universe 0.53.2 at 62a5739d4d5a34f27f6aa15702c8ff59fa4d862c,
  Ubuntu 24.04, LLVM/libc++ 21.1.8, RCR Lyrical/Cyclone DDS, Agnocast off.
- Reproducer: load both configured intersection/rear collision-checker plugins
  in the original planning validator, initialize the official sample-map pose,
  set the pinned lane route and deliver the first generated trajectory. The
  validator crashes before publishing its output. A scoped GDB prefix shows
  RearCollisionChecker::validate invoking DebugData::~DebugData and
  EgoLanelets::~EgoLanelets from the intersection library.
- Cause: both packages define autoware::planning_validator::DebugData with
  different member layouts. ELF interposition resolves the rear object's
  destructor to the intersection implementation. This is a C++ ODR violation,
  not an algorithm or ROS-version-specific behavior change.
- Fix: rename the rear checker's private structure to RearCollisionDebugData
  and update its five source/header callers. Preserve class-loader IDs,
  parameters, safety checks and algorithms. The
  [current rear declaration](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/planning_validator/autoware_planning_validator_rear_collision_checker/src/structs.hpp)
  and [intersection declaration](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/planning_validator/autoware_planning_validator_intersection_collision_checker/include/autoware/planning_validator_intersection_collision_checker/types.hpp)
  were compared directly; no link-visibility workaround is used.
- Evidence: 27 original validator/trajectory-checker cases, all seven installed
  runtime profiles, wire serialization, a joint-header/type-identity regression
  and full original-launch driving/shutdown pass. The live vehicle reaches the
  goal with 0.04 m error and stops. See the
  [exact module gate](JOURNAL.md#2026-11-22-phase-734--distinct-validator-collision-checker-debug-types).
  Upstream CMake/GCC, Humble/Jazzy and enabled Agnocast were not run.

## RViz Qt 6, TF and marker-duration caller compatibility

- [ ] Associate upstream: scoped Qt6/rviz, QEnterEvent, MarkerCommon and Lyrical
  PR searches in autoware_universe/autoware_rviz_plugins find no matching patch
  on 2026-11-22. [Universe#13620](https://github.com/autowarefoundation/autoware_universe/issues/13620)
  explicitly tracks Qt6 support for the RViz packages; it is transition context,
  not a reviewed source patch for these callers. Not submitted.
- Inputs: autoware_rviz_plugins 0.6.0 at
  b3d59795932ee08cad52de5f1981cb8ef9d6d37c, with the separately acquired datetime
  provider at c9b9aa3449a999ec2285b1421fb625e0e95b01d1; Universe 0.53.2 at
  62a5739d4d5a34f27f6aa15702c8ff59fa4d862c. Ubuntu 24.04,
  LLVM/libc++ 21.1.8, Qt 6.10.2, RViz 15.2.6 and TF 0.45.10.

| Local source commit | Package and demonstrated change |
| --- | --- |
| 36ee51a88e31d13ed7269980d939bf38e187a74b | State widgets: Qt6 enterEvent takes QEnterEvent*; preserve Qt5 QEvent* under a version guard. Replace removed zero setMargin with setContentsMargins(0,0,0,0). |
| 6886aa77133a4f2d4114cfca2af7722f98e244ff | Vehicle displays: replace removed QMatrix with QTransform for the same steering-image rotation. Also use the selected modern Ogre Overlay provider's flat header paths; retain its legacy version branch. |
| ec87c80c723cd8360cbce40701490ba0ba4a733f | Datetime panel: replace removed QString::rightRef with right for the same displayed suffix. |
| f4fe60186d6662f2a066bc09e12d434d247d258d | Planning-factor display: convert float elapsed seconds to nanoseconds for the current MarkerCommon update API. |
| 0ac0a030bf66f5514e02587858a82d1d30ae8f2d | Perception displays: the same MarkerCommon duration adaptation, plus the supported TF utility include. |
| 2630477cce6f64d72f84522996b0dbb4607741aa | Planning displays: tf2/utils.h becomes tf2/utils.hpp. |
| 884fb81425ad7b48770915e69b41fca45ca410b2 | Localization history displays: TF Quaternion.h becomes Quaternion.hpp. |

Reproducer: build the original sources against these SDK headers. Qt6 rejects
three event overrides and the removed margin/matrix/string-view APIs; current
MarkerCommon rejects float update arguments; TF no longer exports those .h
forwarders. For MarkerCommon, a templated invocability check retains the legacy
float call when accepted, otherwise duration_cast converts seconds to
nanoseconds. This avoids inventing a ROS-release threshold or changing geometry.
Current upstream state still uses QEvent*, and the perception caller still
forwards float seconds, checked directly. Ogre include-directory differences
must be reviewed against upstream CMake exports before proposing that part.

All 40 exported classes across fourteen local packages construct/destroy/unload,
and the unchanged original RViz configuration renders the official sample map,
panels and overlays with OpenGL 4.6. Per-package commands and source decisions
are recorded in JOURNAL.md; the owning pattern is in
[RViz plugin conventions](development/packages.md#rviz-plugin-packages). The original packages declare
lint only, with no omitted native/launch functional suite. Qt5 guards and legacy
marker calls preserve source intent; upstream CMake/GCC, Qt5, Humble and Jazzy
were not executed. Upstream Qt6 package-selection/CMake work remains separate
from the source callers validated by Bazel.

## RViz SignalDisplay declares an undefined private Qt slot

- [ ] Associate upstream: SignalDisplay/Lyrical scoped PR search finds no match
  on 2026-11-22. The
  [current header](https://github.com/autowarefoundation/autoware_rviz_plugins/blob/main/autoware_overlay_rviz_plugin/autoware_overlay_rviz_plugin/include/signal_display.hpp)
  still declares updateSmallOverlaySize; its implementation has no definition
  or connection for that slot. Not submitted.
- Local correction: a0d643dd910eadd2b61047aa0ebe2e3c9252c6d9,
  autoware_overlay_rviz_plugin in the same RViz 0.6.0 source snapshot above.
- Reproducer: generate/link Qt moc for SignalDisplay and load the original
  plugin. Its metacall references SignalDisplay::updateSmallOverlaySize, and
  factory loading fails with an undefined-symbol error. This is an incomplete
  class declaration, not a Lyrical-only API change.
- Fix: remove the unused private slot declaration. Retain implemented
  updateOverlaySize and all real property connections; do not add a no-op
  implementation. Its exported SignalDisplay factory now constructs/unloads and
  the original live overlay renders. The fourteen-package factory gate passes.
  Qt5 and upstream CMake were not run; no runtime behavior change is intended.

## TensorRT layer-JSON export mutates the engine configuration path

- [x] Associate with a matching upstream fix. Reviewed 2026-11-23:
  [autoware_cuda#7](https://github.com/autowarefoundation/autoware_cuda/pull/7)
  is open and makes the same copy-before-replace correction, with an original-suite
  regression. Main a5929dde0bacecae60c5f32dc34416f784a60cb4 still has the bug;
  association does not mean merged or locally validated through that PR.
  Lyrical trackers are related build context, not this runtime path bug.

Repository/package: autowarefoundation/autoware_cuda, autoware_tensorrt_common.
In [buildEngineFromOnnx](https://github.com/autowarefoundation/autoware_cuda/blob/a5929dde0bacecae60c5f32dc34416f784a60cb4/autoware_tensorrt_common/src/tensorrt_common.cpp),
`trt_config_->engine_path.replace_extension(".json")` mutates the stored path
while deriving a sidecar name. After successful setup, the public configuration
reports cache/dummy.json instead of the requested cache/dummy.engine. A caller
reusing that configuration no longer has the serialized engine's identity.
Copy the path before replacing its extension; preserve output filenames.
Local source correction: `59ad8b43`, separate from Bazel support declarations.

The standalone GPU regression fails that public-path assertion before the fix
and passes afterward. It also proves read-only model/separate-cache cold/warm
inference and rejects missing/unwritable cache parents. All thirteen original
common cases, five classifier cases and fourteen YOLOX cases pass on Ubuntu
24.04/LLVM 21.1.8, RCR Lyrical/Cyclone DDS, CUDA 13.2.2, TensorRT 10.16.1.11 and
RTX 5070 Laptop/driver 595.99.02, with zero skips. This is not Lyrical-specific.
No upstream CMake/GCC or other SDK/hardware result is claimed.
[Commands and diagnosed behavior](JOURNAL.md#2026-11-23-phase-652--preserve-the-tensorrt-engine-output-identity).

## TensorRT cached-plan header reads lack a file-length check

- [ ] Associate with a matching upstream fix. Inspected 2026-11-23:
  autoware_cuda main a5929dde0bacecae60c5f32dc34416f784a60cb4 still reads
  version offsets 24/25/26 unconditionally in validateEngine. Not submitted.

Package: autoware_tensorrt_common. A truncated cached plan reaches direct reads
past the string's size before SDK deserialization. Guard the maximum version
index first and return false, allowing the existing version-validation failure
path to rebuild the engine. No API, model or cache filename changes are needed.
This is independent of Lyrical and separate from the layer-JSON path correction.

The standalone GPU cache suite exercises a three-byte file followed by rebuild
and correct inference, and a valid-header/truncated-body file followed by clean
rejection. All eight cache cases and thirteen original common cases pass, along
with complete existing affected classifier/YOLOX/plugin suites on the retained
Phase 6.5.1 SDK/GPU profile. This identifies an out-of-range source read; no
sanitizer run or deterministic pre-fix crash is claimed. See the
[reproducer, failure contract and full gate](JOURNAL.md#2026-11-23-phase-652--preserve-the-tensorrt-engine-output-identity).

## YOLOX separates immutable model inputs from generated engine/calibration files

- [ ] Associate with a matching upstream fix. Inspected 2026-11-23: Universe
  main 8361f0ef2dd4558864f0d00d8bfb9e036c7102af still hardcodes an empty
  TrtCommonConfig engine path in the detector, couples calibration table reads
  and writes to the ONNX location, and rejects an empty image list even with a
  usable engine/table. Scoped yolox engine_path and calibration-cache PR searches
  found no match. Not submitted. Local source correction: b695d51b.

Package: autoware_tensorrt_yolox. Read-only indexed or installed model resources
cannot host generated engines/tables. Expose the common library's existing
engine-path option through detector, node and three single-node launchers. Derive
outputs from that path, retain supplied-table lookup beside ONNX, and give
calibrators optional separate input paths. Prefer generated cache reads; write
only the output path. Preserve existing empty/default behavior and append
optional arguments so callers retain source compatibility. Permit image-free
setup when an engine or supplied/generated table exists; the SDK still decides
whether a table/engine is usable. Do not rewrite table version headers.

Nine added native cases pass, including real FP16 and segmentation INT8 cold/warm
inference, supplied read-only table rebuild, cache-only reuse after image-list
removal, a read-only warm cache, build_only shutdown, all three calibrators' file
contracts and controlled handling of the pinned SDK's traffic-light calibration
failure. All fourteen original native YOLOX cases plus fixture/launcher/model
checks pass on LLVM/libc++ 21.1.8, RCR Lyrical/Cyclone DDS, CUDA 13.2.2, TensorRT
10.16.1.11, RTX 5070 Laptop/595.99.02. No skipped cases. This is a resource/cache
correctness change, not a Lyrical-only fix or a production calibration-accuracy
claim. Upstream CMake/GCC and other SDK/GPU profiles were not run.
[Reproducer, exact source pattern and limitations](JOURNAL.md#2026-11-23-phase-652--yolox-engine-paths-and-calibration-inputoutput-separation).

## YOLOX exposes a bounded TensorRT compiler-workaround setting

- [x] Associate related vendor report: [NVIDIA TensorRT#4906](https://github.com/NVIDIA/TensorRT/issues/4906),
  still open when checked 2026-11-23. Its other YOLO/Blackwell models show the
  matching Myelin signature; the identical proprietary compiler defect is not
  established by that similarity.
- [ ] Associate an AWF fix. Universe main
  8361f0ef2dd4558864f0d00d8bfb9e036c7102af does not expose
  builder_optimization_level in TrtYoloXNode; a scoped yolox/builder_optimization
  PR search found no match on 2026-11-23. Not submitted.
- Local source correction: 009b2cd7, autoware_tensorrt_yolox. This is a vendor
  compatibility workaround and source-compatible option, not a Lyrical-only fix.

A separate TensorRT/CUDA/OpenCV-only binary, with no Autoware/ROS/ament library
or cache wrapper linked, reproduces the traffic-light model's fresh MinMax INT8
failure at optimization level 3. Removing precision preference and the input
range override still fails. FP16 at level 3 succeeds. Level 0 builds/restores/runs
an INT8-enabled engine with Int8 and Half tensor formats and finite output;
peak usable traffic-light confidence is 0.917599 versus 0.35 threshold. The
pinned SDK's documented level-0 tactic policy avoids dynamic kernel generation;
this localizes the issue to the SDK optimization path without identifying the
faulty internal transform. No driver, model or SDK-version substitution is used.

Expose an optional 0..5 builder optimization level in the detector, node,
constructor, launchers and parameter schemas. Default 3 preserves all existing
profiles. Validate the full integer range before narrowing/SDK calls and apply
it through the existing public builder-config API. Keep optimization level in
the caller-owned cache identity. The complete gate passes fourteen original
YOLOX cases, eleven cache/workaround cases, four SDK diagnostic cases, one ABI
case and six Python support cases with zero native skips. It checks real
traffic-light cold/warm inference and build_only reuse at level 0, plus invalid
-1/6/INT64_MAX values and the retained level-3 error regression.

Profile: TensorRT 10.16.1.11, CUDA 13.2.2, LLVM/libc++ 21.1.8 plus pinned GNU ABI
runtime, RTX 5070 Laptop/SM12.0, driver 595.99.02. No inference-performance or
production calibration-accuracy qualification, CMake/GCC build or other hardware
profile is claimed. Lower optimization may hurt runtime performance; users must
opt in and qualify their workload. The diagnostic is available for an upstream
report; no issue/comment was posted.
[Exact inputs, source pattern, matrix and commands](JOURNAL.md#2026-11-23-phase-654--isolate-the-traffic-light-compiler-failure-and-expose-level-zero).

## TensorRT 10 convolution-profiler dimensions narrow to int

- [ ] Associate with a matching upstream fix. Inspected 2026-11-23:
  autoware_cuda main a5929dde0bacecae60c5f32dc34416f784a60cb4 still stores
  ConvLayerInfo dimensions as int. No matching fix is associated.

A standalone C++ translation unit including tensorrt_conv_calib.hpp exposes four
Clang errors in the ConvLayerInfo aggregate initializer: TensorRT 10 Dims::d is
int64_t, and narrowing its channel/spatial dimensions to int is ill-formed.
Local source correction: 8dfaaeb8. Preserve int64_t for channel, spatial, kernel and stride fields and avoid
intermediate narrowing of kernel/stride values. This is TensorRT 10 header
compatibility, not a Lyrical-specific API issue. The struct layout changes, so
rebuild consumers together.

The standalone preparer compiles after the correction with LLVM 21.1.8/TensorRT
10.16.1.11. Thirteen original common cases, eleven cache cases, fourteen original
YOLOX cases and the complete affected classifier/plugin suites pass with zero
native skips. CMake/GCC and other SDK versions were not validated.
[Observed failure and complete gate](JOURNAL.md#2026-11-23-phase-655--prepared-only-common-tensorrt-loading).

## Prepared TensorRT inference still initializes the compiler and reads ONNX

- [ ] Associate with matching upstream work. Checked 2026-11-23:
  autoware_cuda main a5929dde0bacecae60c5f32dc34416f784a60cb4 initializes the
  builder/parser unconditionally; Universe main
  8361f0ef2dd4558864f0d00d8bfb9e036c7102af still prepares engines through the
  YOLOX node's build_only path. No matching fix is associated.

A valid cached plan does not by itself make the original inference startup
independent of ONNX or compiler initialization: the common constructor parses
ONNX before setup() selects the plan. This blocks an explicit prepared-engine
contract and starting inference with model input resources omitted.

The experiment adds allow_engine_build=false to common configuration, restores
engine/context directly and reads metadata from the engine. Missing/incompatible
plans or IO/profile mismatch fail without regeneration. Existing common callers
retain generation by default. Local common correction: 8dfaaeb8. The YOLOX setup
is shared with a standalone prepare_engine CLI that does not construct a ROS
node/executor; normal inference can then avoid compiler/calibration setup.
Local YOLOX source correction: 2359177e. This branch chooses prepared-only node startup by default, with an explicit
allow_engine_build=true development fallback and compatible build_only behavior.
That default is a deployment policy decision, not a necessary upstream API break.

The complete gates pass thirteen original common and eleven cache cases,
fourteen original YOLOX and fifteen cache/calibration/preparation cases, five
classifier and twenty plugin cases, the ABI case and six Python support cases.
They include actual FP16 and fresh MinMax INT8 level-0 standalone preparation,
ONNX-free inference, prepared segmentation INT8, read-only caches, missing-plan
failure, label mismatch rejection, and original end-to-end ROS publications.
No native failures/errors/skips occur on the retained Phase 6.5.4 profile.

The libraries still link compiler/parser code and retain SDK builder resources;
this is functional startup separation, not an inference-only package. Cache
identity/publication, production accuracy/performance, other hardware/SDKs and
CMake/GCC are not qualified here. No upstream issue/PR was submitted.
[Common contract](JOURNAL.md#2026-11-23-phase-655--prepared-only-common-tensorrt-loading);
[consumer/tool pattern and reproduction](JOURNAL.md#2026-11-23-phase-655--standalone-yolox-preparation-and-prepared-engine-startup).

## Radar filter tests initialize the default ROS context twice

- [ ] Associate with a matching upstream fix. Checked 2026-11-23: Universe's
  noise/threshold suites each initialize the context in their original driver
  and again in their test body. A scoped radar/rclcpp/init PR search finds no
  matching association. No upstream submission is made.

Packages: autoware_radar_tracks_noise_filter and autoware_radar_threshold_filter.
Local source correction: 9a8c69df.
Each complete original two-file target throws 'context is already initialized'
before reaching its assertions. Remove the body initialization only; retain the
original main, context shutdown, files and all assertions. This is a test-lifetime
bug, not a Lyrical API change or a reason to replace/drop the original driver.
Both original cases and both added real-topic/parameter/header cases pass with
Cyclone DDS, ENABLE_AGNOCAST=0, Ubuntu 24.04 and LLVM/libc++ 21.1.8. Older ROS,
CMake and GCC gates were not run. See the
[reproducer and complete module gates](JOURNAL.md#2026-11-23-phase-91--radar-track-crossing-noise-filter).

## Static radar filter needs current Message Filters headers and QoS

- [ ] Associate with a matching upstream change. Checked 2026-11-23: current
  Universe main retains subscriber.h/approximate_time.h/synchronizer.h and
  passes raw rmw_qos_profile_t to subscribe. The targeted Lyrical/message_filters
  PR search finds none. The broader autoware#7404 and universe#13590 trackers
  are related compatibility context, not matching patches.

Local source correction: af93a61e.
Package: autoware_radar_static_pointcloud_filter. Message Filters 7.4.2 no longer
exports these .h forwarding headers or the old raw-QoS subscription overload.
Use the corresponding .hpp headers and pass the existing SensorDataQoS object
without extracting its rmw profile. Preserve queue depth/reliability and the
synchronization algorithm. This is the same API transition documented for the
[local pointcloud converter](#local-tier-iv-pointcloud-converter-needs-current-ros-filter-apis),
now required by this concrete consumer. All component/executable/index targets
build, and all three real radar/odometry/TF cases pass on the Lyrical/Cyclone,
LLVM/libc++ 21.1.8 profile. Older-ROS/CMake compatibility is not claimed.
[Compile failure, source pattern and gate](JOURNAL.md#2026-11-23-phase-91--static-radar-point-cloud-filtering).

## Static radar filtering discards the transformed velocity

- [ ] Associate with a matching upstream fix. Checked 2026-11-23:
  [current helper](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_radar_static_pointcloud_filter/src/radar_static_pointcloud_filter_node.cpp)
  still returns velocity_stamped.vector after filling transformed_velocity_stamped.
  [Universe#10350](https://github.com/autowarefoundation/autoware_universe/pull/10350)
  changes lookup timestamp/null handling; its actual patch does not fix this
  return. No matching fix is associated and no upstream submission is made.

Local source correction: af93a61e.
The helper's TF rotation is computed and discarded, so ego-x compensation uses
sensor coordinates for a rotated radar. Return transformed_velocity_stamped.vector;
retain the existing x-velocity threshold algorithm. A real synchronized ROS test
uses sensor yaw +90 degrees, sensor-y velocity +5 m/s and ego body-x +5 m/s:
the transformed velocity is -5 m/s body-x, and the return should be stationary.
Before correction it is incorrectly published in the dynamic partition; after
correction it is stationary. Identity-frame partition/header and live tolerance
checks also pass. All three native cases execute without failures/errors/skips.
This is a frame-conversion defect independent of Lyrical. It is not a production
radar-accuracy qualification or an older-ROS/GCC/CMake result.
[Numeric setup and complete module gate](JOURNAL.md#2026-11-23-phase-91--static-radar-point-cloud-filtering).

## Radar fusion needs the current Message Filters API

- [ ] Associate with a matching upstream change. Checked 2026-11-23: current
  [fusion header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_radar_fusion_to_detected_object/src/include/node.hpp)
  and node retain .h Message Filters includes and raw rmw QoS subscribe arguments.
  Targeted fusion/Lyrical and message_filters/Lyrical PR searches find no match;
  [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
  is related tracking scope.

Local source correction: 52ada3cb.
Package: autoware_radar_fusion_to_detected_object. The component's new Bazel
build fails on subscriber.h with Message Filters 7.4.2. Use .hpp counterparts
and pass reliable depth-one rclcpp::QoS directly; preserve synchronization and
fusion behavior. This is the same API transition as the static radar filter
above. The complete component/executable/index build and six estimator plus two
synchronized ROS cases pass on Lyrical/Cyclone with LLVM/libc++ 21.1.8, zero skips.
[Reproduction and verification](JOURNAL.md#2026-11-23-phase-92--radar-fusion-into-detected-objects).

## Radar tracker model sources require standard-library includes

- [ ] Associate with a matching upstream change. Checked 2026-11-23: current
  [constant-turn-rate source](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_radar_object_tracker/src/tracker/model/constant_turn_rate_motion_tracker.cpp)
  retains bits/stdc++.h; the scoped tracker/stdc++.h PR search finds no match.

Local source correction: 9df2c12c.
Package: autoware_radar_object_tracker. Both model translation units use GNU's
bits/stdc++.h and fail to compile with LLVM/libc++. Replace it with cmath and
numeric, retaining the model equations and APIs. This is standard C++ portability,
not a Lyrical-specific behavior change. Complete component/executable/index
builds, four original lanelet cases and four ROS cases covering both motion
models/publication modes pass with LLVM/libc++ 21.1.8 and Lyrical/Cyclone DDS,
zero skips. [Reproduction and verification](JOURNAL.md#2026-11-23-phase-92--radar-object-tracking).

## Imported glog signal test formats its thread ID incorrectly

- [x] Associated upstream behavior: checked 2026-11-23,
  [glog v0.7.1](https://github.com/google/glog/blob/v0.7.1/src/signalhandler_unittest.cc)
  formats std::this_thread::get_id through a stream. This supersedes the older
  formatting path; it is related corrected behavior, not an identical patch or
  an AWF PR association.

Local source correction: 4108604f.
The local external glog 0.6.0 signal test prints pthread_self using 0x%px. On
userspace printf, %p already includes the prefix and the trailing x is literal,
so the original shell driver compares TID 0x0x...x with the actual 0x... and
fails. Replace the test format with %p. No library implementation changes.
All 15 native targets, including the complete original signal shell driver,
pass with LLVM/libc++ 21.1.8 after the required native build features/drivers
are prepared. [Reproduction and setup](JOURNAL.md#2026-11-23-phase-93--local-glog-prerequisite).

## Retained command-source header needs its own cstdint dependency

- [x] Upstream status associated: checked 2026-11-23, merged
  [Universe#13540](https://github.com/autowarefoundation/autoware_universe/pull/13540)
  removed the command-mode packages in favor of driving_mode_manager. This is
  removal, not a matching include fix; no forward patch proposal is needed.

Local source correction: 1c0b1748.
Package: autoware_command_mode_types in the retained snapshot. Compiling
sources.hpp before any other header fails because uint16_t is undeclared.
Include cstdint directly, as modes.hpp already does. Preserve the numeric and
namespace contracts. Both standalone-header translation units and two ID-domain
consumer cases pass with LLVM/libc++ 21.1.8. This is header self-containment,
not a Lyrical-specific API or system-behavior change.
[Reproduction and scope](JOURNAL.md#2026-11-23-phase-93--command-modesource-type-headers).

## PCL voxel representatives omit filtered points and retain stale search indices

- [ ] Associate with matching upstream fixes. Checked 2026-11-23:
  [current implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_pcl_extensions/include/autoware/pcl_extensions/voxel_grid_nearest_centroid_impl.hpp)
  still appends leaf points only in the unfiltered branch and reserves/appends
  search indices without clearing them. Scoped extension/centroid PR search
  finds no match.

Local source correction: 3869e259.
Package: autoware_pcl_extensions. Setting a field limit reaches representative
selection with an empty leaf point vector and throws. Reusing a searchable filter
for a changed voxel grid maps new nearest/radius-search results to old leaves.
Retain accepted points in the field-limited branch and clear the search-index
vector when clearing leaves. Six compiled-library cases pass on LLVM/libc++
21.1.8 with the selected PCL SDK; the two regressions fail before the fix. No
algorithm/type/API change or sensor-accuracy claim is made.
[Reproduction and gate](JOURNAL.md#2026-11-23-phase-94--pcl-voxel-extensions).

## Managed TF Eigen conversions must normalize accepted quaternions

- [ ] Associate with a matching upstream correction. Checked 2026-11-23:
  [current implementation](https://github.com/autowarefoundation/managed_transform_buffer/blob/main/managed_transform_buffer/src/managed_transform_buffer.cpp)
  constructs four Eigen quaternions without normalization; a scoped quaternion
  PR search finds no match.

Package: managed_transform_buffer. The optimized static cache can return a
rounded quaternion accepted within tf2's normalization tolerance. Matrix/affine
conversion then assumes a unit quaternion and produces a non-rigid rotation,
unlike tf2's conversion. Normalize each float/double Eigen path. A public API
regression fails on all four forms before the fix (matrix error about 0.022509).
All 12 original buffer cases and both external cases pass with Cyclone/RCLCPP
and Agnocast-only behavior; all 25 unchanged preprocessor distortion cases pass,
including seven that failed before normalization. No tolerance changes or skips.
Local source correction: 05309f1d.
This is transform correctness, not a Lyrical-only API change.
[Reproduction and gates](JOURNAL.md#2026-11-23-phase-94--managed-transform-buffer).

## CPU voxel filtering accepts invalid coordinates and scales TF by intensity

- [x] Transform correction associated with open
  [Universe#13398](https://github.com/autowarefoundation/autoware_universe/pull/13398),
  checked 2026-11-23. The local xyz/homogeneous-coordinate correction matches
  its actual one-file patch. It is not merged into main; its reported tests
  are not local verification evidence.
- [ ] Associate the finite-coordinate correction. Current
  [implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_pointcloud_preprocessor/src/downsample_filter/faster_voxel_grid_downsample_filter.cpp)
  still uses a comma instead of &&. Scoped faster-voxel and voxel/finite searches
  find no matching PR; #13398 does not cover this predicate.

Package: autoware_pointcloud_preprocessor. Public helper regressions show an
extra non-finite voxel and translation scaled by mean intensity: x=200.5 rather
than 10.5 for a 10-unit translation at intensity 20. Require all xyz coordinates
to be finite before indexing; apply homogeneous TF with w=1 and retain intensity.
The transform regression also checks rotation. These are algorithm defects,
not Lyrical API changes. Both regressions and the complete selected RCLCPP module gate pass.
Local source correction: e7221ecc.
[Reproduction](JOURNAL.md#2026-11-23-phase-94--cpu-point-cloud-preprocessor).

## Point-cloud filters need current message-filter and PCL headers/APIs

- [ ] Associate with a matching upstream compatibility change. Checked
  2026-11-23: current
  [filter header](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_pointcloud_preprocessor/include/autoware/pointcloud_preprocessor/filter.hpp)
  retains legacy .h includes and the two-argument Subscriber template; current
  [source](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_pointcloud_preprocessor/src/filter.cpp)
  uses pcl/io/io.h and raw QoS profiles. Scoped pointcloud/Lyrical,
  message_filters and literal PCL-header PR searches found no matching fix.
  [Universe#13331](https://github.com/autowarefoundation/autoware_universe/pull/13331)
  is the related FilterBase feature. The broader
  [AWF transition](https://github.com/autowarefoundation/autoware/issues/7404)
  and [core tracker](https://github.com/autowarefoundation/autoware_core/issues/1538)
  were rechecked; none is local test evidence.

Package: autoware_pointcloud_preprocessor. The selected Lyrical/PCL SDK fails
on removed message-filter .h names, the Subscriber template and pcl/io/io.h.
Use canonical .hpp message-filter headers and pcl/common/io.h. Select the
one-argument RCLCPP subscriber and QoS-object API for rclcpp major 32+, while
retaining older template/profile branches and the wrapper's profile API.
The selected full RCLCPP module gate passes;
older distributions are not locally qualified.
Local source correction: e7221ecc.
[Reproduction](JOURNAL.md#2026-11-23-phase-94--cpu-point-cloud-preprocessor).

## Concatenator collectors keep their parent node alive

- [ ] Associate with an upstream issue or PR for the ownership cycle. The
  local 0.53.2 characterization fixture identifies the cycle in its teardown
  comment. Upstream fix association remains open.

In autoware_pointcloud_preprocessor, the node owns its cloud collectors and
each collector holds a shared pointer to the node. Removing the component from
an executor can therefore retain subscriptions and ROS graph resources. On
native x86_64 with Lyrical, the original characterization executable eventually
failed to create a new ROS node during repeated load and teardown. The
collector can keep a weak pointer and acquire the parent for the duration of
a callback. With the independent IPC route-length correction, all 56 original
cases passed on standalone Agnocast and Cyclone DDS. Local ownership fix
`a36327dda`. [Reproduction](JOURNAL.md#phase-9242--release-the-concatenators-node-on-teardown).

## Concatenation tests assume an unspecified sensor-cloud row order

- [x] Associated with merged
  [Universe#13619](https://github.com/autowarefoundation/autoware_universe/pull/13619),
  checked 2026-11-23. Its actual test-only diff matches the observed failure;
  the local original-test correction follows that patch.

Package: autoware_pointcloud_preprocessor. Six Python scenarios fail with correct
point coordinates because unordered-map iteration changes sensor-cloud order.
Use the upstream fixture-specific rounded y/z ordering and assert_allclose;
retain all counts, scenarios and numerical tolerances. This is test portability,
not a Lyrical API change or a production ordering requirement. All eight original
scenarios and three external assertion checks pass in the local Cyclone/RCLCPP
gate. The merged PR's reported checks are not substituted for this local result.
Local source correction: e7221ecc.
[Reproduction](JOURNAL.md#2026-11-23-phase-94--cpu-point-cloud-preprocessor).

## IMU measurement and bias transforms request the inverse rotation

- [ ] Associate with a matching upstream correction. Checked 2026-11-23:
  current [correction source](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_imu_corrector/src/imu_corrector_core.cpp)
  and [estimator source](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_imu_corrector/src/gyro_bias_estimator.cpp)
  retain all three reversed sensor/base lookups. Scoped imu_corrector/transform
  searches find historical feature/refactor work, not this correction;
  [Universe#2360](https://github.com/autowarefoundation/autoware_universe/pull/2360)
  is the related base-frame output feature. The scoped Lyrical search finds none.

Package: autoware_imu_corrector. A +90-degree static sensor mounting rotates
corrected acceleration and angular velocity by -90 degrees instead. The utility
listener forwards its from/to arguments to tf2 lookupTransform(target, source).
Swap the correction and estimator sensor-to-base calls and the estimator's
base-to-sensor bias call. Preserve the already-correct pose lookup and shared
helper API. Independent forward/inverse assertions prevent two wrong rotations
from cancelling in a round trip. These are measurement defects, not Lyrical API
changes. All nine original cases and two added cases pass with Cyclone/RCLCPP;
the two added cases also pass with Agnocast-only execution and heap-hook preload,
zero failures/errors/skips. Original tests/tolerances remain unchanged.
Local source correction: 8ab8007f.
[Reproduction and commands](JOURNAL.md#2026-11-23-phase-94--imu-correction-and-gyro-estimation).

## Cluster merger needs current Message Filters headers and QoS

- [ ] Associate with a matching upstream compatibility change. Checked
  2026-11-23: current [header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_cluster_merger/src/cluster_merger_node.hpp)
  retains removed .h Message Filters names, and current
  [source](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_cluster_merger/src/cluster_merger_node.cpp)
  constructs subscribers with raw profiles. Scoped cluster-merger PR results
  contain no matching correction; AWF #7404/core #1538 are related trackers.

Package: autoware_cluster_merger. Lyrical compilation first fails on the removed
headers, then on the Subscriber QoS argument. Use .hpp headers and the QoS-object
API for rclcpp major 32+, retaining the older profile branch and identical
reliable depth-one semantics. All three original ROS cases and both external
frame/payload cases pass with Cyclone/RCLCPP, zero failures/errors/skips.
Older distributions are not locally qualified.
Local source correction: 5b7ef54a.
[Reproduction](JOURNAL.md#2026-11-23-phase-95--cluster-merger).

## Cluster merger labels transformed objects with their original frame

- [ ] Associate with a matching upstream correction. Checked 2026-11-23:
  current [implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_cluster_merger/src/cluster_merger_node.cpp)
  still copies the original first input's header after transforming its features.
  The scoped cluster-merger PR search has no matching fix.

Package: autoware_cluster_merger. A rotated/translated first input yields correct
base_link coordinates but a sensor-frame header. Copy transformed_objects0.header,
which already carries the target frame and original stamp. The external identity
case passes before the fix; the transformed-frame assertion fails before and
passes after. The full module gate passes as described above. This is message
frame correctness, not a Lyrical API change.
Local source correction: 5b7ef54a.
[Reproduction](JOURNAL.md#2026-11-23-phase-95--cluster-merger).

## Ground scan constants and an unused RANSAC test include limit portability

- [ ] Associate portable scan constants with a matching upstream correction.
  Checked 2026-11-23: current [grid header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_ground_segmentation/src/scan_ground_filter/grid.hpp)
  retains M_PIf/M_PI_2f/M_PI_4f. Scoped macro and ground/Clang/Lyrical PR searches
  find no matching fix. AWF #7404/core #1538 are related distribution trackers.
- [ ] Associate removal of the unused test header. Checked 2026-11-24: current
  [RANSAC test](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_ground_segmentation/test/test_ransac_ground_filter.cpp)
  still includes experimental/random without using it; scoped literal-header and
  RANSAC/random PR searches find no matching change.

Package: autoware_ground_segmentation. The selected LLVM/libc++ toolchain and
Linux ABI headers fail compilation on newer GNU float-pi macros and the unused
experimental library header. Cast the available double pi constants explicitly
to float, preserving C++17 compatibility and float precision. Remove only the
unused test include. All three original PCD cases and both added scan modes pass
with Cyclone/RCLCPP; both added modes also pass Agnocast-only with heap-hook
preload, zero failures/errors/skips. Original test bodies and tolerances remain
unchanged. These are C-library/libc++ portability findings, not new ROS APIs.
Local source correction: 88ba0fda.
[Reproduction](JOURNAL.md#2026-11-24-phase-95--ground-segmentation).

## Occupancy-grid outlier subscriptions need current Message Filters APIs

- [ ] Associate with a matching compatibility correction. Checked 2026-11-24:
  current [header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_occupancy_grid_map_outlier_filter/src/occupancy_grid_map_outlier_filter_node.hpp)
  retains removed .h Message Filters names, and current
  [implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_occupancy_grid_map_outlier_filter/src/occupancy_grid_map_outlier_filter_node.cpp)
  uses raw QoS profiles. Scoped package/Message Filters searches find no matching
  change; AWF #7404/core #1538 are related distribution trackers.

Package: autoware_occupancy_grid_map_outlier_filter. Use canonical .hpp includes
and rclcpp-major-32+ QoS objects, preserving the earlier profile API and existing
best-effort cloud/reliable map policies. The full module builds and both external
radius/synchronization/frame/payload scenarios pass with Cyclone/RCLCPP, zero
failures/errors/skips. Older distributions are not locally qualified.
Local source correction: 398695f2.
[Reproduction](JOURNAL.md#2026-11-24-phase-95--occupancy-grid-outlier-filtering).

## Radius-disabled occupancy filtering appends fabricated zero points

- [ ] Associate with a matching upstream correction. Checked 2026-11-24:
  current [radius-disabled branch](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_occupancy_grid_map_outlier_filter/src/occupancy_grid_map_outlier_filter_node.cpp)
  leaves the preallocated filtered_low_confidence_pc buffer untouched before
  concatenating it. The scoped package PR search finds no matching fix.

Package: autoware_occupancy_grid_map_outlier_filter. A six-point fixture emits a
point with intensity ID zero, absent from every input, when radius filtering is
disabled. Low-confidence points are copied to outliers while their preallocated
retained buffer still contains zeros. Clear that retained buffer and copy the
actual outlier vector without indexing an empty vector. Use vector::insert for
concatenation so the now-empty retained cloud is appended safely. Preserve the original
occupancy-only discard policy. Both radius profiles pass the complete module
gate afterward; the enabled-radius scenario already passes before the fix.
This is output-data correctness, not Lyrical compatibility.
Local source correction: 398695f2.
[Reproduction](JOURNAL.md#2026-11-24-phase-95--occupancy-grid-outlier-filtering).

### Image-object locator uses removed Message Filters header aliases

Local source fix: `ad53a176e`.

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-24: current
  [locator header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_image_object_locator/src/bbox_object_locator_node.hpp)
  retains subscriber.h, sync_policies/approximate_time.h and synchronizer.h.
  Scoped `is:pr image_object_locator message_filters` search finds no matching
  PR. [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
  remains the general Lyrical tracker, not a specific association.
- Scope: local Universe snapshot, image locator, LLVM 21.1.8/libc++, Lyrical
  RCR/Cyclone DDS. The module command in the Phase 9.6 image-locator journal
  fails compiling bbox_object_locator_node.cpp: message_filters/subscriber.h
  is absent. Use canonical .hpp names for all three Message Filters includes.
  No implementation, synchronization or QoS behavior changes.
- Verification: complete component/executable/index/resources build and both
  added ROS projection/truncation cases pass. No original functional tests
  exist. Older ROS and upstream CMake builds were not run. This is a separate
  source compatibility commit; no upstream submission is claimed.

### Compare-map tests leave the global ROS context active

Local source test fix: `b470cfbcf`.

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-24: current
  [distance-filter test](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_compare_map_segmentation/test/test_distance_based_compare_map_filter.cpp)
  still has init without shutdown; scoped `compare_map_segmentation shutdown`
  PR search finds no matching fix. Lyrical tracker
  [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
  is general transition context, not this test correction.
- Local scope: all four compare-map original ROS cases, LLVM 21.1.8/libc++,
  Lyrical RCR/Cyclone DDS. Assertions pass but normal test processes segfault
  during logging shutdown; GDB identifies spdlog registry access from
  rcl_logging_external_shutdown during global-context destruction.
- Call rclcpp::shutdown at each case's end, preserving assertions. All four
  normal test binaries then pass and exit cleanly. The complete module gate
  also passes ten new static/dynamic/elevation/lanelet scenarios. Reproducer
  and exact command are in the Phase 9.5 map-comparison journal. No upstream
  CMake or older ROS validation is claimed.

### Dynamic map indexing and lanelet sampling lose valid map coverage

Local source fix: `e4ec802d2`.

- [ ] Associate with matching fixes. Reviewed 2026-11-24: current main retains
  the erroneous array dimensions/empty placeholders in
  [voxel_grid_map_loader.hpp](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_compare_map_segmentation/include/autoware/compare_map_segmentation/voxel_grid_map_loader.hpp),
  reversed neighbor guard, omitted origin remainders in both KD-tree overrides,
  unsquared threshold in the distance-only dynamic path, and integer division
  in lanelet sampling. Searches for compare_map dynamic, map_grids,
  DistanceBasedDynamicMapLoader and lanelet_elevation_filter find no matching
  correction. [universe#11289](https://github.com/autowarefoundation/autoware_universe/pull/11289)
  introduces the lanelet code including that integer division (actual files
  reviewed); it is related feature history, not a fix association.
- Scope: local autoware_compare_map_segmentation, LLVM 21.1.8/libc++,
  Lyrical RCR/Cyclone DDS. A real differential-map service supplies 10 m cells
  with min x/y -5. Array sizing mixes cell counts with metres and fails with
  vector bounds errors; KD-tree overrides additionally omit the grid-origin
  offsets, so they miss loaded cells. Use counts on both axes, null unloaded
  entries and a null-neighbor guard; initialize the same offsets as the base.
- Compare squared nearest-neighbor distances with threshold squared. The new
  0.6 m/0.5 m case rejects the prior over-removal policy. The shifted/sparse
  fixture also checks unloaded and boundary-neighbor cells through all four
  dynamic algorithms and their static counterparts.
- Sampling a multi-metre line with 1/num_samples makes every interpolation
  fraction zero. Use floating-point division; a nonempty LaneletMapBin fixture
  then retains a ground point in the middle of the road and rejects a high
  point and a point outside coverage.
- The complete module command in the Phase 9.5 map-comparison journal passes
  all four original cases and ten added cases, with no source-test assertions
  removed or weakened. These are algorithm/unit corrections independent of
  Bazel and Lyrical, not claims of an older ROS/CMake verification or submission.

### Object validators need Lyrical Message Filters headers and QoS objects

Local source fix: `f066695ec`.

- [ ] Associate with a matching upstream fix. Reviewed 2026-11-24: current
  [occupancy validator](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_detected_object_validation/src/occupancy_grid_map/occupancy_grid_map_validator.cpp)
  and obstacle-cloud source still use raw QoS profiles; both headers retain
  removed Message Filters .h aliases. Scoped detected_object_validation PR
  searches for Lyrical and message_filters find no matching fix.
  [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
  is the general transition tracker, not a specific association.
- Reproduce with the complete validation-module command in the Phase 9.5 journal,
  LLVM 21.1.8/libc++, Lyrical RCR/Cyclone DDS. Initial compilation fails on
  message_filters/subscriber.h. Use .hpp includes in both validator headers;
  select QoS-object subscriptions on rclcpp-major-32+, preserving older raw
  profiles and the existing reliable/best-effort queue choices.
- All twelve original cases and five new occupancy/cloud/lanelet cases pass;
  both added wrapper lanelet cases also pass Agnocast-only with heaphook.
  No implementation/threshold/test-assertion change or older ROS/CMake run is
  claimed. The plain occupancy/cloud nodes remain ROS subscriptions; only the
  lanelet classes support Agnocast-only execution. No upstream submission made.

### Shape-estimation original tests use removed TF2 headers

Local source fix: `487efbeb1`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-24: the
  [current corrector test](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_shape_estimation/test/test_corrector_utils.cpp)
  retains Quaternion.h and utils.h; a scoped shape/Lyrical PR search finds no
  matching fix. [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
  remains the general tracker.
- Reproduce with the Phase 9.5 shape CPU gate in JOURNAL.md, Lyrical and the
  pinned LLVM/libc++ toolchain: compilation fails on tf2/LinearMath/Quaternion.h.
  Use the .hpp headers for both TF2 includes. No assertions or implementation
  behavior change. All original shape cases and the added geometry transport
  check pass after the fix. Older ROS/CMake execution is not claimed.

### Euclidean clustering portability and semantic-cloud layout

Local source fix: `d35185207`.

- [ ] Associate the standard-random fixture fix with upstream. Checked 2026-11-24:
  [current voxel test](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_euclidean_cluster/test/test_voxel_grid_based_euclidean_cluster.cpp)
  retains experimental/random; scoped module/header PR search finds no fix.
  LLVM 21.1.8/libc++ fails compilation because that experimental header is absent.
  Use std::mt19937 and std::uniform_int_distribution<int>(0,30), preserving the
  inclusive range and every assertion; seed the test fixture for repeatability.
- [ ] Associate padded semantic output with upstream. Checked 2026-11-24:
  [current semantic implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_euclidean_cluster/lib/label_based_euclidean_cluster.cpp)
  still calls pcl::toROSMsg for segments; scoped module/padding PR search finds
  no matching fix. The Lyrical/libexpected PR
  [#13622](https://github.com/autowarefoundation/autoware_universe/pull/13622)
  concerns expected headers/dependency selection, not either correction here.
  [AWF #7404](https://github.com/autowarefoundation/autoware/issues/7404) is the
  general distribution tracker, not a matching fix association.

Reproduce with the complete Phase 9.5 clustering gate in JOURNAL.md. The existing
SemanticNonObjectLabelsAreOutputAsSegments case fails fields/stride/raw-data
comparisons: PointXYZCPE input is 24 bytes, but current pcl_conversions explicitly
requests padding removal on PCL >=1.14.1, producing 21 bytes and moving probability/
entropy fields. The same package's input checker requires the padded layout, so
its own output cannot be consumed again. Use pcl::toPCLPointCloud2's default padded
conversion and pcl_conversions::moveFromPCL. This keeps the original assertions
and standard older-PCL conversion overload; no weakened test or message schema
change. Both fixes pass all 27 original cases and three added nonempty node
transport cases with Cyclone/RCLCPP; enabled mixed/Agnocast-only profiles are
recorded in the journal. No older ROS/CMake verification or upstream submission
is claimed.

### Tracker-based division overwrites the best object's pose

Local source fix: `8af19de1b`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-24: the
  [current optimizer](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_detection_by_tracker/src/detection_by_tracker_node.cpp)
  still writes each candidate's shape/pose directly into the saved best object.
  Scoped highest/IoU PR searches find related work, not a correction:
  [#12965](https://github.com/autowarefoundation/autoware_universe/pull/12965)
  isolates callbacks, [#9148](https://github.com/autowarefoundation/autoware_universe/pull/9148)
  adds reference poses, and [#475](https://github.com/autowarefoundation/autoware_universe/pull/475)
  assigns IoU-based confidence. Their actual diffs do not preserve the best
  candidate against later lower-scoring clusters.

Reproduce with detection_by_tracker_transport_test in the Phase 9.5 journal.
Two dense CAR-sized clouds centred at x=10 and x=20 are carried in one wide
initial detection. Track either CAR independently. Before the correction, the
second selection reports x=10 instead of x=20 and existence_probability=0,
although a high-IoU candidate was found. Each estimate overwrites the best
object's shape/pose; only its feature cloud and score are protected by the
higher-IoU condition. Estimate into a fresh candidate and copy its object into
the saved best only when its score improves. Thresholds, reference correction,
iteration policy and confidence calculation remain unchanged.

All four added nearest-sample/no-tracker/merge/divide cases pass with Cyclone/
RCLCPP and ROS-aware Agnocast plus heaphook. Division checks both target
positions; original package has no functional suite. Required utility and
clustering suites pass too. This is geometry/candidate-state correctness,
independent of ROS distribution; no upstream submission or full-system replay
is claimed.

### Traffic-light category merger needs current Message Filters APIs

Local source fix: `5bc4849f9`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [node header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_category_merger/src/traffic_light_category_merger_node.hpp)
  retains removed .h includes and the
  [constructor](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_category_merger/src/traffic_light_category_merger_node.cpp)
  passes raw QoS profiles. A repository-scoped Lyrical/message_filters PR search
  finds no matching change. [AWF #7404](https://github.com/autowarefoundation/autoware/issues/7404)
  is the general distribution tracker, not a matching fix association.

Reproduce with the complete category-merger module gate in the Phase 9.7 journal.
Compilation fails on message_filters/subscriber.h in the pinned Lyrical SDK.
Use subscriber/synchronizer/ApproximateTime .hpp headers and the QoS-object
constructor on rclcpp major 32+, retaining raw-profile initialization on older
versions. Keep reliable depth-one input queues, sync queue ten and output policy.
All five original merge cases and both original synchronized node cases pass;
no test assertions or merge semantics change. Only the Lyrical branch is
executed here; no older ROS/CMake run or upstream submission is claimed.

### Traffic-light selector's four-stream Message Filters compatibility

Local source fix: `bf9734dce`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_selector/src/traffic_light_selector_node.hpp)
  retains .h aliases; the
  [node constructor](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_selector/src/traffic_light_selector_node.cpp)
  passes raw QoS profiles. The repository-scoped Lyrical/message_filters PR
  search recorded for the category merger finds no matching change.

The complete selector gate in JOURNAL.md fails to compile every node consumer
at subscriber.h. Apply the same .hpp / rclcpp-major-32+ QoS-object pattern as the
category merger, preserving the older constructor branch. Three ROI streams
remain reliable depth one; camera info remains SensorDataQoS best effort.
All 23 original cases and a new nonempty four-stream pub/sub case pass with
Cyclone/RCLCPP, with no assertion changes. Only Lyrical is executed; no older
ROS/CMake run or upstream submission is claimed.

### Map-based traffic-light detector retains removed TF2 aliases

Local source fix: `330819ef8`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [public header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_map_based_detector/include/autoware/traffic_light_map_based_detector/traffic_light_map_based_detector.hpp)
  and [core test](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_map_based_detector/test/test_traffic_light_map_based_detector.cpp)
  include buffer_core.h; the
  [implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_map_based_detector/src/traffic_light_map_based_detector.cpp)
  includes exceptions.h. Scoped map-based-detector/Lyrical and literal
  buffer_core.h PR searches find no matching correction. AWF #7404 remains
  the general transition tracker.

The complete Phase 9.7 map-detector gate in JOURNAL.md fails compilation on both
removed TF2 aliases with the pinned Lyrical SDK. Use buffer_core.hpp in the public
header and original test, and exceptions.hpp in the implementation. No assertions,
geometry, time-window or exception-handling behavior changes. All 24 original
cases pass, including real map/camera publication with delayed TF interpolation.
No older ROS/CMake execution or upstream submission is claimed.

### Multi-camera intersection test assumes unordered iteration order

Local source-test fix: `62cd5e70a`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: the current
  [signal validator test](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_multi_camera_fusion/test/test_signal_validator.cpp)
  retains the vector-order assertion. A scoped multi_camera_fusion/unordered PR
  search finds no matching change.

The Phase 9.7 complete core suite fails only
CheckConflict.RedCircleMultipleArrows_RedCircleMultipleArrows_ArrowMismatch:
libc++ iterates the unordered SignalLUT intersection differently from the expected
vector. Sort copies in this assertion before comparison; keep multiplicity and
conflict-type checks. All 94 original core cases and the original node case pass,
without altering production fusion behavior. This is test portability, not a
Lyrical runtime fix; no upstream submission is claimed.

### Recognition text markers use physical IDs for group messages

Local source fix: `f4c4b8e4c`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/common/autoware_traffic_light_recognition_marker_publisher/src/traffic_light_recognition_marker_publisher.cpp)
  stores physical linestring IDs but reads traffic_light_group_id; the
  [header](https://github.com/autowarefoundation/autoware_universe/blob/main/common/autoware_traffic_light_recognition_marker_publisher/src/traffic_light_recognition_marker_publisher.hpp)
  retains an int32-to-single-pose cache. A repository-scoped PR search for
  recognition_marker_publisher finds no matching change.

Reproduce with the complete marker gate in the Phase 9.7 journal: a real map with
64-bit group ID, two distinct physical housing IDs and two signal elements
produces zero rather than four markers. Key by lanelet::Id regulatory ID and
store a vector of poses per group; draw each element at each housing. Clear
cached poses when receiving a replacement map. All three new ROS cases pass,
including no-map suppression, exact marker payload and map replacement. The
package has no original functional suite. This is message/map correctness,
independent of Lyrical; no upstream submission is claimed.

### ROI visualization needs current Message Filters subscription APIs

Local source fix: `3ea19c7a7`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [ROI node header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_visualization/src/traffic_light_roi_visualizer/roi_visualizer_node.hpp)
  retains .h aliases; the
  [implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_visualization/src/traffic_light_roi_visualizer/roi_visualizer_node.cpp)
  passes raw QoS profiles to Message Filters. A scoped traffic_light_visualization/
  Lyrical PR search finds no matching correction; AWF #7404 is the general tracker.

The complete Phase 9.7 visualization gate fails to compile at subscriber.h.
Use .hpp headers and reliable depth-one QoS objects on rclcpp major 32+, retaining
raw profiles on older versions. Preserve image-transport calls, which remain
supported, lazy subscription, sensor-data image QoS and synchronization. All 63
original cases pass without assertion changes, including both image publication
modes and map-node behavior; a new map peer also passes on RCLCPP and Agnocast-only.
Only Lyrical is executed. No upstream submission is claimed.

### AR-tag localizer assumes an OpenCV installation prefix

Local source fix: `ba69d89f2`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/autoware_landmark_based_localizer/autoware_ar_tag_based_localizer/src/ar_tag_based_localizer.cpp)
  retains opencv4/opencv2/calib3d.hpp and opencv4/opencv2/core/quaternion.hpp.
  A repository-scoped ar_tag_based_localizer/OpenCV PR search finds no matching
  correction. AWF #7404 remains the general Lyrical transition tracker.

Reproduce with the complete AR-tag gate in the Phase 9.8 journal: compilation
fails on the installation-prefixed calibration include. Use OpenCV's public
opencv2 namespace for both headers and honor exported include directories.
The original constructor case, generated AprilTag localization and blank-image
suppression pass with the pinned SDK; no behavior/assertion change is required.
This is portable SDK layout compatibility, not a new detector or an older
ROS/CMake validation claim. No upstream submission is claimed.

### YabLoc common OpenCV layout and message-buffer compatibility

Local source fix: `3c15e0dd8`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [color header](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/yabloc/yabloc_common/include/yabloc_common/color.hpp)
  and [decoder header](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/yabloc/yabloc_common/include/yabloc_common/cv_decompress.hpp)
  retain installation-prefixed includes; the
  [decoder](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/yabloc/yabloc_common/src/cv_decompress.cpp)
  constructs cv::Mat directly from message data. Scoped YabLoc/OpenCV and
  YabLoc/Lyrical PR searches find no matching common-library correction.

The complete common gate in the Phase 9.9 journal first fails on opencv4/opencv2,
then on cv::Mat(Buffer). Use public OpenCV paths in the currently required files
and a message-backed byte view for imdecode. Preserve color/Bayer branches and
source bytes. Four geometry/map/ground/codec cases pass with Cyclone/RCLCPP.
Other legacy templates and older ROS/CMake configurations are outside this gate;
no upstream submission is claimed.

### YabLoc image processing and synchronized input compatibility

Local source fix: `0379a5f0a`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [synchronization helper](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/yabloc/yabloc_common/include/yabloc_common/synchro_subscriber.hpp)
  retains .h aliases, ConstPtr and implicit QoS. The
  [undistorter](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/yabloc/yabloc_image_processing/src/undistort/undistort_node.cpp)
  retains installation-prefixed OpenCV includes. A scoped YabLoc/Message Filters
  PR search finds no matching correction; AWF #7404 is the general tracker.
- [ ] Associate the scalar line-access fix. Current
  [detector](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/yabloc/yabloc_image_processing/src/line_segment_detector/line_segment_detector_core.cpp)
  still reads a CV_32FC4 row with at<float>.
  [PR #4717](https://github.com/autowarefoundation/autoware_universe/pull/4717)
  guards empty drawSegments input, already present locally; its actual diff
  does not fix this nonempty-line failure.

Reproduce with the Phase 9.9 common/image gate. Compilation needs public OpenCV
paths and explicit ROS2 synchronization APIs. A real rectangle then triggers
OpenCV's elemSize()==sizeof(_Tp) assertion. Give each line row a one-channel view
before reading its four scalar endpoints. All four image cases and four common
cases pass with the pinned SDK, including detected lines, graph masks, raw/PNG
undistortion, ground endpoints and the expected map-overlay pixel. Queue80 and
reliable depth-ten input QoS are retained. No upstream submission is claimed.

Local particle/common header fix: `f5295af2a`.

The Phase 9.9 particle consumer additionally exposes installation-prefixed
includes in its camera/cost-map sources and the common gamma helper. Checked
2026-11-26: current
[cost-map header](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/yabloc/yabloc_particle_filter/include/yabloc_particle_filter/ll2_cost_map/hierarchical_cost_map.hpp)
and [gamma helper](https://github.com/autowarefoundation/autoware_universe/blob/main/localization/yabloc/yabloc_common/include/yabloc_common/gamma_converter.hpp)
retain these paths. The same public-header correction passes the full original
three-case resampler suite, three prediction/correction cases and both generated
message wire types, alongside unchanged common/image gates. This extends the
OpenCV-layout finding above; no independent Lyrical algorithm change is needed.

### YabLoc initializer already has the ONNX compatibility path

- [x] Associate the existing ONNX/NHWC implementation with merged
  [PR #13206](https://github.com/autowarefoundation/autoware_universe/pull/13206),
  merge 59c95b737f865866336ca12a00d5783f2ef11341. Checked 2026-11-26:
  its actual header/implementation/launch diff matches the code already in the
  source snapshot before this module task. No additional inference patch is made.

The PR explains the OpenCV4.9+ TensorFlow softmax-axis issue and switches to the
same network's NHWC ONNX boundary. The Phase 9.9 gate validates that existing
path against the pinned SDK using the materialized v1.0 model: CPU inference,
threshold/shape behavior and model-backed alignment all pass. The local indexed
model-resource default (`7d8f16d3`) is separate integration work, outside that PR's scope.
No local TensorFlow failure reproduction or field-accuracy claim is made.

### Traffic-light compliance checker: native expected compatibility

Local source fix: `21786f438`.

- [x] Associate with merged
  [PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622).
  Checked 2026-11-26: its actual compliance-checker header/manifest diff matches
  tl/expected.hpp plus libexpected-dev. This package independently exposes the
  missing wrapper header during Phase 9.10 compilation.

The complete original 23-case checker/tracker suite passes after those two
package-scoped changes, without assertion changes or skips. Reproduce with the
module gate in the Phase 9.10 journal. Bazel uses the existing native
@rosdistro//cc:tl_expected provider, not a host-installed package. No older ROS
or colcon validation is claimed; unrelated expected users are left for their
own exposed consumer tasks.

### Goal-distance node loses inputs and reverses the pose age

Local source fix: `93b3d6dad`.

- [ ] Associate with a matching upstream fix. Checked 2026-11-26: current
  [node implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/common/autoware_goal_distance_calculator/src/goal_distance_calculator_node.cpp)
  still takes both shared-pointer output arguments by value and computes
  stamp-minus-now for its age guard. A scoped goal_distance_calculator PR
  search finds eleven related results, without a matching correction.

Reproduce using the complete goal-distance gate in the Phase 9.10 journal.
A valid route and independently broadcast TF reach the timer, but the caller's
Input remains null and the node crashes. Passing both private output pointers
by reference fixes normal publication. The stale-input case then reveals that
an old pose produces negative age and bypasses the timeout. Use now-minus-stamp,
retaining the one-second threshold. All three rotated-frame/live/stale cases
pass after the fixes with Cyclone/RCLCPP, without altering original tests.
This is an implementation correctness finding, not a Lyrical-only workaround;
no upstream submission, old ROS/CMake validation or field qualification is claimed.

### Trajectory adapter: native expected compatibility

Local source fix: `2004c0c48`.

- [x] Associate with merged
  [PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622).
  Checked 2026-11-26: the actual trajectory-adapter diff uses tl/expected.hpp and
  libexpected-dev, exactly matching this newly exposed header/manifest fix.

The Phase 9.10 adapter gate first fails on the unavailable ROS wrapper header.
The package-scoped correction passes all four selection/output/wrapper-latency
cases on both Cyclone/RCLCPP and Agnocast-only with the heaphook. The native
Bazel SDK provider remains pinned; no host apt installation, original algorithm
change or older ROS/CMake validation is claimed. See its journal for commands.

### Trajectory validator: Lyrical headers and test-context lifetime

Local header/manifest fix: `573c93ccc`.

- [x] Associate the native expected header and manifest correction with merged
  [PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622).
  Checked 2026-11-26: its actual validator diff changes tl_expected/expected.hpp
  to tl/expected.hpp and tl_expected to libexpected-dev, matching this correction.
- [ ] Associate the crosswalk TF2 include with a matching AWF fix. Checked
  2026-11-26: [current crosswalk source](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_trajectory_validator/src/filters/traffic_rule/crosswalk_filter.cpp)
  still uses tf2/utils.h. Scoped Lyrical/TF2 PR search finds no matching validator
  correction. The selected TF SDK removes that forwarder; use tf2/utils.hpp.
- [ ] Associate the original traffic-light/crosswalk fixture shutdown fix.
  Scoped trajectory_validator/shutdown PR search finds no matching correction
  on 2026-11-26. Both original fixtures initialize a global ROS context and omit
  shutdown. All 51 assertions pass, then ordinary test processes segfault.
  GDB shows rclcpp::Context destruction calling rcl_logging_external_shutdown
  after the spdlog registry is destroyed. Add TearDown with rclcpp::shutdown,
  preserving every assertion; both processes then exit normally.

The complete validator gate passes all 73 original cases and the three added
plugin/wrapper cases with Cyclone/RCLCPP, plus descriptor, Python/index and
four-type wire checks. Source compatibility and test lifecycle corrections are
separate from Bazel declarations; exact commands and pattern are in the
[validator journal](JOURNAL.md#2026-11-26-phase-910--trajectory-validator-indexed-plugins-and-report-interfaces).
No older ROS/colcon execution or upstream submission is claimed.

### Trajectory ranker: current TF2 utility header

- [ ] Associate with a matching AWF fix. Checked 2026-11-26:
  [current trajectory-consistency metric](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_trajectory_ranker/src/metrics/trajectory_consistency_metric.cpp)
  still includes tf2/utils.h; scoped Lyrical/TF2 PR search identifies no matching
  ranker correction. This is separate from the expected-header PR #13622.

The complete Phase 9.10 ranker build exposes the removed forwarding header.
Use tf2/utils.hpp with no algorithm change. All 40 original cases and two added
plugin/wrapper cases pass on Cyclone/RCLCPP; the added pair also passes
Agnocast-only with the heaphook. See the
[ranker journal](JOURNAL.md#2026-11-26-phase-910--trajectory-ranking-and-six-indexed-metrics)
for the reproducible module gate. No upstream submission or older ROS/colcon
validation is claimed.

### Trajectory modifier: Boost hashing and Lyrical headers

Local UUID include fix: `8a4f7306d`.

- [x] Associate the missing boost::hash definition with merged
  [PR #13593](https://github.com/autowarefoundation/autoware_universe/pull/13593),
  merge commit 9bd42c582e892f238d2ffba8568637c3cb87cf61 (2026-11-09).
  Checked 2026-11-26: its actual one-file diff adds boost/functional/hash.hpp to
  obstacle_stop_utils.hpp, matching the local correction. Without it, libc++
  rejects the persistent-object/point unordered_map hash as an undefined template.
- [x] Associate both native expected header corrections and libexpected-dev
  manifest dependency with merged
  [PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622).
  Its actual modifier diff matches all three local files, checked 2026-11-26.
- [ ] Associate the optimizer/test-helper TF2 header changes. Checked
  2026-11-26: [current temporal optimizer](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_trajectory_modifier/src/trajectory_optimizer_plugins/trajectory_temporal_mpt_optimizer.cpp)
  and [test helper](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_trajectory_modifier/tests/test_utils.hpp)
  retain .h includes removed by the selected SDK. Scoped modifier/TF2 PR search
  returns the older feature #12338, not a matching fix. Use the .hpp forms of
  utils, Quaternion and convert throughout this package, preserving assertions.

The complete modifier gate passes all 216 original cases, two added indexed-plugin/
transport cases and an actual generated temporal-model solve. The added
transport pair also passes Agnocast-only with the heaphook. The source fixes
are separate from build definitions and generated-code ownership; see the
[modifier journal](JOURNAL.md#2026-11-26-phase-910--trajectory-modification-and-temporal-mpc)
for exact commands and limits. No upstream submission, exhaustive optimizer
profile matrix or older ROS/colcon validation is claimed.

### Trajectory selector: native expected compatibility

- [x] Associate with merged
  [PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622).
  Checked 2026-11-26: the actual selector diff changes its public include to
  tl/expected.hpp and its manifest dependency to libexpected-dev, exactly matching
  this independently exposed two-file correction.

The complete selector gate first fails on the unavailable wrapper header.
After correction, all ten original cases and the real-plugin pipeline pass
with Cyclone/RCLCPP; the added pipeline also passes Agnocast-only with the
heaphook. No original assertion or algorithm change is needed. The separate
test-index manifest fix is build metadata, not an upstream source defect.
See the [selector journal](JOURNAL.md#2026-11-26-phase-910--trajectory-selector-and-complete-selection-pipeline).
No upstream submission or older ROS/colcon validation is claimed.

### Occlusion-spot grid test: neighbor reads outside the matrix

Local source fix: `19a068e08`.

- [ ] Associate with a matching AWF change. Reviewed 2026-11-27: current
  [test_grid_utils.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_velocity_planner/autoware_behavior_velocity_occlusion_spot_module/test/src/test_grid_utils.cpp)
  still reads grid_data(index.x()+i, index.y()+j) without clipping neighbors.
  The [Universe Lyrical tracker](https://github.com/autowarefoundation/autoware_universe/issues/13620)
  and scoped occlusion_spot/bounds PR search provide no matching correction.
  This is a test memory-access defect, independently of ROS distribution.

The 0.53.0 package snapshot's full five-case suite aborts in
compareTime.polygon_vs_line_iterator with Eigen's matrix bounds assertion under
Clang 21.1.8, Lyrical/RCR and checked Eigen. A line iterator can visit edge
cells; the 3x3 comparison loop then accesses a negative index or the matrix
size itself. Check each neighbor's row and column before reading it.
Preserve all cases and checked Eigen. The complete original suite and four
standard/experimental individual/composed runtime cases pass after correction.
See the [module journal](JOURNAL.md#2026-11-27-phase-911--occlusion-spot-velocity-plugin)
for the exact command and integration pattern. The source change is separate
from Bazel definitions. No upstream submission, colcon result or timing claim
is made.

### Direction-change plugin: current TF2 utility header

Local source fix: `39e171e04`.

- [ ] Associate with a matching AWF change. Checked 2026-11-26:
  [scene.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_path_planner/autoware_behavior_path_direction_change_module/src/scene.cpp)
  and [utils.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/behavior_path_planner/autoware_behavior_path_direction_change_module/src/utils.cpp)
  still include tf2/utils.h. The Lyrical tracker #13620 and scoped direction-change/
  TF2 PR search identify no matching correction.

The Phase 9.11 build fails at both removed forwarding headers. Replace them
with tf2/utils.hpp without changing algorithms or assertions. The complete
original suite and added finite-path/context, individual startup/parameter-update
and joint-plugin gates pass with Cyclone/RCLCPP. The original suite contains
only a placeholder; the added behavior gates supply actual consumer evidence.
See the [direction-change journal](JOURNAL.md#2026-11-26-phase-911--direction-change-scene-plugin)
for exact commands. No upstream submission or older ROS/colcon validation is claimed.

### Sampler spline: derivative index underflows at the reference origin

Local source fix: `8c229bccc`.

- [ ] Associate with a matching AWF change. Checked 2026-11-27:
  [current spline_transform.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/sampling_based_planner/autoware_sampler_common/src/sampler_common/transform/spline_transform.cpp)
  still subtracts one from lower_bound in velocity and acceleration without
  handling begin. Related [PR #12390](https://github.com/autowarefoundation/autoware_universe/pull/12390)
  retains both expressions at inspected head
  5f0db737409fd59e9e640d1e21995fa6fcd22481; its Frenet/smoothing improvements
  do not supply this boundary correction.

At the first reference knot, lower_bound returns begin and the size_t interval
index underflows. The path-sampler's straight-reference candidate check observes
NaN geometry, heading and curvature; the node emits a stopped fallback on an
empty road. Select the first polynomial interval for this boundary in both
derivative methods, preserving interior/end behavior. New external regression
checks cover a nonzero-origin spline's derivatives and straight/curved origin
heading/curvature. Keep the original provider suite and existing sampling
consumers in the gate, including their explicit upstream benchmark/unsupported
projection skips. See the
[spline-boundary journal](JOURNAL.md#2026-11-27--phase-911-sampler-spline-derivatives-at-the-first-knot)
for commands and results. This is a source correctness issue; no upstream
submission or colcon validation is claimed.

### Path sampler: unsafe and shifted velocity/elevation interpolation

Local source fix: `e38665953`.

- [ ] Associate with a matching AWF correction. Checked 2026-11-27:
  [current node.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/sampling_based_planner/autoware_path_sampler/src/node.cpp)
  retains the first-point predecessor read in copyVelocity and the second/third
  point initialization in copyZ. Merged historical
  [PR #4303](https://github.com/autowarefoundation/autoware_universe/pull/4303)
  introduced these copying functions; it is provenance, not a correction for
  the boundary failures observed here. Scoped path_sampler/velocity PR search
  finds no current matching correction.

The actual sampler executable, with ego at the reference start, emits 1.6965874
m/s from a uniform 2.0 m/s input after the spline-origin defect is corrected.
copyVelocity reads prev(begin), advances the output distance before assigning
that point and bypasses interpolation for the final point. copyZ initializes
its segment length from reference points one/two, which dereferences end for a
two-point reference, then similarly replaces its final result. Correct segment
initialization and distance order, interpolate every output including the final
point, and handle singleton references. Preserve the existing conservative
zero-speed segment policy. External regression cases cover two-point and
nonuniform references, interior final outputs, empty/singleton inputs and stops;
the Cyclone DDS gate also checks actual sampler output and fallback. See the
[path-sampler journal](JOURNAL.md#2026-11-27--phase-911-path-sampler-provider-and-node)
for the complete command and results. This is an implementation correctness fix;
no upstream submission or colcon validation is claimed.

### In-lane MRM planner: Lyrical TF2 and complete Boost hash headers

Local source compatibility commit: `3d8f29bc6`.

- [ ] Associate with a matching AWF correction. Checked 2026-11-27:
  [path_planner.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_in_lane_mrm_planner/src/path_planner.cpp)
  and in_lane_mrm_trajectory_planner.cpp use the removed tf2/utils.h, and
  [obstacle_stop_utils.hpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_in_lane_mrm_planner/src/obstacle_stop_utils.hpp)
  omits boost/functional/hash.hpp. Scoped MRM/TF2 and MRM/hash PR searches find
  no matching correction. The Lyrical trackers #7404 and #13620 are also
  reviewed; their broader toolchain work does not establish this module gate.
  Related merged
  [PR #13593](https://github.com/autowarefoundation/autoware_universe/pull/13593)
  adds that hash header to trajectory_modifier's corresponding utility; its
  actual one-file diff matches the required include pattern, not this package.

The complete module compile fails on both TF2 includes and incomplete
boost::hash<boost::uuids::uuid> in persistent-object/point maps under
Lyrical, Boost 1.90 and LLVM/libc++ 21.1.8. Use tf2/utils.hpp and explicitly
include boost/functional/hash.hpp. Keep algorithms, map identity and original
assertions unchanged; commit the source correction separately from Bazel rules.
The [MRM journal](JOURNAL.md#2026-11-27--phase-911-in-lane-mrm-planner) records
whole-suite and transport verification: all 71 original cases and both selected
transport profiles pass. The recorder also needs --topics with the selected
Lyrical ros2bag parser; the actual recording/analyzer gate passes after that
command update. The plotting import-order workaround is separately recorded
in UPSTREAM_RCR.md.
No upstream submission or older ROS/colcon validation is claimed.

### Minimum-rule planner: current TF2 headers and optimizer debug publisher

Local source correction: `8c779961f`.

- [ ] Associate the TF2 header correction with an AWF PR. Reviewed 2026-11-27:
  [path_planner.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_minimum_rule_based_planner/src/path_planner.cpp)
  uses utils.h; velocity_smoother.cpp uses LinearMath/Quaternion.h and convert.h.
  All three are absent from the selected Lyrical SDK, which supplies .hpp.
  Scoped minimum-rule/TF2 search finds no matching correction; the Lyrical
  trackers #7404/#13620 provide context, not local validation.
- [ ] Associate the debug publisher correction with an AWF PR. Reviewed
  2026-11-27: [smooth_trajectory](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/autoware_minimum_rule_based_planner/src/minimum_rule_based_planner.cpp)
  still passes the optimizer name to publish_debug_trajectory, whose lookup
  uses the modifier map. Scoped minimum-rule/debug PR search finds no match.

With the original debug.enable_optimizer_trajectory=true configuration, the
first live planning cycle aborts with std::out_of_range (map::at). A debugger
stack identifies smooth_trajectory -> publish_debug_trajectory, after successful
optimizer and two modifier initializations. eb_smoother is registered in the
optimizer publisher map, so publish there and preserve the trajectory header.
The original 17 path/velocity cases do not execute this node pipeline. The
external regression requires real optimizer-topic output, candidate identity,
obstacle stopping and recovery with default debugging enabled. See the
[minimum-rule journal](JOURNAL.md#2026-11-27--phase-911-minimum-rule-based-planner)
for full-suite and transport results: all 17 original cases and the same
candidate/debug/stop/recovery scenario pass on RCLCPP and native Agnocast.
No upstream submission or older ROS/colcon result is claimed.

### Spheric collision detector: Lyrical TF2 header

- [ ] Associate with a matching AWF correction. Checked 2026-11-27:
  [current implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/control/autoware_spheric_collision_detector/src/spheric_collision_detector_node/spheric_collision_detector.cpp)
  still includes tf2/utils.h. Scoped spheric/Lyrical PR search finds no match;
  [Lyrical tracker #13620](https://github.com/autowarefoundation/autoware_universe/issues/13620)
  describes the wider transition.

The selected SDK rejects the removed .h forwarder. Use tf2/utils.hpp with no
algorithm changes. The complete package builds after the correction, its original
runner contains zero cases, and the root live-node gate independently proves
clear/collision, height separation and recovery using Cyclone DDS. See the
[spheric journal](JOURNAL.md#2026-11-27--phase-912-spheric-collision-detector)
for the reproducible command. Source compatibility correction is committed
separately from build rules; no upstream submission or older ROS/colcon result
is claimed.

### Control-command gate: float half-pi portability

- [ ] Associate with a matching AWF correction. Checked 2026-11-27:
  [current filter](https://github.com/autowarefoundation/autoware_universe/blob/main/control/autoware_control_command_gate/src/common/control_command_filter.cpp)
  still uses M_PI_2f; a scoped command-gate/constant PR search finds no match.
  The reviewed [Lyrical tracker](https://github.com/autowarefoundation/autoware_universe/issues/13620)
  supplies transition context, not local validation.

The pinned LLVM/libc++ build rejects both M_PI_2f expressions. Cast the supported
M_PI_2 constant to float, preserving the original bound and precision. The
external filter case verifies positive and negative limits above pi/2 against
acos(0.0F), and the full module build plus ROS command behavior pass. See the
[command-gate journal](JOURNAL.md#2026-11-27--phase-912-control-command-gate)
for exact commands and executor results. Source correction is separate from
Bazel declarations; no upstream submission or older ROS/colcon result is claimed.

### Steering-offset estimator: matching upstream Lyrical headers

- [x] Matched to merged [AWF PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622),
  merge commit c992af10f4c463fda78a06348c139357b9f195ad. Checked 2026-11-27:
  inspect its actual four steering-package file patches and current main.

The local build rejects rclcpp/rclcpp/time.hpp and the obsolete
tl_expected/expected.hpp. Use the current public rclcpp time/duration paths and
tl/expected.hpp; update the manifest from tl_expected to libexpected-dev.
These changes match that PR's steering-package scope, including its rclcpp path
corrections. Preserve the estimator and all original assertions. Bazel supplies
the native expected headers from its pinned SDK. All 14 original tests, the
complete module build and off/manual/auto live persistence checks pass locally;
see the [steering journal](JOURNAL.md#2026-11-27--phase-912-steering-offset-estimator).
Source compatibility is committed separately from the build definitions.
No local colcon or physical-vehicle validation is claimed.

### Accel/brake calibrator: publish the supplied updated maps

Local source correction: `eb14a32e`.

- [ ] Associate with a matching AWF correction. Checked 2026-11-27:
  [publish_map on main](https://github.com/autowarefoundation/autoware_universe/blob/main/vehicle/autoware_accel_brake_map_calibrator/src/accel_brake_map_calibrator_node.cpp)
  still reads accel_map_value_/brake_map_value_ in both publication loops.
  A scoped calibrator/publish_map PR search finds no matching correction.

With real feedback, the updated raw and occupancy topics contain the original
map even after calibration changes its estimates and exported CSV. The function
ignores its map arguments and reads original members instead. Use the supplied
accel_map_value/brake_map_value in both loops, preserving estimator behavior and
occupancy scaling. The root regression requires both publications and exported
acceleration CSV to change for status/TF and command/no-pitch profiles. The
complete module and tools gates pass on Cyclone DDS; see the
[calibrator journal](JOURNAL.md#phase-912-calibrator)
for exact commands. No upstream submission, colcon result or physical calibration
accuracy is claimed.

### Accel/brake calibrator: share writable log and map paths

Local source correction: `19711fa9`.

- [ ] Associate with a matching AWF correction. Checked 2026-11-27:
  [the Python server](https://github.com/autowarefoundation/autoware_universe/blob/main/vehicle/autoware_accel_brake_map_calibrator/scripts/new_accel_brake_map_server.py)
  still hardcodes package-share/config/log.csv, and
  [the launcher](https://github.com/autowarefoundation/autoware_universe/blob/main/vehicle/autoware_accel_brake_map_calibrator/launch/accel_brake_map_calibrator.launch.xml)
  does not forward a configurable log path and selected map directories to it.
  A scoped calibrator/log_file PR search finds no matching correction.

Indexed source resources can be read-only, while logs and calibrated maps are
mutable runtime outputs. Add a server log_file parameter retaining its original
default, and an XML output_log_file argument defaulting to the selected
calibrated-map directory. Forward the shared log path and both map directories
to their actual consumers. A real XML launch verifies parameters on both live
nodes and creates the native log in a temporary directory. A separate real
server/client test processes deterministic logs in both interpolation modes,
returning SVG and exact CSV content. The full Cyclone DDS module gate passes;
see the [calibrator journal](JOURNAL.md#phase-912-calibrator).
No upstream submission or colcon/hardware validation is claimed.

### ByteTrack visualizer: Lyrical subscription API and headless teardown

- [ ] Associate the header/QoS correction with a matching AWF PR. Checked
  2026-11-27: [the header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_bytetrack/include/autoware/bytetrack/bytetrack_visualizer_node.hpp)
  still includes three removed message_filters .h files; the implementation
  passes rmw profiles to message_filters subscribers, whose current API requires
  rclcpp::QoS. Scoped ByteTrack/Lyrical and ByteTrack/message_filters PR searches
  find no matching correction. The returned system-design PR #12921 changes
  descriptions, not these sources; tracker #13620 supplies Lyrical context.
- [ ] Associate the shutdown correction with a matching AWF PR. Checked
  2026-11-27: [the destructor](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_bytetrack/src/bytetrack_visualizer_node.cpp)
  still calls cv::destroyAllWindows despite opening no windows. Scoped
  ByteTrack/destroyAllWindows PR search finds no match.

Use the current .hpp headers and pass the discovered rclcpp::QoS objects directly
to the two message_filters subscriptions. Keep the accepted image_transport
compatibility overload. Default the visualizer destructor: tearing down global
GUI state throws with a headless OpenCV build and aborts an otherwise successful
node. It has only image drawing/publication responsibilities. The complete
module, five core cases and real raw/compressed tracking/UUID/annotated-image
checks, including clean shutdown, pass on Cyclone DDS; see the
[ByteTrack journal](JOURNAL.md#phase-913-bytetrack) for the exact gate. No upstream
submission, colcon result or camera accuracy qualification is claimed.

### Calibration-status classifier: Lyrical headers and QoS

Local source compatibility correction: `9e4cb8df6` (retained header/QoS hunks).

- [ ] Associate with matching AWF corrections. Reviewed 2026-11-27:
  [node header](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_calibration_status_classifier/include/autoware/calibration_status_classifier/calibration_status_classifier_node.hpp)
  and camera_lidar_info_collector.hpp used removed .h forwarders, and the
  [synchronization setup](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_calibration_status_classifier/src/calibration_status_classifier_node.cpp)
  passed rmw profiles to the current rclcpp::QoS subscriber API. Scoped
  calibration-status/Lyrical searches found no matching correction at that
  review. The wider Lyrical trackers remain related context.

Use message_filters and tf2_ros .hpp paths and rclcpp::SensorDataQoS() for the
same best-effort subscriptions. Keep those corrections when restoring the
original test helper's std::execution::seq call under GNU; its former libc++
limitation is recorded separately below. No algorithm, sample data or assertion
changes are required. The initial module gate passed with libc++; on 2026-11-29
all 22 original cases and the live-node manual-service/diagnostic/preview check
also pass with Clang 21.1.8/libstdc++ 13.3.0 on Cyclone DDS, zero skips. See the
[original integration](JOURNAL.md#phase-913-calibration-classifier) and
[GNU source reversal](JOURNAL.md#gnu-calibration-cleanup) for exact commands.
No upstream submission, colcon result or hardware calibration accuracy is claimed.

### Traffic-light classifier: Lyrical message filters and HSV launch defaults

Local source corrections: `f1d509054` (headers/QoS), `bef522f0a` (HSV launch).

- [ ] Associate the message-filter correction with a matching AWF PR. Checked
  2026-11-27: [the node header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_classifier/src/traffic_light_classifier_node.hpp)
  still includes subscriber.h, approximate_time.h, synchronizer.h and
  time_synchronizer.h; its ROI subscription passes an rmw profile instead of
  the current rclcpp::QoS argument. Scoped traffic-classifier/Lyrical PR search
  finds no matching correction.
- [ ] Associate the HSV launch correction with a matching AWF PR. Checked
  2026-11-27: both [car](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_classifier/launch/car_traffic_light_classifier.launch.xml)
  and [pedestrian](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_classifier/launch/pedestrian_traffic_light_classifier.launch.xml)
  launchers define model_path only for CNN/recognizer while substituting it
  unconditionally. Scoped traffic-classifier/model_path/HSV PR search finds
  no matching correction.

Use current .hpp paths and pass rclcpp::QoS{1} directly, retaining the same ROI
reliability and existing image_transport compatibility overload. Initialize the
unused model_path to empty before conditional assignments: classifier_type:=0
otherwise fails with "launch configuration 'model_path' does not exist" before
starting its supported HSV backend. All 60 original cases, including actual
CNN/lamp GPU inference, four live backend/type profiles and both real HSV XML
launches pass on Cyclone DDS. See the [classifier journal](JOURNAL.md#phase-913-traffic-classifier)
for commands and fixture/resource details. No recognition-accuracy, interactive
debug-GUI, older ROS/colcon or upstream submission claim is made.

### Traffic-light fine detector: message filters and obsolete filesystem dispatch

Local source correction: `1ccd9f7b6`.

- [ ] Associate with matching AWF corrections. Checked 2026-11-27:
  [the header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_fine_detector/src/traffic_light_fine_detector_node.hpp)
  still uses four removed message_filters .h forwarders; and
  [the implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_fine_detector/src/traffic_light_fine_detector_node.cpp)
  passes rmw profiles to the current rclcpp::QoS subscriber API and selects an
  unavailable experimental filesystem fallback on the pinned Clang toolchain.
  Scoped fine-detector/Lyrical and fine-detector/filesystem PR searches find
  no matching correction.

Use current .hpp paths and pass rclcpp::QoS{1} directly to rough/expected ROI
subscriptions. The filesystem include/namespace dispatch has no users in this
source: remove the complete unused block, leaving inference/matching unchanged.
The full package, six original geometry cases and actual XML-launched FP16 GPU
inference with both synchronization modes, ID/type/header and placeholder
contracts, empty-input delivery and clean shutdown pass on Cyclone DDS. See the
[fine-detector journal](JOURNAL.md#phase-913-fine-detector) for commands and limits.
No upstream submission, older ROS/colcon or recognition-accuracy claim is made.

### Traffic-light pipeline: expected package and Lyrical subscriptions

Local source correction: `fe856e36a`; see the [pipeline journal](JOURNAL.md#phase-913-pipeline).

- [x] Associate the expected header/manifest correction with merged
  [AWF PR #13622](https://github.com/autowarefoundation/autoware_universe/pull/13622),
  merge commit c992af10f4c463fda78a06348c139357b9f195ad. Checked 2026-11-27:
  its actual pipeline patch replaces tl_expected/expected.hpp with
  tl/expected.hpp and the tl_expected manifest dependency with libexpected-dev.
  This matches our correction; it is already fixed upstream.
- [ ] Associate the remaining subscription/header compatibility changes with
  matching AWF work. Checked 2026-11-27: the
  [node header](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_pipeline/src/traffic_light_recognition/traffic_light_recognition_node.hpp)
  retains message_filters .h and TF2 forwarders; the
  [subscription setup](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_traffic_light_pipeline/src/traffic_light_recognition/traffic_light_recognition_node.cpp)
  passes rmw profiles to message_filters. A scoped pipeline/message_filters PR
  search finds no matching correction. PR #13622 does not cover these changes.

The selected expected provider exposes tl/expected.hpp; the old include fails
compilation. Use current message_filters .hpp headers and pass
rclcpp::SensorDataQoS() directly for the same best-effort subscriptions. Use
current TF2 .hpp include paths alongside them. No inference algorithm or
original test/assertion changes are required. The complete pipeline gate passes
on Cyclone DDS with an unchanged real-node empty-map case, real whole-image GPU
inference, mapped car/pedestrian selection and both CNN classifiers. The
root-owned FP16 profile also passes cold preparation, unchanged warm engines,
active service checks and clean shutdown. The same aggregate gate passes all
classifier/fine-detector suites. Commands, SDK ownership prerequisites and
fixture ABI isolation are recorded in the journal. No upstream submission,
older ROS/colcon, camera calibration or recognition-accuracy claim is made.

### CUDA point-cloud preprocessing: Lyrical header and motion timestamps

Local source correction: `92fe5164f`.

- [ ] Associate the TF2 include correction with matching AWF work. Checked
  2026-11-27: [the current source](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_cuda_pointcloud_preprocessor/src/cuda_pointcloud_preprocessor/cuda_pointcloud_preprocessor.cu)
  retains removed tf2/utils.h; scoped CUDA-preprocessor/Lyrical PR search finds
  no matching correction. Use tf2/utils.hpp without changing its API usage.
- [ ] Associate the timestamp corrections with matching AWF work. Checked
  2026-11-27: [the current kernel implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_cuda_pointcloud_preprocessor/src/cuda_pointcloud_preprocessor/undistort_kernels.cu)
  leaves twist_stamp unassigned when 3D twist and angular-velocity samples have
  equal timestamps, and both 2D/3D paths assert a strictly later motion stamp.
  A scoped setupTwist3DStructs PR search finds no matching correction. Related
  capacity/output-point-layout PRs do not establish a fix for these branches.

- [ ] Associate the polar-noise-filter teardown correction with matching AWF
  work. Checked 2026-11-27: [its destructor](https://github.com/autowarefoundation/autoware_universe/blob/main/sensing/autoware_cuda_pointcloud_preprocessor/src/cuda_outlier_filter/cuda_polar_voxel_noise_filter.cu)
  destroys the stream/pool before the CubExecutor member releases cached CUB
  storage. A scoped polar/CubExecutor PR search finds no matching correction.
  The live XML test demonstrates a shutdown SIGSEGV in cudaFreeAsync; reset
  cached storage before synchronization/stream/pool teardown. Require absence
  of child-process death, because the launch parent can still return zero.

The nonzero 3D-motion companion aborts at the timestamp assertion with matched
motion samples 50 ms after cloud start. Assign that branch's known common stamp,
matching the existing 2D branch. A live XML test separately aborts with a motion
sample exactly at cloud start: queue pruning retains equal-time samples, so
permit equality in both assertions. A zero integration interval is valid.
These correctness fixes are independent of Lyrical/Bazel compatibility.

The added regressions use a stationary landmark viewed from a vehicle with body
vx=1/yaw-rate=1, and zero-motion samples at cloud start in both deskew modes.
Require actual GPU coordinates, retaining the original suite/assertions. See
the [module journal](JOURNAL.md#phase-914-cuda-preprocessor) for commands.
All 15 original CUDA cases, five live XML profiles with clean child shutdown,
and three native transport/numerical cases in both selected runtime profiles
pass; the complete affected CPU suite also passes. No upstream submission or physical sensor
accuracy claim is made.

### FRNet CUDA preprocessing: portable single-precision pi

Local source correction: `b8a8ded96`.

- [ ] Associate the constant correction with matching AWF work. Checked
  2026-11-27: [the current CUDA projection implementation](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_lidar_frnet/lib/preprocess/preprocess_kernel.cu)
  still uses M_PIf. A scoped FRNet/M_PIf PR search finds no matching correction.

The pinned CUDA 13.2.2/nvcc, LLVM/libc++ 21.1.8 and hermetic sysroot fail to
compile project2d with "identifier M_PIf is undefined". Include the CUDA-owned
math_constants.h and use CUDART_PI_F. Preserve single-precision arithmetic and
the projection algorithm; no ROS API or model-data change is required. This is
a CUDA/toolchain compatibility correction, independently of ROS Lyrical.

The root GPU case projects a positive-y point into the expected quarter-turn
azimuth bin while checking ego-box removal and retained intensity/channel.
Both direct kernel cases, both CPU layout/parameter cases, both model-resource
cases and three runtime/default-path cases pass. OT128/QT128 execute cold/warm
FP16 engines with all three output channels, unchanged indexed inputs and clean
node shutdown. Exact commands and profile limits are recorded in the
[FRNet journal](JOURNAL.md#phase-914-frnet). No upstream submission or other
compiler/platform support claim is made.

### TransFusion preprocessing: preserve valid points in padded shuffles

Local source correction: `ed20db24d`.

- [x] Associate the source-index correction with
  [AWF PR #11712](https://github.com/autowarefoundation/autoware_universe/pull/11712).
  Checked 2026-11-27: that PR is closed and unmerged; its actual diff changes
  dst_idx >= points_size to src_idx >= points_size. Our index correction matches.
  [Current main](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_lidar_transfusion/lib/preprocess/preprocess_kernel.cu)
  still retains the destination-index check, so this is not already fixed there.
- [ ] Associate the launch-extent correction with matching AWF work. Current
  main launches according to points_size although the kernel writes max_size
  shuffled/padded slots. The inspected PR #11712 changes only the index check;
  no matching launch-extent correction was established.

A deterministic real-GPU case has two initialized points, 513 destination slots
and a permutation placing a valid point at slot 512. The original code leaves
that point at the output sentinel and reports 1285 incorrect padding features:
it launches only one 256-thread block and tests the destination rather than the
source index. Check src_idx against points_size and launch over max_size. The
same unchanged regression then passes, with every valid record retained and
all padded records set to infinity; sweep, voxel and known-proposal cases pass
too. This is an implementation/data-integrity correction, independent of ROS
Lyrical or build-system compatibility. Full original/model/ROS gate evidence is
recorded in the [TransFusion journal](JOURNAL.md#phase-914-transfusion): all three
enabled original cases, four GPU kernel cases, two resource and two runtime/
default-path cases pass, including actual cold/warm FP16 execution, unchanged
indexed weights and clean child shutdown.
No upstream submission or perception-accuracy claim is made.

### PTV3: Lyrical TF2 public headers

- [ ] Matching upstream PR associated. Checked 2026-11-27: current
  [ptv3_node.hpp](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_ptv3/include/autoware/ptv3/ptv3_node.hpp)
  retains exceptions.h/buffer.h/transform_listener.h; scoped PTV3/Lyrical PR
  search finds no matching correction. The
  [AWF Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  is related context; its linked Universe #13590 addresses other toolchain issues.
- Reproducer: build the PTV3 component against this branch's pinned Lyrical
  TF2 headers. Compilation fails at tf2/exceptions.h, which is absent. Use the
  current .hpp public headers for exceptions, buffer and transform listener;
  no algorithm or TF behavior changes.
- Verification: complete PTV3 gate, all 55 enabled original cases across seven
  runners, indexed resources and FP16 encoder plus both task heads through cold/
  warm XML execution pass. See [the module experiment](JOURNAL.md#phase-914-ptv3).
  The CUDA/plugin GNU runtime declaration is independent Bazel SDK support.

### CUDA ground segmentation: compacted row sizes and empty-frame identity

- [ ] Matching upstream PR associated. Checked 2026-11-27: current
  [classifier source](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_ground_segmentation_cuda/src/cuda_scan_ground_segmentation/cuda_scan_ground_segmentation_filter.cu)
  retains the faulty paths; scoped row_step and empty-frame PR searches find
  no matching correction. This is a data-contract fix independent of Lyrical.
- Reproducer: classify a 32-byte two-record PointXYZIRC cloud containing ground
  and obstacle points. Each result has one 16-byte record but retains row_step=32.
  A subsequent empty frame retains the cached input and replays the old points
  and timestamp. Spatial cropping likewise preserves the pre-crop row size.
- Fix: initialize both outputs with current metadata and empty dimensions/data,
  return before GPU work for empty input or fully cropped input, and recompute
  row_step whenever compaction changes width. Preserve actual classification
  and payload fields. Root regression checks and full verification are recorded
  in [the module experiment](JOURNAL.md#phase-914-ground-cuda).
- Verification: all six root native cases pass in RCLCPP and enabled Agnocast
  (heaphook preloaded, device 2.4.1), plus the shipped composable Python launch.
  XML inspection finds no failures/errors/skips. The enabled transport uses the
  current ROS/negotiated input and Agnocast compatible output contract; it does
  not claim Agnocast input subscription support.

## Image-projection fusion headers, painted channels and output history

- [ ] Associate with an upstream issue or PR. Reviewed 2026-11-28: current
  Universe main retains all four paths below. Scoped Lyrical, PointPainting
  channel/painting and late-timestamp searches found no matching correction.
  [PR #9865](https://github.com/autowarefoundation/autoware_universe/pull/9865)
  changes publishers/debug topics, not output-history tracking. Its actual diff
  was checked. [PR #7169](https://github.com/autowarefoundation/autoware_universe/pull/7169)
  adds the existing four bbox cases, not painted-feature decoding or camera
  overlap coverage. AWF's [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  is transition context only.

Package: autoware_image_projection_based_fusion 0.53.0, source inputs at
5354db106 before the local corrections; local fix a56ece8b5. Environment: Ubuntu 24.04 x86_64,
RCR Lyrical, LLVM/libc++ 21.1.8, CUDA 13.2.2/TensorRT 10.16.1.11 and RTX 5070.
The source changes are independent of Bazel ownership rules:

1. fusion_node.hpp includes four removed message_filters/*.h paths. Compilation
   stops at pass_through.h. Use the corresponding .hpp headers, without changing
   message-filter behavior or unrelated deprecated TF2 forwarders.
2. [VoxelGenerator::generateSweepPoints](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_image_projection_based_fusion/src/pointpainting_fusion/voxel_generator.cpp)
   initializes painted features with the detector's class_size. The selected
   v5.0 model has five detection classes but three paint channels in each
   seven-feature record. Two records in an exactly sized vector throw
   std::out_of_range on the second record. Decode exactly point_feature_size - 4
   channels, writing both zero and one bits within each record. The root native
   regression reproduces the exception before the fix and checks both records.
3. [PointPaintingFusionNode::fuse_on_single_image](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_image_projection_based_fusion/src/pointpainting_fusion/node.cpp)
   adds class bits for overlapping ROIs/cameras. Two CAR observations produce
   1 + 1 = 2, which decodes as BICYCLE. The two-camera native-node experiment
   reproduces flag 2 on every one of 2,048 points. Use bitwise union of the
   integer-encoded flags so repeated observations preserve the semantic class.
4. [FusionNode::export_process](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_image_projection_based_fusion/src/fusion_node.cpp)
   compares against latest_output_msg_timestamp_ but never updates it. Publishing
   frame 42 followed by frame 41 still publishes 41 with late output disabled.
   Update the latest timestamp when publishing. Keep the configured rosbag-loop
   exception: a jump beyond rosbag_length resets the published timeline, and a
   smaller backward jump on that new timeline is still rejected.

Reproducers and final module verification are recorded in the
[image-projection experiment](JOURNAL.md#phase-915-projection-fusion).
All 15 original and 10 added cases pass in the complete Cyclone/RCLCPP module
gate. The native camera-association case also passes with enabled Agnocast and
its declared device/heaphook. The added fixtures stay under
bazel/tests/autoware_image_projection_based_fusion.
These findings do not claim sensor/detection accuracy or validation through
upstream CMake/colcon. Offer focused include, feature-decoding, overlap and
history regression patches with the source corrections.


## StreamPETR normalized polygon parsing and model/runtime defaults

- [ ] Associate the normalized-parser correction with an upstream issue or PR.
  Checked 2026-11-28: current Universe main and
  [PR #13267](https://github.com/autowarefoundation/autoware_universe/pull/13267)
  retain the aliased YAML assignment. That PR changes temporal memory, raster
  edges and the mask switch, not normalized-map parsing. A scoped normalized-mask
  search found no matching correction.
- [ ] Associate the selected v1.0 model/runtime parameter compatibility finding.
  [PR #12834](https://github.com/autowarefoundation/autoware_universe/pull/12834)
  proposes removing the example and distributing complete parameters with models.
  It does not supply the missing options in the immutable provider tested here.

Local source fix: 682f4613a.

Package: autoware_camera_streampetr in the imported Universe snapshot, with model
AutowareFoundation/camera_streampetr v1.0 at
90f37d64186686ebc458509d69d3d4ca16d185c7. Environment: RCR Lyrical,
LLVM/libc++ 21.1.8, CUDA 13.2.2/TensorRT 10.16.1.11, RTX 5070 Laptop and Cyclone DDS.

The [polygon parser](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_camera_streampetr/lib/network/camera_ego_mask.cpp)
starts with points_node aliased to polygon_node. Assigning its points child
replaces the underlying map before the normalized flag is read. A normalized
[0,.5] square on an 8x8 image leaves pixel (1,1) unmasked. Rebind with
points_node.reset(polygon_node["points"]) so reading normalized still sees the
map. The root GPU regression checks the parsed flag, raster, actual RGB fill
and invalid forms. It fails before and passes after the focused correction.

The shipped native launch with the selected HF metadata aborts at the required
model_params.backbone_path. The metadata supplies shape/class information but
not the runtime paths/options required by the current node. Load component
runtime/example defaults before model-specific metadata and node overrides;
merge the duplicate model_params YAML mapping. This is compatibility with this
selected published model revision, not a claim about every model provider.
Longer-term upstream can ship a complete versioned parameter contract with each
model, following #12834, and validate it with the matching node.

The [StreamPETR experiment](JOURNAL.md#phase-915-streampetr) records the reproducer
and full module gate. Four GPU and two Python cases pass, including five-camera
readiness, temporal update/desync recovery, native FP16 cold/warm inference and
unchanged model/engine identities. No upstream CMake or real sensor accuracy
result is claimed. Keep the parser fix independent of deployment precision or
model policy when proposing it upstream.


## BEVDet calibration-only sample metadata

- [ ] Associate with an upstream issue or PR. Checked 2026-11-28: current
  [vendor data.h](https://github.com/autowarefoundation/bevdet_vendor/blob/main/include/data.h)
  retains the constructor that only initializes calibration vectors. Scoped
  initialization/pose PR search found no matching correction.

Local source fix: 580abd4be.

Package: local bevdet_vendor 0.2.1, consumed by autoware_tensorrt_bevdet 0.53.0.
The ROS node's initModel creates camParams from three calibration vectors.
DoInfer reads its ego2global pose and timestamp without the node populating them.
That constructor also leaves N_img and lidar2ego pose indeterminate. The native
regression observes a non-identity pose, N_img=2517481 and timestamp=804266768 for
a two-camera calibration-only sample. These observed values are not stable
identifiers; the defect is reading members the constructor never initializes.

Initialize this overload with its calibration camera count, identity ego/lidar
poses, zero translations and zero timestamp. Preserve the YAML/dataset path,
which obtains real pose metadata. Stationary defaults do not implement odometry;
a moving-vehicle caller must update its actual pose. The existing ROS adapter
has no such input and is qualified here only for the stationary synthetic rig.

The [vendor experiment](JOURNAL.md#phase-915-bevdet-vendor) records the command.
All six root companion cases pass with the complete original library build on
LLVM/libc++ 21.1.8 and CUDA 13.2.2/TensorRT 10.16.1.11. The five unchanged cases
cover actual GPU image layout/JPEG decoding, rotated suppression, temporal ring
storage/reset and four plugin creators. The subsequent consumer gate validates
native cold/warm inference separately. No upstream CMake or sensor accuracy
result is claimed by this focused correction.


## BEVDet Lyrical subscriptions, marker frame and CUDA teardown

- [ ] Associate the three message_filters .hpp includes and six QoS subscription
  corrections with an upstream issue or PR. Checked 2026-11-28: current Universe
  main retains the legacy paths/API; scoped BEVDet Lyrical PR search finds none.
  AWF's [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  provides transition context, not local validation evidence.
- [ ] Associate the debug marker frame correction. Current
  [marker_utils.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_tensorrt_bevdet/src/marker_utils.cpp)
  overrides the inherited header with baselink. Scoped PR search finds no match.
- [ ] Associate the device-memory teardown correction. Current
  [bevdet_node.cpp](https://github.com/autowarefoundation/autoware_universe/blob/main/perception/autoware_tensorrt_bevdet/src/bevdet_node.cpp)
  still deletes imgs_dev_ with the C++ allocator. A scoped CUDA/destructor search
  finds vendor-version updates and unrelated changes, not a matching correction.

Local source fix: 118130ff3.

Package: autoware_tensorrt_bevdet 0.53.0 with local bevdet_vendor 0.2.1,
indexed model v1.0, RCR Lyrical, LLVM/libc++ 21.1.8,
CUDA 13.2.2/TensorRT 10.16.1.11 and RTX 5070 Laptop. Compile the existing node:
message_filters/subscriber.h is absent, and after updating the three headers the
six subscribe calls reject rmw_qos_profile_t. Pass the original best-effort,
depth-one rclcpp QoS object directly. The source include/API fixes leave callback
synchronization and transport policy unchanged.

The native six-camera experiment then publishes base_link objects but baselink
on its debug deletion marker. Remove the incorrect frame override. On SIGINT,
the same process reports free(): invalid pointer and exits -6 because imgs_dev_
comes from cudaMalloc. Use checked cudaFree to match its allocator. Check native
child death as well as the launcher's status, which alone can miss this failure.

The [BEVDet experiment](JOURNAL.md#phase-915-bevdet) contains the command and
calibration/profile constraints. All three helper and two Python cases pass,
including native FP16 cold/warm execution, six-camera waiting, current object/
marker headers, reused engine identity and clean shutdown. The separately
qualified vendor has six passing cases. These focused fixes are independent of
Bazel metadata and product precision/cache policy. No upstream CMake or real
sensor accuracy result is claimed.


## Findings limited to the former libc++ profile

These observations retain their original validation and upstream review dates.
Their source workarounds are no longer selected after the recorded GNU package
gates. Revisit them only for a product choosing libc++; retain generally useful
portability and correctness fixes in the active findings above.

### Component-interface member callbacks with Clang/libc++

Status, 2026-11-29: the six original callback bindings have been restored. All
four GNU package runners (25 cases) pass. See the
[source reversal](JOURNAL.md#gnu-callback-cleanup). Local GNU reversal: `676643b9a`. The following evidence
describes the former libc++ profile; it is not an active GNU integration defect.

- [ ] Associate with a matching upstream PR. Searched 2026-11-17 for
  component_interface_utils/libc++ PRs; no match found. The related Lyrical
  tracker [core#1538](https://github.com/autowarefoundation/autoware_core/issues/1538)
  and target-export discussion/PR #1540 concern broader/GCC/CMake compatibility,
  rather than this demonstrated member-pointer trait failure.

Local source fix: `5b15d677`, decay member-pointer arguments before binding. Package:
common/autoware_component_interface_utils, rclcpp.hpp. Upstream main checked
2026-11-17, file blob ae900b8fb2895f8da558049c836587a5cf85edbc; all six
member callback adapters still use std::bind(callback, instance, ...).
The tracker describes Ubuntu 26.04/GCC 15, Boost 1.90 and fmt 11. This finding
is demonstrated with Ubuntu 24.04, Clang 21.1.8/libc++, C++23 and Lyrical RCR;
it does not establish a failure in AWF's GCC environment.

Reproduce with the complete test_component_interface_utils suite, specifically
node_adaptor_create_subscription_member_callbacks. Both shared-pointer and
const-reference callbacks fail to compile in RCLCPP function_traits.hpp:
reference to overloaded FunctionT::operator() cannot be resolved. The named
rvalue-reference member pointer becomes an lvalue when passed to std::bind;
libc++ records a member-pointer reference in its binder template arguments,
which does not match RCLCPP's member-pointer binder trait specialization.

Move the member-function pointer into std::bind at all six member overloads,
including legacy init_sub/init_srv and returning subscription/service forms.
Member pointers are values, so this retains invocation/ownership semantics and
uses the already included utility header. Do not change callback signatures or
omit member-callback tests. The full 25-case utility suite passes after this
correction and declaring its proper interface runtime closure; the latter is
Bazel packaging, separate from the compile failure. The grouped command in the
pose-initialization JOURNAL entries reproduces the full suite. Motion's 118 and
pose initialization's 23 original C++ cases also pass with the corrected public
header. Both actual pose-initializer executables and all eleven expanded bridge
regression cases pass too. Humble/Jazzy, GCC/libstdc++ and upstream CMake builds
were not rerun.

### Trajectory-checker diagnostic fixture requires constexpr floating abs

Status, 2026-11-29: the seven original constexpr declarations have been restored.
All 25 original GNU package cases pass. See the
[source reversal](JOURNAL.md#gnu-checker-cleanup). Local GNU reversal: `168490879`. The following evidence
describes the former libc++ profile; it is not an active GNU integration defect.

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: the
  [current diagnostic test](https://github.com/autowarefoundation/autoware_universe/blob/main/planning/planning_validator/autoware_planning_validator_trajectory_checker/test/test_trajectory_checker_diag.cpp)
  retains constexpr std::abs for the forward-trajectory acceleration fixture.
  The Lyrical/toolchain trackers and scoped checker/constexpr PR search identify
  no matching fix. No submission is claimed.
- LLVM/libc++ 21.1.8/C++23 rejects that initializer because its floating abs
  overload is not constexpr, followed by six dependent initializer errors.
  Make those seven locals const; preserve the original std::abs call, formulas,
  inputs and every assertion. This avoids an unnecessary compile-time evaluation
  requirement in a runtime diagnostic test.
- All 25 original cases (seven direct and eighteen diagnostics) pass in 43.2
  seconds, followed by the complete 51-case/12-target consumer group, Cyclone
  DDS/Agnocast off, zero failures/skips/disabled cases. No older-toolchain result
  is implied. See the
  [source-fix journal](JOURNAL.md#2026-11-22-phase-732--trajectory-checker-fixture-math-portability).

### Calibration test sequential execution policy with libc++

Status, 2026-11-29: the original <execution> include and execution::seq call
are restored. All 22 original CPU/GPU cases and the live-node check pass with
the selected GNU runtime; see the [source reversal](JOURNAL.md#gnu-calibration-cleanup). Local GNU reversal: `fe06f9c6d`.
The test-only hunk of 9e4cb8df6 removed the execution policy because it was
unavailable in libc++ 21.1.8. The loop remained sequential and its assertions
were unchanged. This is historical evidence for that profile, not an active
GNU defect or a reason to revert the retained Lyrical source corrections.


<a id="vad-lyrical-exceptions-header"></a>

## TensorRT VAD: Lyrical exceptions header

- [ ] Associate a matching upstream issue/PR. Checked 2026-11-29: Universe main
  e7b5ec13a0a3bf9deecb089fada12b79e6cdc9e4 retains tf2/exceptions.h in
  e2e/autoware_tensorrt_vad/lib/coordinate_transformer.cpp. A repository-scoped
  VAD/tf2 PR search finds [#13209](https://github.com/autowarefoundation/autoware_universe/pull/13209),
  whose VAD changes add manifest dependencies only, and the unrelated node-design
  PR #12991; neither supplies this correction. The
  [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  is transition context, not a matching fix.

Clang 21.1.8/libstdc++ 13.3.0 with pinned Lyrical RCR fails at line 17 with
`fatal error: 'tf2/exceptions.h' file not found`. Replace this one include with
tf2/exceptions.hpp, retaining the implementation and exception handling. Replaying
the configured Bazel compile action for this translation unit succeeds; only the
existing tf2_ros/buffer.h deprecation warning remains. The complete native module
build and all five GPU/ROS/plugin cases subsequently pass, with zero failures,
skips or disabled cases, alongside both two-case resource companions. No upstream
submission is claimed. See the [source-fix experiment](JOURNAL.md#phase-916-vad-tf2)
and [module acceptance](JOURNAL.md#phase-916-vad-native). Local correction:
`799e0a599`.

## Diffusion Planner original test: Lyrical TF header

- [ ] Associate a matching upstream issue/PR. Checked 2026-11-29: Universe main
  e7b5ec13a0a3bf9deecb089fada12b79e6cdc9e4 still includes Quaternion.h in
  planning/autoware_diffusion_planner/test/preprocessing_utils_edge_case_test.cpp;
  a repository-scoped Diffusion Planner/Lyrical PR search finds no match.
  The [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  and [toolchain issue](https://github.com/autowarefoundation/autoware_universe/issues/13590)
  are related transition context, not a specific association.

On Ubuntu 24.04 x86_64, Clang 21.1.8/libstdc++ 13.3.0, C++23 and Lyrical RCR,
the original suite fails to compile because tf2/LinearMath/Quaternion.h is absent.
Replace that one include with tf2/LinearMath/Quaternion.hpp, retaining all
seventeen test sources and their assertions. The complete original runner then
passes 122 cases, zero failures/skips/disabled cases; the component and native
launcher build. This does not qualify models or end-to-end planning behavior.
Local correction: 1a1610001. See the [reproducer and evidence](JOURNAL.md#phase-916-diffusion-tf2).


## Diffusion Planner engine output requires writable model inputs

- [ ] Associate a matching upstream issue/PR. Checked 2026-11-29: Universe main
  e7b5ec13a0a3bf9deecb089fada12b79e6cdc9e4 still derives engine output from the
  ONNX parent directory. A repository-scoped Diffusion Planner/cache PR search
  returns related model/version work, not a matching separate-cache fix.

The helper in planning/autoware_diffusion_planner/src/inference/utils.cpp always
places the engine beside the selected ONNX file. TrtCommon requires opening
that output for writing, so an installed read-only model share cannot prepare
its engine there. This affects immutable/indexed deployment resources beyond
Bazel and is independent of the Lyrical transition.

Local source correction 01f643f52 adds model.engine_cache_directory and forwards
it through both TensorRT inference forms. Create the selected cache directory;
retain model-adjacent output when the option is empty for existing callers.
Changing the node parameter participates in the model-reload decision. The
caller owns model/GPU/SDK/profile identity; this is not content validation or
concurrent cache publication.

On x86_64 with Clang 21.1.8/libstdc++ 13.3.0, CUDA 13.2.2 and TensorRT 10.16.1.11,
all 122 original cases and four native GPU/ROS cases pass. The latter uses
read-only model inputs, a separate fresh cache, both FP32 model forms, saved
engine reload and live node output. Optional ORT/FP16, live cache-parameter
updates, ARM and the upstream CMake build are not qualified by this evidence.
See the [source-change reproducer](JOURNAL.md#phase-916-diffusion-cache) and
[complete module gate](JOURNAL.md#phase-916-diffusion-planner).


<a id="driving-mode-timeout-test-setup"></a>

## Driving-mode timeout tests depend on prior test initialization

- [ ] Associate a matching upstream issue/PR. Checked 2026-11-29: Universe main
  e7b5ec13a0a3bf9deecb089fada12b79e6cdc9e4 still omits local timeout setup in
  system/autoware_driving_mode_manager/test/test_core_task.cpp. The scoped
  driving-mode/timeout PR search finds the [package-creation PR #12718](https://github.com/autowarefoundation/autoware_universe/pull/12718),
  which is related history rather than a matching fix. No submission is claimed.

The original sixteen-case suite fails the platform-mode task's 0.5-second
kRunning assertion when that case precedes transition tests: its static timeout
remains zero. The transition helper happens to initialize one-/five-second
values, hiding the dependency with the original source registration order.
Assign and restore the intended timeout inside each of the two timeout cases,
without changing task code, assertions or production defaults. All sixteen
cases, both isolated timeout cases and ten shuffled full-suite iterations pass
with Clang 21.1.8/libstdc++ 13.3.0. This is test-order correctness, not a
Lyrical-specific implementation correction. Local correction: `dfe9d2e05`.
See the [reproducer and results](JOURNAL.md#phase-917-driving-timeout-tests).


<a id="redundancy-adapter-uninitialized-destruction"></a>

Local fix: `18d77bd81` (2026-11-30).

## Redundancy adapter destructor dereferences an uninitialized node

- [ ] Associate a matching upstream issue/PR. Checked 2026-11-30: Universe main
  e7b5ec13a0a3bf9deecb089fada12b79e6cdc9e4 retains the unconditional destructor
  log in system/autoware_redundancy_switcher_interface_plugins/src/redundancy_switcher/redundancy_switcher_adapter.cpp.
  A scoped RedundancySwitcherAdapter/destructor PR search finds no match.
  No submission is claimed.

Create a plugin through its factory and release it before initialize(). The UDS
adapter segfaults because node_ is null; GDB shows Node::get_logger reached from
RedundancySwitcherAdapter::~RedundancySwitcherAdapter. Guard the final log with
if (node_), preserving stop/join and initialized behavior. All fifty original
cases and both added factory/real-datagram cases pass; the protocol case also
passes with enabled Agnocast and the heap hook. This is valid C++ object-lifecycle
handling, independent of the selected ROS distribution. See the
[reproducer and verification](JOURNAL.md#phase-917-redundancy-plugin-lifetime).

<a id="generic-service-divider-override-signatures"></a>

Local fix: `4c119063b` (2026-11-30).

## Generic service divider: match RCLCPP virtual callback signatures

- [ ] Associate a matching upstream fix. Checked 2026-11-30: main
  e7b5ec13a0a3bf9deecb089fada12b79e6cdc9e4 retains the by-value service override.
- [ ] Submit the scoped finding if still useful alongside
  [PR 13419](https://github.com/autowarefoundation/autoware_universe/pull/13419).
  Its inspected diff deletes the custom client/service adapters in favor of
  Agnocast wrappers; this is related replacement work, not the same patch.

The selected Lyrical RCLCPP base callbacks accept const shared-pointer
references. The local GenericClient::handle_response and
GenericService::handle_request take values, so compilation rejects their override
specifiers and dependent construction sees abstract classes. Match both header
and implementation signatures, copy borrowed owners into the existing
callback/promise, and retain the request/response policy. This follows the
existing adapter's noted Jazzy API transition; it is not demonstrated as a
Lyrical-only defect. Reproduce with the local generic-service module and its
complete test suite; see [commands and evidence](JOURNAL.md#phase-917-divider-api).
All seven original cases and both added factory/component cases pass under the
selected GNU/Cyclone profile. No older-distribution compatibility result is
claimed. AWF's [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
and linked Universe tracker were inspected independently of this validation.

<a id="system-monitor-current-toolchain"></a>

### System monitor: current Boost/fmt compatibility

- [x] Associate Process/Asio adaptation with merged
  [universe#13591](https://github.com/autowarefoundation/autoware_universe/pull/13591)
  (merged 2026-11-10, reviewed 2026-11-30). Match its cross-version Process v1
  header, io_context and run()/system_error handling. Omit its independent
  process-stat exception-mask changes.
- [ ] Associate the direct Range include and fmt corrections with a matching
  upstream fix. Scoped monitor/fmt PR review and current memory-monitor source
  inspection on 2026-11-30 find no matching association; the Lyrical tracker
  [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
  is related transition work, not the fix.

Input: Universe snapshot 62a5739d4d5a34f27f6aa15702c8ff59fa4d862c,
package version 0.53.0, Linux x86_64/Lyrical, Clang 21.1.8/libstdc++ 13.3.0,
Boost 1.90 and fmt 12.2.0.bcr.1.rcr.0. The MSR reader lacks the direct header
for make_iterator_range. Memory/NVML format strings selected at runtime fail
fmt's consteval check; the voltage monitor's regex error enum has no formatter.
Include the used Range API, wrap the two selected strings with fmt::runtime,
and format the error code as an integer. Preserve format text and thresholds.

Reproduce/qualify through the full
[monitor gate](JOURNAL.md#phase-917-system-monitor): all component/reader targets
build; all 49 active original cases, three actual-runtime cases and three reader
help paths pass. Existing original drivers also require direct declared Boost
header inputs in Bazel; that declaration is separate from the source fix.
Current upstream memory source still has fmt::format(format, ...) when reviewed.
No colcon, older-Boost, ARM or upstream CI result is claimed.

<a id="system-monitor-path-lifetimes"></a>

### System monitor: dangling filesystem path strings

- [ ] Associate the lifetime correction with a matching upstream issue or PR.
  Current upstream MSR-reader inspection on 2026-11-30 still assigns a pointer
  from path.generic_string().c_str(); no matching association is identified.

The same selected source/toolchain diagnoses dangling pointers at the x86
thermal-directory, CPU-frequency-directory and MSR-device regex sites. The
returned temporary string dies at the declaration's semicolon, before regex
matching and match-result use. Keep a named std::string alive for that scope and
pass its c_str() to the existing cmatch API. This changes ownership, not path
patterns or device policy. The complete monitor gate above passes, including
fourteen CPU cases, actual status publication and the MSR help entrypoint.
Privileged MSR reads and the unselected ARM implementations are not qualified.

<a id="system-monitor-mount-resolution"></a>

### System monitor: equivalent mount paths and stacked device mappings

- [ ] Associate these corrections with matching upstream fixes. Reviewed current
  main and scoped HDD PRs on 2026-11-30; both limitations remain. Related
  [universe#13329](https://github.com/autowarefoundation/autoware_universe/pull/13329)
  introduces encrypted-storage handling but does not normalize these path
  spellings or descend stacked mapper devices.

The unchanged eight-case mount characterization runs against real read-only
mounts in a private namespace/chroot. Before the source correction, trailing
slashes, duplicate slashes and a symlink to the same mounted directory report
"not connected"; exact string matching against the kernel table loses their
filesystem identity. Canonicalize the configured path before matching. Keep a
real non-mount directory rejected rather than accepting any ancestor filesystem.

The mapper case reports /dev/dm-0 for an actual dm-1 -> dm-0 -> NVMe-partition
chain. A single sysfs slaves lookup stops at another virtual device, which cannot
supply the intended physical-device SMART/sysfs statistics. Follow the existing
first-slave policy through stacked mappings until a non-mapper is reached; guard
cycles and preserve error-code fallback on disappearing/unreadable sysfs entries.
Do not claim complete multi-device RAID/multipath selection.

Four original cases fail before the fix; all eight pass afterward without skips.
The complete 49-case original monitor suite and three runtime cases also pass.
See the [reproducible fixture and commands](JOURNAL.md#phase-917-system-monitor).
No host mount or original assertion is changed, and no physical SMART operation
or colcon test result is claimed.

<a id="adapi-visualizer-behavior-api"></a>

### ADAPI visualizer: current string behavior interface

- [ ] Associate this correction with a matching upstream issue or PR. Scoped
  visualizer searches and current
  [upstream source](https://github.com/autowarefoundation/autoware_universe/blob/main/visualization/autoware_adapi_visualizers/autoware_adapi_visualizers/planning_factors.py)
  inspection on 2026-11-30 find no matching association; that file still uses
  obsolete integer constants, factor.type and SteeringFactor.TRYING.

The selected local ADAPI messages expose PlanningBehavior/string behavior and
three steering status constants. The visualizer references 26 absent enum names
and a removed type field, preventing import or callbacks with those messages.
Use current behavior strings, retain the original colors/offset geometry and
show user-defined behavior strings verbatim. This is a message-API compatibility
issue, not a demonstrated Lyrical-specific regression.

The complete [visualizer gate](JOURNAL.md#phase-917-adapi-visualizers) passes three
real ROS marker/entrypoint cases plus the original PEP257 test; preserve the
original explicit copyright skip. The transformation provider's two numerical
cases also pass. No RViz interaction or older-message compatibility is claimed.


<a id="localization-message-filters-headers"></a>

## Localization evaluator: current message_filters headers and QoS

Local correction: `7387b3946` (2026-11-30).

- [x] Associate the three include replacements with
  [Universe PR #10586](https://github.com/autowarefoundation/autoware_universe/pull/10586).
  Its actual diff changes the same evaluator header to subscriber.hpp,
  sync_policies/approximate_time.hpp and synchronizer.hpp. The PR was closed
  without merging on 2025-10-14. Current main still contains the old includes
  when inspected on 2026-11-30.
- [x] Complete local compilation and both original cases with the selected
  GNU/Cyclone profile. No upstream submission is recorded.

The Phase 9.18 localization test compilation fails with subscriber.h not found.
The selected message_filters 7.4.2-1.rcr.0 source and Bazel exports contain only
.hpp versions of all three included message_filters headers. Its Subscriber
constructors also require rclcpp::QoS, while this evaluator passes the underlying
rmw_qos_profile_t. Replace the filenames and pass the existing QoS{1} objects
directly, preserving policy, synchronization, dependencies and tests. PR #10586
matches the header changes only; a scoped message_filters/QoS PR search on
2026-11-30 finds no matching constructor correction for this evaluator. This is a
current ROS API compatibility issue rather than a missing Bazel dependency.
Both [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
and [Universe#13620](https://github.com/autowarefoundation/autoware_universe/issues/13620)
are related Lyrical trackers; the older PR supplies the matching patch scope.
See the [reproducer and qualification](JOURNAL.md#phase-918-localization-headers).
The full component/command/index build and both original cases pass in the
111-target/sixteen-runner group. No older ROS or colcon result is claimed.


<a id="carla-camera-logger"></a>

## CARLA camera combiner: current rclpy logger method

Local correction: `5881ad236` (2026-11-30).

- [ ] Associate the single-call correction with a matching upstream issue/PR.
  Current [upstream source](https://github.com/autowarefoundation/autoware_universe/blob/main/simulator/autoware_carla_interface/src/autoware_carla_interface/multi_camera_combiner_node.py)
  still uses warn; a scoped matching-PR search returns no result on 2026-11-30.
- [x] Verify the actual waiting-for-input and six-camera output paths with
  selected Lyrical rclpy/Cyclone DDS. No upstream submission is recorded.

With five of six camera streams available, the timer invokes
RcutilsLogger.warn, which does not exist in the selected rclpy. It raises
AttributeError before normal readiness handling completes. Replace that one
call with warning, preserving log text, throttling and behavior. The related
[Autoware Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
and [Universe tracker](https://github.com/autowarefoundation/autoware_universe/issues/13620)
provide migration context; neither is a matching patch association.

The [package gate](JOURNAL.md#phase-9182-camera-logger) passes all 27 unchanged
original cases, four added runtime/entrypoint cases and three native launch
checks. It exercises the formerly failing readiness branch, verifies pixel
ordering after the sixth camera and starts/stops the actual camera executable.
Older ROS distributions, colcon and a live CARLA server are not qualified here.

<a id="rviz-portable-widget-includes"></a>

## RViz panels: portable Qt widget includes

Local correction: `be49e2efa` (2026-11-30).

- [x] Associate the scope with the Qt-5/Qt-6 transition item in
  [Universe#13620](https://github.com/autowarefoundation/autoware_universe/issues/13620),
  related to [Autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404).
- [ ] Associate a matching source PR. Scoped package/Qt PR searches find no match
  on 2026-11-30; no submission is recorded.

The selected Qt 6.10.2 build fails at qt5/QtWidgets/QComboBox in the bag-time
manager panel. Its header/source and the traffic-signal publishing panel header
embed Qt's installation prefix in widget includes. Use canonical widget headers
such as <QComboBox>/<QLabel>/<QWidget>; preserve QObject/slot logic and CMake.
Current upstream still has the prefixed includes in the
[bag header](https://github.com/autowarefoundation/autoware_universe/blob/main/visualization/autoware_bag_time_manager_rviz_plugin/src/bag_time_manager_panel.hpp),
[bag source](https://github.com/autowarefoundation/autoware_universe/blob/main/visualization/autoware_bag_time_manager_rviz_plugin/src/bag_time_manager_panel.cpp)
and [traffic panel header](https://github.com/autowarefoundation/autoware_universe/blob/main/visualization/tier4_traffic_light_rviz_plugin/src/traffic_light_publish_panel.hpp)
when checked on 2026-11-30. The tracker is transition context, not a matching patch.

Both packages pass their factory and initialized public workflows under
Clang 21.1.8/libstdc++ 13.3, Lyrical, Qt 6.10.2 and Cyclone DDS: actual
pause/resume/rate requests and map-driven traffic-signal GUI/publication/reset.
See the [reproducer and rule boundary](JOURNAL.md#phase-919-qt-includes).
Older Qt and colcon/CMake builds were not run.

<a id="feature-display-marker-duration"></a>

## Feature-cloud display: current MarkerCommon duration API

Local correction: `312be17ae` (2026-11-30).

- [ ] Associate a matching upstream PR. Scoped package/chrono and MarkerCommon
  PR searches on 2026-11-30 find no match. No submission is recorded.

The source and moc translation units of tier4_perception_rviz_plugin reject
float arguments to RViz 15.2.6's MarkerCommon::update, which accepts nanoseconds.
Current [upstream caller](https://github.com/autowarefoundation/autoware_universe/blob/main/visualization/tier4_perception_rviz_plugin/include/tier4_perception_rviz_plugin/object_detection/detected_objects_wf_display.hpp)
still forwards float seconds when inspected on 2026-11-30. This extends the
previously demonstrated planning/perception caller issue to another package;
[Universe#13620](https://github.com/autowarefoundation/autoware_universe/issues/13620)
is related Lyrical context, not a matching patch.

Retain the older float call through a templated invocability check and convert
seconds to nanoseconds for the current API. Preserve geometry, lifetimes and
original assertions. Both the factory and actual feature-cloud/colorbar companion
pass, including Intensity/Cluster/Flat rendering under the selected GNU/Qt6
profile. The complete shared RViz suite also passes all 28 runners.
[Exact source diagnosis and acceptance](JOURNAL.md#phase-919-marker-duration).
Older SDK/colcon execution is not claimed.

<a id="camera-view-update-duration"></a>

## Bird-eye controller: match the scheduler's update signature

Local correction: `a9b7c60b3` (2026-11-30).

- [ ] Associate a matching upstream PR. A scoped camera/update PR search finds
  no match on 2026-11-30; no submission is recorded.

Current [upstream bird-eye controller](https://github.com/autowarefoundation/autoware_universe/blob/main/visualization/tier4_camera_view_rviz_plugin/src/bird_eye_view_controller.cpp)
still overrides float update and forwards floats to its base. RViz 15.2.6's
FramePositionTrackingViewController overrides the nanosecond API, so compilation
rejects that call. A conversion only at the base call would still let the new
scheduler bypass the derived float override and its custom camera update.

Deduce the SDK base member's common argument type and use it in the override's
declaration/definition. Forward the exact SDK durations and retain updateCamera;
no ROS-release cutoff or camera geometry change is required. The
[Lyrical tracker](https://github.com/autowarefoundation/autoware_universe/issues/13620)
is related context only. All four controller/tool factories initialize and
unload, and the real view-manager workflow passes both tool activations. A
ViewController-pointer update must move the bird-eye camera to (7,3,500) after
X/Y changes and preserve orthographic projection, exercising actual dispatch.
[Reproducer and current GNU/Qt6 gate](JOURNAL.md#phase-919-camera-duration).
Older SDK/CMake builds were not run; no cross-version test result is implied.

<a id="traffic-light-hsv-rgb-order"></a>

## Traffic-light HSV backend interprets RGB input as BGR

Local source correction: cfba0ffa2, ColorClassifier::filter_hsv and its existing RGB fixtures. Validation date:
2026-12-01. This is a color interpretation defect independent of ROS distribution.

- [ ] Associate with a matching AWF PR. Checked 2026-12-01: upstream main
  `2dc8d11d9dc7161e73a79a28b00b68bccb13baac` still uses
  [BGR2HSV](https://github.com/autowarefoundation/autoware_universe/blob/2dc8d11d9dc7161e73a79a28b00b68bccb13baac/perception/autoware_traffic_light_classifier/src/classifier/color_classifier.cpp#L65),
  while its [ROS adapter supplies RGB8](https://github.com/autowarefoundation/autoware_universe/blob/2dc8d11d9dc7161e73a79a28b00b68bccb13baac/perception/autoware_traffic_light_classifier/src/traffic_light_classifier.cpp#L64).
  Bounded RGB2HSV/BGR2HSV and classifier RGB/HSV PR searches find no matching fix.
- Related only: [#12851](https://github.com/autowarefoundation/autoware_universe/pull/12851)
  extracts orchestration from the ROS node; [#13056](https://github.com/autowarefoundation/autoware_universe/pull/13056)
  moves logging/dynamic reconfiguration. Neither corrects this conversion.
  [Lyrical#7404](https://github.com/autowarefoundation/autoware/issues/7404) and
  [toolchain#13590](https://github.com/autowarefoundation/autoware_universe/issues/13590)
  provide no matching channel-order fix.

Reproducer: use RGB8 red input through either real node caller. The ordinary
adapter converts to RGB and the debug caller explicitly converts a BGR crop to
RGB; the HSV filter swaps its red/blue interpretation. Neutral gray fixtures
cannot detect this. Original direct color fixtures generate BGR and therefore
mirror the bug. Use RGB2HSV once in the filter and HSV2RGB in those fixtures,
retaining every assertion and HSV threshold. Both mask rendering and classified
color then share the correct RGB contract.

The actual indexed debug gate now classifies a real red ROI and exits cleanly
with q; the full GUI-profile consumer gate preserves all 60 original cases and
existing GPU/HSV/pipeline behavior. The final headless and CPU profiles also pass; see the
[complete module evidence](JOURNAL.md#phase-9202-classifier-profiles). No model, precision or morphology change is required.

<a id="switchable-main-constructor-shutdown"></a>

## Switchable main creates an executor after constructor shutdown

Local correction: 9d7da4bc1, autoware_agnocast_wrapper's original standalone-main
template. Verified 2026-12-01. This is a lifecycle defect independent of ROS
distribution, exposed by learned-shape build_only preparation.

- [ ] Associate a matching AWF PR. Current
  [autoware_core main](https://github.com/autowarefoundation/autoware_core/blob/29db97df8f1be510bc25b9752bba37b75edbd596/common/autoware_agnocast_wrapper/templates/node_main_switchable.cpp.in)
  still constructs an executor unconditionally after the component constructor.
  Bounded agnocast/shutdown and node_main_switchable/build_only PR searches find
  no matching correction on 2026-12-01; no submission is recorded.
- Related only: [core#1415](https://github.com/autowarefoundation/autoware_core/pull/1415)
  adds mode-agnostic init/shutdown and moves runtime ownership out of inline
  headers. Its API supports this fix but does not handle constructor completion.
  The [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
  is transition context, not a matching lifecycle fix.

Reproduce with a component whose constructor finishes one-shot work and calls
shutdown. The factory succeeds, but a subsequent RCLCPP executor constructor
throws RCLError because it creates a guard condition in the stopped context.
An AgnocastOnly executor instead attempts to register after its signal handler
has stopped. A completed engine file does not establish successful process exit.

After factory validation, check autoware::agnocast_wrapper::ok() before creating
an executor. Return zero when the constructor already stopped the runtime;
ordinary destruction retains the node before its ClassLoader. Keep factory
lookup and construction exceptions on their nonzero paths. Do not restart the
context or patch individual model nodes to avoid their intended build-only exit.

The root regression reproduces the defect before the fix in wrapper/plain-ROS
constructor variants across both runtime modes. Afterward, all eight child
profiles pass, including actual timer execution for a normal live context and
nonzero constructor errors. The complete wrapper gate also passes all 37 C++
cases in each backend and all 66 Python launch cases. Enabled tests use actual
device/module 2.4.1 and the declared native-only heap hook. The real learned-shape
cold/warm command passes as well. See the
[reproducer and full module evidence](JOURNAL.md#phase-9202-constructor-shutdown).
The template is shared with CMake's switchable-main path; CMake builds are not
part of this local verification.

<a id="nebula-toolchain-portability"></a>

## Nebula portable pi and direct Boost.Format include

- [x] Associate with [tier4/nebula#545](https://github.com/tier4/nebula/pull/545),
  merged 2026-11-13. Reviewed 2026-12-01. The matching implementation is
  [2c5d2fb0](https://github.com/tier4/nebula/commit/2c5d2fb0c7b1b5602e2676445e928d9464da6401).

Local input is Nebula 1.2.0 at c9721ebfb1ec929057f4371b309fc9bc759be80a.
Clang 21.1.8/libstdc++ 13.3.0 against the glibc-2.34 SDK cannot compile the
original M_PIf angle fixture. Boost 1.90 also exposes the hardware interface's
missing boost/format.hpp include. Adopt the exact matching three-file upstream
subset: pi_f, its test use and the explicit include. Leave other sensor changes
outside this task. AWF's [Lyrical tracker](https://github.com/autowarefoundation/autoware/issues/7404)
is transition context; PR545 is the specific matching fix.

Reproduce with the local nebula_core_decoders original_angles_test and
nebula_velodyne_hw_interfaces original_velodyne_hw_interface_test targets under
the GNU runtime/no-agnocast profile. All 52 decoder cases and four hardware-helper
cases pass after the fix; all three golden-PCD cases and the actual three-node
packet companion also pass. See the
[experiment](JOURNAL.md#phase-9211-nebula-portability) for the source boundary.
The same signed-off source-fix commit contains this finding and its local patch.

<a id="nebula-filesystem-compatibility"></a>

## Nebula original decoder fixtures and removed rcpputils paths

- [ ] Associate a specific upstream fix. Reviewed 2026-12-01: the Lyrical tracker,
  tier4/nebula PR searches for filesystem/Lyrical and current main showed no
  matching fix. Related PCL-removal PR401 does not establish filesystem support.

The local Nebula 1.2.0 snapshot uses rcpputils::fs::path and path.exists() in all
three Velodyne decoder fixtures. Lyrical's selected rcpputils 2.14.5-1.rcr.2
removes that API, causing original tests to fail compilation. Use the already
included standard filesystem API and remove the unused legacy helper include.
The three sources still contain the old calls at inspected upstream main
[6d05e9cc](https://github.com/tier4/nebula/blob/6d05e9ccd663d4ae5e57aac9d9250126d1c5b636/src/nebula_velodyne/nebula_velodyne/tests/velodyne_ros_decoder_test_vlp16.cpp).
The search result is bounded, not proof that no other upstream work exists.

Reproduce through @nebula_velodyne//:original_vlp16_test,
original_vlp32_test and original_vls128_test with the selected Lyrical/GNU
runtime/no-agnocast profile. All three original bag-to-PCD cases pass after the
fix, preserving reference data and assertions. No Humble/Jazzy CMake build was
performed. The [experiment](JOURNAL.md#phase-9211-nebula-filesystem) explains the
minimal adaptation. This finding and patch share their signed-off source-fix commit.

<a id="clustering-tracker-channel"></a>

## Clustering-only launch declares the same tracker channel twice

- [x] Associate with merged [autoware_launch#2008](https://github.com/autowarefoundation/autoware_launch/pull/2008),
  [8f7c6e01](https://github.com/autowarefoundation/autoware_launch/commit/8f7c6e01a2ce4afc0b7b5d95d98417b075933bbd),
  merged 2026-10-26 and reviewed 2026-12-01. Adopt its matching two-line change.

Local input is autoware_launch 0.53.0 at 45bd52eb298a9700c51eef556734c6cb0e4af364.
Selecting lidar_detection_model=clustering assigns lidar_clustering to detection01
and detection03. The tracker constructor redeclares that channel's flags and fails.
Disable the DNN slot with channel none for this selection; leave the existing
clustering slot active. The full real NDT/perception companion produces nonempty
tracks/predictions after this change, and all 63 original tracker cases pass
under the selected GNU/Lyrical/Cyclone profile. This is a specific launch fix,
not a general Lyrical change. See the [experiment](JOURNAL.md#phase-9211-clustering-channel).
The signed-off source-fix commit containing this entry identifies the local patch.

<a id="tracker-zero-ros-time"></a>

## Tracker time windows before the first simulated clock

- [ ] Associate a specific upstream fix. Reviewed 2026-12-01: repository PR
  searches for tracker/negative time and tracker/clock/zero found related timing
  work, including PR13259, but no matching epoch-underflow fix.

Local source is autoware_universe 0.53.2 at
62a5739d4d5a34f27f6aa15702c8ff59fa4d862c. Starting the tracker with
use_sim_time=true before /clock throws "cannot store a negative time point in
rclcpp::Time" from InputManager's now-minus-three-seconds constructor. The
first-second window and rewind cutoffs use the same invalid arithmetic.
The inspected [upstream source](https://github.com/autowarefoundation/autoware_universe/blob/f207b0f9971a1b82bdfaf9b6d370d2128aab2929/perception/autoware_multi_object_tracker/src/processor/input_manager.cpp)
still contains these subtractions. Related timing-window work is not this fix.

Reproduce with //bazel/tests/autoware_multi_object_tracker:zero_clock_test against
the original source, or the actual replay product started before its clock.
Both regression cases initially throw. Bound timestamp cutoffs at zero while
retaining the clock type, and compare age as a signed duration. Both regressions
and all 63 original tracker cases pass with Clang 21.1.8/libstdc++ 13.3.0,
Lyrical and Cyclone DDS. The full recorded-data product also emits real tracks
and shuts down cleanly. No older-distribution CMake build or complete bag-loop
state-reset qualification is claimed. See the
[experiment](JOURNAL.md#phase-9211-tracker-zero-clock). This finding and patch
share their signed-off source-fix commit.

## Architecture-dependent nearest-point test fixture

- [ ] Associate a matching upstream correction. Checked 2026-12-08: upstream
  main retains the original fixture; no matching fix was identified.

Local source fix: `ef7724124`, autoware_trajectory's
Trajectory.FindFirstNearestIndexLollipopTrajectory. The circular fixture queries
its center but asserts one particular arc coordinate. Native x86-64 returns the
expected 16.9315 m; ARM returns 16.205061501351132 m, failing the 5 mm tolerance.
Nearly equal radial distances permit roundoff to select different coordinates.
Move the final query slightly off-center and compute the unique expected arc
analytically. Preserve the tolerance, all five query subcases and yaw/distance
assertions; production search code is unchanged.

Both complete original suites pass all 293 cases with Clang 21.1.8/libstdc++
13.3.0: native x86-64 and AArch64 in the pinned Ubuntu VM, with no errors, failures
or skips. The original [upstream test](https://github.com/autowarefoundation/autoware_core/blob/main/common/autoware_trajectory/test/test_utils_find_nearest.cpp)
has blob 67cad8030c9fdab15a69de8be1e098d802a0262d on the inspection date.
[core#578](https://github.com/autowarefoundation/autoware_core/pull/578) contains
the original expected literal. The Lyrical tracker's
[core#1574](https://github.com/autowarefoundation/autoware_core/pull/1574) changes
constructors for C++20 and is related toolchain work, not this fixture correction.
This finding concerns portable numerical tests, not a Lyrical algorithm defect.
See the [reproduction and complete module evidence](JOURNAL.md#phase-83-unique-nearest-fixture).


## Linspace endpoint under fused arithmetic

- [ ] Associate a matching upstream correction. Checked 2026-12-08: main
  retains the original calculation; scoped linspace and FMA PR searches find
  no matching fix. No upstream submission is recorded.

The [upstream range.hpp](https://github.com/autowarefoundation/autoware_utils/blob/main/autoware_utils_math/include/autoware_utils_math/range.hpp),
blob 9828435d4a32734ca6c626ca2c40f3854d258401, calculates every sample as
start + i * step. Its existing descending 1-to-0 fixtures with six and eleven
samples return -5.551115123125783e-17 at the final sample under fused arithmetic,
failing the original EXPECT_DOUBLE_EQ-to-zero assertions. The failure occurs
on ARM and in a native x86-64 actual-header reducer compiled with -O1 -mfma;
it does not require QEMU or a ROS API change.

For num >= 2, assign the final sample to the already converted stop_double.
Preserve the zero/one-sample behavior, interior calculation and original tests;
do not relax tolerances or disable contraction globally. The complete original
40-case suite passes on native x86-64, native x86-64 with FMA enabled for test
translation units, and AArch64 in the pinned Ubuntu VM. All reports have no
errors, failures, skips or disabled cases. Toolchain: Clang 21.1.8/libstdc++
13.3.0, C++23, runtime/no-agnocast and Cyclone DDS. No physical ARM or colcon
qualification is claimed.

This finding and its implementation correction share their signed-off source
commit. See the [diagnosis and complete module evidence](JOURNAL.md#phase-83-linspace-endpoint).


## QuickHull recursion under fused arithmetic

- [ ] Associate a matching upstream correction. Checked 2026-12-08: main
  retains the original partition; scoped QuickHull and FMA PR searches find
  no matching fix. No upstream submission is recorded.

The [upstream alternative geometry implementation](https://github.com/autowarefoundation/autoware_utils/blob/main/autoware_utils_geometry/src/geometry/alt_geometry.cpp),
blob 6034827a0bef01266fe03832def6903f1e34370d, partitions the selected
farthest point along with all other points. Its original eleven-point
convexHull fixture crashes on AArch64 with the selected Clang at -O1.
Fused arithmetic can make a pivot's self-cross positive: for the fixture's
(2.4, 1.7) pivot relative to (2.0, 1.3), the residual is
8.88178419700126e-18. A reduced trace then repeats a one-point recursive
partition instead of making progress. Disabling contraction makes the
filtered original ARM case pass, which is diagnostic evidence rather than
the proposed fix.

Exclude the chosen pivot explicitly from both child partitions. Comparing
the exact selected element's address preserves distinct near-coincident points
and guarantees strictly smaller recursive inputs without changing predicates,
tolerances or global compiler flags. The original complete geometry suite
passes all 80 active cases on native x86-64 and AArch64 in the pinned Ubuntu
VM, with Clang 21.1.8/libstdc++ 13.3.0 and C++23. Both retain the same two
pre-existing disabled polygon-intersection cases; there are no errors,
failures or skips. No source tests are changed.

[utils#27](https://github.com/autowarefoundation/autoware_utils/pull/27),
[utils#55](https://github.com/autowarefoundation/autoware_utils/pull/55) and
[utils#58](https://github.com/autowarefoundation/autoware_utils/pull/58) concern
Boost's convex-hull API/strategy compatibility, not this alternative QuickHull
partition. This is a portable algorithm-progress defect, not a demonstrated
Lyrical-only API issue. This finding and its correction share their signed-off
source commit. See the [diagnosis and complete module evidence](JOURNAL.md#phase-83-quickhull-progress).

### Standalone CIE service QoS in Lyrical tests

- [ ] Associate an upstream fix for the service and client fixtures in
  `cie_thread_configurator/test/test_util.cpp`. At CIE revision `06713baf`,
  the fixtures pass the RMW profile to rclcpp. The Lyrical overload takes the
  C++ QoS object. Pass ServicesQoS directly on rclcpp 32 and retain the
  existing profile for older versions. The original nine callback-group
  identification cases passed on native x86-64 with Cyclone DDS and Agnocast.

### Standalone CIE executor overloads on Lyrical

- [ ] Associate an upstream change for the rclcpp executor overrides at
  [CIE revision 06713baf](https://github.com/autowarefoundation/callback_isolated_executor/tree/06713baf54be962afe041b2b256671310489fd32).
  Lyrical's add/remove node and callback-group overloads take shared pointers by
  const reference. Match the base class signature on rclcpp 32 and retain the
  older signatures for earlier releases. The original launch test exercised
  isolated callback threads, echoed messages and process shutdown on x86-64.
