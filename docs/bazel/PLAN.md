# Autoware + Bazel integration experiment

## Goal

Build a useful Autoware subset with Bazel on Ubuntu 24.04 x86_64, using ROS 2
Lyrical packages from the ROS Central Registry where practical. The experiment
should produce pinned, repeatable builds and a relocatable native runtime
bundle, with thin OCI packaging of the same application closure, and eventually
a planning simulator working through AWF's documented user workflow, backed
by repeatable headless behavior checks. Native building and execution should
not require a container. After the x86 experiment, target software build
compatibility with JetPack 7.2.1, a release supporting Jetson Thor. Physical
Thor hardware is not required to complete this experiment.

Phase 9 inventories the complete tracked autoware_universe package set and
integrates its selected x86 profiles and required dependency closure. BEVFormer
is explicitly deferred; its module gate remains incomplete. The dated
[coverage ledger](UNIVERSE_COVERAGE.md) accounts for all 244 current ROS packages;
future snapshot changes require a refreshed inventory. Build declarations alone
do not establish complete package or vehicle behavior qualification.

## Method

Advance one runnable slice at a time. Each phase begins with the smallest target
that can answer its open questions. A choice becomes a project decision only
after this branch has exercised it. Failed approaches and their evidence belong
in JOURNAL.md; durable decisions and their reasons belong here.

For every slice:

1. Define the behavior and dependency boundary.
2. Add the minimum workspace, rule, or source changes required.
3. Build and test in a clean environment.
4. Run a behavior check when the target is executable.
5. Journal commands, results, and diagnosed failures before committing.

<a id="cpp-runtime-qualification"></a>

## C++ runtime qualification (complete, 2026-11-29)

Qualify Clang 21.1.8 with one libstdc++ 13.3.0 application runtime on the
existing Linux x86_64/glibc 2.34 platform before Phase 9.16. Keep compiler,
CUDA/TensorRT and architecture pins fixed. Generic C++/Rust/Python and graphics
checks, the five-runner ROS baseline and seven-runner SDK/plugin gate pass.
The root-selected GNU provider now serves TensorRT, embedded Python and graphics.
Direct SDK behavior and stock CUDA/Eigen header checks justify removing the
Point2Voxel C adapter, private GNU platform transitions and unused libc++ patches.
Retain the independent TensorView Clang lambda correction.
Core qualification exposed a Clang inline-namespace defect in the source-built
GNU filesystem implementation. A GCC-13.3.0-only source workaround now passes
directory traversal in target/build-tool probes and QtCore header generation;
see the same experiment for the matching upstream compiler fix.

All four scoped libc++ reversals pass their package gates. All 194 ordinary
core runners pass; both enabled CUDA-blackboard runners and their payload
companion pass with the heap hook. Plotting/embedding's four runners pass after
removing the obsolete deep-binding shim. The enabled wrapper passes 37 cases,
the full typed Agnocast bridge passes eleven, and all six RCLCPP native behavior
runners plus both enabled API peers pass. The final affected SDK/GPU/model gate
passes all 74 runners (347 XML cases), followed by all three enabled GPU/fusion
transport runners (ten cases), with no dependency-related skips. Preserve the
original disabled/unsupported cases reported by the core/cleanup suites.

This completes the selected x86 GNU gate, not full simulator, deployment, ARM or
remaining Universe qualification. Phase 9.16 is complete. See the [experiment](JOURNAL.md#unified-gnu-runtime).

<a id="libcpp-cleanup"></a>

### Cleanup of libc++ workarounds (complete, 2026-11-29)

The four narrow reversals pass their complete package suites under the GNU
profile, including the existing GPU/node and plugin-loading companions. Keep
their module details separate from the wider runtime qualification:

- [x] Remove the goal-planner module's libc++-only -fexperimental-library option.
  Its 15 active original cases and real plugin-loading check pass; preserve the
  two original disabled map-utility cases.
- [x] Restore the six original component-interface member callback bindings,
  reversing only the std::move additions from 5b15d6774. All four original
  runners (25 cases) pass with the selected GNU runtime.
- [x] Restore execution::seq and its execution header in the calibration-status
  classifier test helper, reversing only that part of 9e4cb8df6; retain its
  Lyrical header and QoS fixes. All 22 original cases and the live-node check pass.
- [x] Restore the trajectory-checker fixture's original constexpr declarations
  from before 7d6c78100. All 25 original cases pass with the selected GNU profile.
- [x] Reclassify associated UPSTREAM_AWF findings after the validated reversals.
  Separate observations limited to the former libc++ profile from active
  findings. Split mixed findings so broader fixes retain their evidence and
  associations; link retired details to the journal rather than erase evidence.

Retain unused experimental-header removals and changes beneficial beyond libc++:
direct standard includes, const-correct comparisons, order-independent tests,
standard filesystem usage, and required ROS/toolchain or implementation fixes.
Only the identified hunks were reversed; mixed compatibility commits retain
their broader fixes. See the module entries for [callbacks](JOURNAL.md#gnu-callback-cleanup),
[constexpr checks](JOURNAL.md#gnu-checker-cleanup), [calibration](JOURNAL.md#gnu-calibration-cleanup)
and [goal planning](JOURNAL.md#gnu-goal-planner-cleanup).

## Documentation roles

- PLAN.md defines the Bazel adoption strategy, phase boundaries, and durable
  decisions supported by experiment evidence.
- JOURNAL.md is the adoption guide for a non-Bazel Autoware tree: it records
  chronological to-dos, milestones, experiments, failures, decisions, and
  verification needed to introduce Bazel successfully.
- DEVELOPING.md is the short daily-work entry point; linked development/ topic
  references hold detailed steady-state procedures for supported targets.
  Keep one authoritative procedure and link to it; adoption sequencing and
  experiment history stay in PLAN/JOURNAL. Follow the
  [documentation conventions](../../AGENTS.md#documentation-conventions).
- UPSTREAM_RCR.md and UPSTREAM_AWF.md contain only demonstrated findings useful
  outside this repository.

## Before starting your integration

Use this checklist before the first BUILD file in a non-Bazel checkout. Follow
[the working rules](../../AGENTS.md#working-rules) and the current decisions below;
the linked journal entries explain their evidence without repeating it here.
Historical entries describe the conventions used at the time. Apply current
conventions from the outset, but introduce technical dependencies and patches
only when your current target demonstrates the need.

- [ ] Keep daily-work guidance short and link to authoritative topic procedures;
  keep adoption evidence separate. See the
  [documentation conventions](../../AGENTS.md#documentation-conventions).
- [ ] Inspect recorded schemas, packet/cloud level, calibration/map pairing and
  sensor-clock versus storage-envelope epochs before composing a replay product.
  See [LiDAR replay](development/simulation.md#lidar-sensor-replay) and its
  [input-contract evidence](JOURNAL.md#phase-9211-replay-inputs).
- [ ] Prefer maintained dependency rules for cross execution; keep ordinary
  compiled targets and explicit test composition. Expose reusable fixtures
  without metarepository consumer paths; see the [layout rules](../../AGENTS.md#repository-layout) and
  [platform convention](development/build-rules.md#target-and-execution-platforms).
  Select guest runtime data independently of native controllers; see the
  [graphics-runtime composition evidence](JOURNAL.md#phase-83-guest-graphics).
- [ ] When separating test build and execution, preserve the full suite,
  environment, runfiles and native timeout; distinguish launcher/XML evidence
  from Bazel test summaries. See [standalone execution](development/testing.md#run-a-built-local-test-after-bazel-exits)
  and its [experiment](JOURNAL.md#tensorrt-unused-major-definition).
- [ ] Select vendor SDK releases independently of CPU profiles; catalog only
  qualified release/target pairs and reject unsupported combinations. See the
  [TensorRT selection convention](development/gpu-models.md#tensorrt-sdk-and-native-tests)
  and [catalog evidence](JOURNAL.md#tensorrt-version-catalog).
- [ ] Treat ABI/layout measurements as target data even when their driver is native;
  see the [platform convention](development/build-rules.md#target-and-execution-platforms)
  and [compile-only allocator probe](JOURNAL.md#phase-83-foonathan-layout).
- [ ] Use well-posed numerical fixtures for exact minimizer assertions; test valid
  result sets when ties matter, preserving meaningful tolerances. See the
  [nearest-point fixture](JOURNAL.md#phase-83-unique-nearest-fixture).
- [ ] Fix workload/budgets before runtime-load acceptance; verify input pace,
  observer overhead and delivery, inspecting wait-set work when needed, then
  retain every fresh trial. See
  [declared-rate load](development/simulation.md#declared-rate-replay-load) and its
  [measurement evidence](JOURNAL.md#phase-9214-replay-load).
- [ ] Prepare related packages in batches while retaining complete module gates
  and separate commits. See [daily verification](DEVELOPING.md#daily-build-test-and-run-loop).
- [ ] For product recovery gates, require fresh output stamps, explicit state
  transitions and owned-process/actor cleanup. See
  [runtime failure gates](development/simulation.md#carla-failure-and-recovery-gate) and
  [their evidence](JOURNAL.md#phase-9213-carla-failures), including
  [actual interrupt-delivery grace](JOURNAL.md#phase-9214-launch-shutdown).
- [ ] Separate external runtime fixtures from product dependencies. Require a
  dedicated instance, explicit endpoint and fresh live-test execution. See
  [external simulator fixtures](development/simulation.md#external-simulator-fixtures).
- [ ] Prefer standard/maintained rules before local test helpers; separate build
  metadata/action declarations from executable processing. Minimize dependency
  drift and keep components on standard APIs. Preserve consumer interfaces
  without requiring a particular acquisition tool.
  See [build-support languages](development/build-rules.md#build-support-languages) and the
  [interface analysis-test experiment](JOURNAL.md#phase-920-interface-analysis).
  The [dependency review](JOURNAL.md#dependency-portability-cleanup) records
  retained runtime adapters and the limits of registry substitutions.
- [ ] Select optional sources, definitions, SDK/runtime inputs, commands and installed
  components together; resolve indexed resources only for selected backends and
  verify enabled and default profiles. See the
  [backend convention](development/gpu-models.md#diffusion-optional-onnx-runtime-backends) and
  [conditional resource defaults](JOURNAL.md#phase-9211-optional-model-indexes);
  [provider/index evidence](JOURNAL.md#phase-9202-onnxruntime-sdk);
  [CPU/window profiles](development/packages.md#classifier-cpu-and-window-tool-profiles).
- [ ] Inventory required tests excluded by wildcard selection and pass their
  labels explicitly. Check exit status and expected runner results as well.
  See [required test selection](development/testing.md#required-test-selection),
  [CARLA dependency evidence](JOURNAL.md#phase-9182-cv-bridge) and
  [ARM crate selection](JOURNAL.md#phase-83-configurator-platforms).
- [ ] Select local dependency snapshots and inventory missing Bazel support.
  [Root dependency groups and adjacent overrides](development/build-rules.md#dependency-declarations);
  [evidence: declaration ownership groups](JOURNAL.md#2026-11-26-root-dependency-groups-and-deployment-fragment);
  [evidence: local source selection](JOURNAL.md#2026-11-26-root-local-dependencies-without-placeholder-versions);
  [valid build-rule minimum versions](JOURNAL.md#rules-python-251);
  [published external providers](JOURNAL.md#2026-11-22-phase-732--published-angles-dependency);
  [evidence: local interface adoption](JOURNAL.md#2026-11-17-local-interface-adoption--autoware_adapi_v1_msgs).
- [ ] Select one application C++ runtime and verify target/build-tool behavior,
  including filesystem traversal and native-extension exception paths, as well
  as linkage. Exercise indexed native commands without test-only SDK preloads.
  [Runtime policy](development/build-rules.md#c-runtime-policy);
  [evidence: GNU runtime qualification](JOURNAL.md#unified-gnu-runtime);
  [native extension binding](JOURNAL.md#gnu-python-loader);
  [Python/GNU unwinder bootstrap](JOURNAL.md#phase-916-python-unwinder);
  [direct/indexed source-entrypoint bootstrap](JOURNAL.md#phase-9202-gnu-python-commands);
  [mixed ROS/plotting command evidence](JOURNAL.md#phase-9202-calibrator-commands);
  [installed native SDK command evidence](JOURNAL.md#phase-9202-yolox-commands);
  [constructor shutdown and active-executor evidence](JOURNAL.md#phase-9202-constructor-shutdown);
  [binary compatibility exports beyond version ceilings](JOURNAL.md#phase-916-exception-ptr-abi);
  [composed runtime aliases](JOURNAL.md#phase-9201-runtime-aliases).
- [ ] Separate execution tools from target payloads before cross-building. Select
  target archives from explicit platform constraints, then verify ELF architecture,
  interpreter and dependency closure, including runtime-only/preloaded libraries. See the
  [platform convention](development/build-rules.md#target-and-execution-platforms) and
  [Phase 8 audit](#phase-81-target-contract), with
  [SDK-selection evidence](JOURNAL.md#phase-83-foxglove-target) and
  [runtime-only unwinder evidence](JOURNAL.md#phase-844-python-unwinder). For emulated tests, declare the
  harness execution platform and actual runner, with target CPU selection
  independent of worker CPU and emulator opt-in; see the
  [runner contract](../../bazel/tests/cross/README.md#composition-and-runtime-environment) and
  [execution evidence](JOURNAL.md#phase-82-qemu-runtime). Qualify launcher
  subprocesses through a complete execution environment; see the
  [VM runner](../../bazel/tests/cross/vm/README.md) and its
  [process-tree evidence](JOURNAL.md#phase-83-arm-vm). Require application responses,
  not only discovery, before whole-process shutdown; see the
  [core readiness contract](../../bazel/tests/cross/vm/README.md#core-system-behavior)
  and [experiment](JOURNAL.md#phase-83-core-behavior).
  Preserve native deadlines and source-owned initialization strategies. Keep
  emulation timing experiments temporary and restore their test changes; see
  [original-test scope](development/testing.md#required-test-selection).
- [ ] Distinguish Python commands from importable helpers and keep mutable
  outputs outside indexed source resources.
  [Python entrypoints and indexed resources](development/build-rules.md#python-entrypoints-and-indexed-resources);
  [embedded Python and plotting](development/build-rules.md#embedded-python-and-plotting-tests);
  [evidence: calibration tools](JOURNAL.md#phase-912-calibrator).
- [ ] Declare subprocess tool dependencies and isolate host-dependent test inputs.
  [Native subprocess utilities](development/build-rules.md#native-subprocess-utilities);
  [pinned tools and actual-runtime evidence](JOURNAL.md#phase-917-linux-tools);
  [original-suite fixture isolation](JOURNAL.md#phase-917-system-monitor);
  [non-destructive subprocess log capture](JOURNAL.md#phase-9202-command-gate-log).
  [complete-cycle shutdown readiness](JOURNAL.md#phase-9202-latency-cycle).
- [ ] Establish source-preservation and added-test locations.
  [Evidence: tests outside component packages](JOURNAL.md#2026-11-17-keep-added-integration-tests-outside-component-packages).
- [ ] Separate component ownership from product-level composition.
  [Dependency layers and root selection](development/build-rules.md#repository-dependency-layers);
  [Recursive discovery and IDE module labels](development/build-rules.md#recursive-discovery-and-ide-targets);
  [evidence: standalone repository boundaries](JOURNAL.md#2026-11-23-standalone-module-boundaries-for-recursive-discovery);
  [Product, deployment and builder-container ownership](development/build-rules.md#source-and-package-layout);
  [evidence: deployment layout](JOURNAL.md#2026-11-23-phase-75--deployment-directory-and-builder-container-conventions);
  [Package-owned file exports](development/build-rules.md#launch-resource-composition);
  [evidence: launcher resource boundary](JOURNAL.md#2026-11-23-phase-74--package-owned-perception-launcher-exports);
  [evidence: reusable dependency relocation](JOURNAL.md#2026-11-18-reusable-dependency-layers-under-third_party).
  [Deployment-selectable asset convention](../../assets/README.md);
  [evidence: map relocation](JOURNAL.md#2026-11-21-deployment-asset-boundary-and-map-provider-relocation);
  [logical asset dependencies and colcon](JOURNAL.md#2026-11-21-general-map-asset-identity-and-colcon-resource-installation).
  [Evidence: root-owned interface consumers](JOURNAL.md#2026-11-15-build-root-owned-typed-agnocast-plugins-from-the-interface-graph).
  [Canonical interface identity](development/build-rules.md#interface-declarations);
  [mixed-package product selection](development/build-rules.md#editing-interface-packages);
  [same-list Python/index projection](JOURNAL.md#2026-11-23-phase-76--python-view-of-the-selected-interface-collection);
  [standalone registry test placement](development/build-rules.md#source-and-package-layout);
  [registry-provided transitive schema indexes](JOURNAL.md#rosidl-rcr7-retirement);
  [evidence: nested source categories](JOURNAL.md#2026-11-21-phase-732--nested-interface-source-namespaces).
  [Native plugin registration and utility SDK ownership](development/build-rules.md#native-plugin-libraries);
  [shared vision SDK ownership evidence](JOURNAL.md#phase-913-classifier-opencv);
  [perception utility SDK ownership evidence](JOURNAL.md#phase-914-perception-geometry-owners);
  [narrow clustering message utilities](JOURNAL.md#phase-915-cluster-utilities);
  [shared perception facade owners](JOURNAL.md#phase-915-perception-facade-owners);
  [SDK-aware switchable commands](development/build-rules.md#switchable-standalone-nodes),
  [wrapper factory evidence](JOURNAL.md#phase-915-native-command-factory);
  [composed OpenMP ownership](development/packages.md#image-projection-fusion-sdks),
  [fusion evidence](JOURNAL.md#phase-915-projection-fusion);
  [narrow utility dependency evidence](JOURNAL.md#phase-913-classifier-composition);
  [CUDA helper identity evidence](JOURNAL.md#phase-913-yolox-gpu-identity);
  [Qt/RViz runtime ownership and graphical prerequisites](development/packages.md#rviz-plugin-packages);
  [initialized plugin lifecycle and resource-codec evidence](JOURNAL.md#phase-919-rviz-gate);
  [evidence: composed utility closure](JOURNAL.md#2026-11-22-phase-733--shared-utility-sdk-ownership-in-containers);
  [shared filter-base provider evidence](JOURNAL.md#2026-11-24-phase-95--shared-cpu-filter-base-provider);
  [CPU concatenation/diagnostic provider evidence](JOURNAL.md#phase-914-concatenation-headers);
  [plugin utility provider evidence](JOURNAL.md#2026-11-27-phase-911-prerequisite--intersection-utility-provider);
  [indexed graphical command evidence](JOURNAL.md#2026-11-27-phase-911--roundabout-velocity-plugin-and-ttc-tool);
  [narrow layout provider evidence](JOURNAL.md#2026-11-26-phase-98-prerequisite--shared-point-layout-checks);
  [independent component SDK/index closure](JOURNAL.md#2026-11-26-phase-97--traffic-light-image-and-map-visualization);
  [combined-plugin type identity](JOURNAL.md#2026-11-22-phase-732--distinct-motion-plugin-internal-types);
  [validator collision-type evidence](JOURNAL.md#2026-11-22-phase-734--distinct-validator-collision-checker-debug-types);
  [node-owned parameter lifetime](JOURNAL.md#2026-11-22-phase-732--cruise-pid-plugin-reload);
  [multi-package dependency identity and link closure](../../third_party/grid_map/README.md);
  [evidence: stop-line plugin](JOURNAL.md#2026-11-17-phase-525--stop-line-plugin).
- [ ] Preserve executable contracts and unique library identities in composed indexes.
  [Subprocess CLI closure](development/deployments.md#sourceable-native-debugging-environment);
  [record/analyze behavior evidence](JOURNAL.md#2026-11-27--phase-911-in-lane-mrm-planner).
  [Plugin discovery and manifest-backed index views](development/build-rules.md#native-plugin-libraries);
  [selector test-index evidence](JOURNAL.md#2026-11-26-phase-910--trajectory-selector-and-complete-selection-pipeline).
  [Runtime resource convention](development/build-rules.md#launch-resource-composition);
  [Python entrypoint evidence](JOURNAL.md#2026-11-22-phase-732--registered-python-executable-closure);
  [suffixless installed scripts](JOURNAL.md#2026-11-22-phase-733--installed-map-hash-and-xml-service);
  [published container providers](JOURNAL.md#2026-11-18-phase-531--default-ad-api);
  [evidence: original core launches](JOURNAL.md#2026-11-17-phase-525--core-planning-launch-composition).
  [Runtime-only dlopen resources and ABI closure](development/gpu-models.md#tensorrt-sdk-and-native-tests);
  [node-free publisher metadata evidence](JOURNAL.md#phase-913-traffic-classifier);
  [evidence: TensorRT SDK](JOURNAL.md#2026-11-18-phase-62--tensorrt-binary-sdk);
  [explicit plugin-command SDK/GNU runtime](JOURNAL.md#phase-914-plugin-command-runtime);
  [indexed plugin dependency closure](JOURNAL.md#phase-916-diffusion-planner);
  [vendor RTTI and exception binding](JOURNAL.md#2026-11-23-phase-652--tensorrt-calibration-and-c-runtime-compatibility).
  [Writable engine caches and caller-owned identity](development/gpu-models.md#common-library-engine-cache);
  [cache failure/invalidation evidence](JOURNAL.md#2026-11-23-phase-652--preserve-the-tensorrt-engine-output-identity);
  [immutable supplied tables and separate engine preparation/inference](development/gpu-models.md#yolox-model-inputs-and-engine-caches);
  [component mechanisms and product-owned compiler policy](development/gpu-models.md#engine-compilation-policy);
  [concrete preparation profile](development/packages.md#composed-traffic-light-recognition);
  [pipeline evidence](JOURNAL.md#phase-913-pipeline).
  [Vendor C++ ABI boundaries](development/gpu-models.md#sparse-sdk-and-tensorrt-plugins);
  [explicit ABI constraints and C adapter evidence](JOURNAL.md#phase-915-point2voxel-abi);
  [evidence: sparse SDK](JOURNAL.md#2026-11-19-phase-641--sparse-convolution-sdk-compatibility).
- [ ] Keep model checkout paths independent of the selected model version.
  [Model resource convention](development/gpu-models.md#model-resources);
  [VAD provider evidence](JOURNAL.md#phase-916-vad-models).
- [ ] Declare caller-owned resources for dynamic runtime package selection.
  [Deployment identities and indexed asset switching](../../assets/README.md#proposed-software-and-deployment-identities);
  [application/platform rationale](#application-and-platform-boundary-rationale).
  [Launch resource convention](development/build-rules.md#launch-resource-composition);
  [model/runtime parameter composition](development/packages.md#streampetr-model-resources),
  [native default-contract evidence](JOURNAL.md#phase-915-streampetr);
  [calibrated camera/engine-profile contract](development/packages.md#bevdet-model-resources),
  [native profile evidence](JOURNAL.md#phase-915-bevdet);
  [evidence: global loader](JOURNAL.md#2026-11-18-phase-532--global-parameter-loader).
  [Indexed tutorial resources](development/deployments.md#tutorial-vehicle-and-map-resources);
  [evidence: official map](JOURNAL.md#2026-11-21-phase-733--official-tutorial-map-and-scenario-resources).
- [ ] Preserve original suites' source-layout and tool prerequisites in declared fixtures.
  [Test adapter, ROS-context and unordered-output convention](development/testing.md#original-test-source-layout);
  [mode-aware original C++ driver evidence](JOURNAL.md#2026-11-26-phase-910--candidate-trajectory-concatenation-and-wrapper-clocks);
  [evidence: complete preprocessing suite](JOURNAL.md#2026-11-23-phase-94--cpu-point-cloud-preprocessor);
  [radar driver/body context evidence](JOURNAL.md#2026-11-23-phase-91--radar-track-crossing-noise-filter);
  [C++ bag-fixture evidence](JOURNAL.md#2026-11-22-phase-732--multi-object-tracking);
  [evidence: interface lint](JOURNAL.md#2026-11-18-phase-534--interface-spec-lint);
  [source-relative C++ resource evidence](JOURNAL.md#2026-11-24-phase-96--object-association-and-fusion-merge).
  [Native point-layout fixtures](development/testing.md#original-test-source-layout);
  [evidence: both LiDAR layouts](JOURNAL.md#2026-11-26-phase-98--lidar-marker-localization).
  [Evidence: textually included C++ implementation](JOURNAL.md#2026-11-22-phase-732--static-obstacle-avoidance-scene-plugin).
  [Independent fixture state](development/testing.md#original-test-source-layout);
  [timeout isolation/shuffle evidence](JOURNAL.md#phase-917-driving-timeout-tests);
  [transient-topic isolation evidence](JOURNAL.md#phase-917-reset-manager).
- [ ] Inventory complete module suites, runtime prerequisites and required
  middleware configurations before implementing each task.
  [Placeholder-suite behavior checks](development/testing.md#validation-and-commits);
  [direction-change evidence](JOURNAL.md#2026-11-26-phase-911--direction-change-scene-plugin);
  [default live-node pipeline evidence](JOURNAL.md#2026-11-27--phase-911-minimum-rule-based-planner).
  [Steady-state expensive-target policy](development/testing.md#expensive-targets);
  [evidence: opt-in selection](JOURNAL.md#2026-11-23-phase-75--opt-in-expensive-system-and-deployment-targets);
  [runtime prerequisite execution-context evidence](JOURNAL.md#2026-11-26-phase-910--planned-route-remaining-distance);
  [live-node input ownership and freshness evidence](JOURNAL.md#2026-11-26-phase-910--goal-distance-and-live-input-ownership);
  [ROS-time boundary evidence](JOURNAL.md#2026-11-22-phase-732--perception-metric-windows-at-ros-time-zero);
  [Backend executor convention](development/build-rules.md#switchable-standalone-nodes);
  [evidence: complete Agnocast test inventory](JOURNAL.md#2026-11-15-phase-41--adopt-the-complete-agnocast-library-test-inventory);
  [native driver/backend and sensor-frame validation](development/testing.md#validation-and-commits);
  [independent TF direction evidence](JOURNAL.md#2026-11-23-phase-94--imu-correction-and-gyro-estimation);
  [evidence: glog features and drivers](JOURNAL.md#2026-11-23-phase-93--local-glog-prerequisite).
- [ ] Declare solver generation and its tool/runtime inputs in the build graph.
  [Developer convention](development/packages.md#mpc-solver-generation);
  [evidence](JOURNAL.md#2026-11-22-phase-732--acados-native-and-code-generation-provider);
  [installed solver-header projection](JOURNAL.md#2026-11-26-phase-910--trajectory-modification-and-temporal-mpc).
- [ ] Declare embedded-Python runtimes and preserve interpreter/object ownership
  through shutdown. [Embedding convention](development/build-rules.md#embedded-python-and-plotting-tests);
  [evidence: model lifetime](JOURNAL.md#2026-11-21-phase-731--embedded-model-interpreter-lifetime).
- [ ] Define service readiness, dependency-loss policy and ordered shutdown.
  [Supervisor convention](development/deployments.md#s6-core-image);
  [evidence: supervised core](JOURNAL.md#2026-11-21-phase-722--s6-core-service-supervision).
- [ ] Test independent compilation across physical source paths before claiming
  artifact identity; retain mismatches, functional outcomes and persistent
  recovery state separately. Requalify compiler-specific workarounds on upgrades,
  including [source identity and device linking](development/gpu-models.md#nvcc-rdc-reproducibility).
  [Comparison convention](development/deployments.md#independent-distribution-build-checks);
  [evidence: NVCC source-path identities](JOURNAL.md#phase-9223-build-reproducibility).
- [ ] Separate builder-host, build-environment and runtime prerequisites; declare
  runtime resources once and reuse them for packaging. Validate public resource
  modes as the deployed uid; see [asset export permissions](../../assets/README.md#public-resource-permissions)
  and the [replay-map evidence](JOURNAL.md#phase-9222-replay-map-permissions).
  Declare canonical archive modes through the
  [packaging policy](development/deployments.md#modular-replay-oci-and-ostree-distributions),
  rather than depending on untracked filesystem read/write bits.
  [Packaging and deployment requirements](#runtime-packaging-and-deployment-requirements);
  [middleware discovery capacity evidence](JOURNAL.md#2026-11-22-phase-733--original-headless-planning-simulator-product);
  [Desktop driver ABI evidence](JOURNAL.md#2026-11-22-phase-734--desktop-glx-runtime-abi);
  [Independent process environments at exec](JOURNAL.md#2026-11-23-phase-734--extracted-native-simulator-distribution);
  [Python providers across runtime edges](development/build-rules.md#python-providers-in-runtime-compositions);
  [evidence: composed interpreter](JOURNAL.md#2026-11-23-phase-76--python-providers-through-product-runtime-edges);
  [Shared native activation](JOURNAL.md#2026-11-23-phase-76--shared-native-launcher-activation);
  [Native bootstrap path quoting](JOURNAL.md#2026-11-23-phase-76--native-python-bootstrap-path-quoting);
  [Registry-owned CLI metadata and remaining adapters](JOURNAL.md#cli-rcr1-retirement);
  [distribution convention](development/deployments.md#native-core-distribution);
  [Sourceable runtime and package-install contracts](development/deployments.md#sourceable-native-debugging-environment);
  [evidence: native runtime closure](JOURNAL.md#2026-11-20-phase-71--native-headless-core-distribution).
  [OCI image convention](development/deployments.md#oci-core-distribution);
  [evidence: payload and image execution](JOURNAL.md#2026-11-20-phase-72--thin-oci-core-distribution);
  [full simulator distribution and loaded-library audit](JOURNAL.md#2026-11-23-phase-734--isolated-simulator-oci-distribution).
- [ ] Keep read-only software/baseline resources, one persistent working set and
  separate generated outputs. Initialize once without resetting calibration.
  Defer independent ODD/vehicle management outside the build graph.
  Keep image/OSTree software directly executable; archives remain build/transport inputs.
  [Parked asset-state experiment](JOURNAL.md#parked-deployment-resource-state);
  [Application update convention](development/deployments.md#ostree-application-distribution);
  [evidence: local update/rollback](JOURNAL.md#2026-11-21-phase-724--ostree-application-tree-distribution).
- [ ] Define editable model modules and portable runtime resource paths together.
  [Model repository/path convention](#model-repository-and-runtime-path-convention);
  [evidence and required experiment](JOURNAL.md#2026-11-18-model-subtree-layout-and-portable-launch-path-requirements);
  [validated model storage/index pattern](JOURNAL.md#2026-11-19-phase-644--repository-owned-yolox-models).
- [ ] Inspect build-system-only shims before creating empty Bazel modules.
  [Working rule](../../AGENTS.md#working-rules);
  [evidence: CUDA foundation](JOURNAL.md#2026-11-18-phase-61--cuda-utils-and-pinned-toolkit);
  [host/device Eigen expression evidence](JOURNAL.md#phase-914-eigen-cuda).
- [ ] Check dependency API, header layout and transitive build-rule selection before changing source.
  [Provider conventions](development/build-rules.md#dependency-declarations);
  [evidence: CGAL templates and rule baseline](JOURNAL.md#2026-11-23-phase-94--cgal-polygon-provider).
  [Evidence: solver input selection](JOURNAL.md#2026-11-17-phase-525--osqp-interface).
  For interface changes, check generated wire types and compiled consumers.
  [Developer convention](development/build-rules.md#editing-interface-packages);
  [evidence](JOURNAL.md#2026-11-21-phase-732--generated-interface-wire-checks).
- [ ] Choose validated package boundaries for commits, keeping source fixes
  separate from build declarations.
  [Evidence: first local package module](JOURNAL.md#2026-11-14-build-the-first-local-autoware-package-module).
- [ ] Prepare a reproducible task record, including commands and observable
  results, and maintain this checklist as lessons become general rules.
  [Evidence: independently reproducible journal](JOURNAL.md#2026-11-14-make-the-experiment-journal-independently-reproducible).

## Current decisions

- With arrows meaning "supplies inputs to", keep dependency direction
  (BCR/RCR modules + third_party/) -> src/ -> bazel/, plus assets/ -> src/ and bazel/.
  Deployment-selectable resource providers and metadata live under assets/;
  the current git-tracked map module owns its index, archive pin and overlay.
  The root selects that module with an adjacent bazel_dep/local_path_override
  pair and retains registry version selection. The external-injection/deployer
  design is only a [sketch](../../assets/README.md), not a new deployment milestone.
  Product composition, standalone integration tests and interface collection
  belong to bazel/; component definitions remain in src/; reusable dependency/SDK support and
  patches belong to third_party/. Direct product-to-third-party dependencies
  are allowed; reverse dependencies are not. Assets may use generic build rules
  but must not depend on application implementations or product targets.
  Asset module/resource package names use the _asset suffix. Components may
  consume their public targets/indexes through logical module dependencies;
  the root selects the concrete repository/revision.
  Source-owned resources and model repository ownership remain unchanged.
  The root owns version selection from third_party/, registry releases and
  local source overrides and architecture/product configuration. See
  [dependency layers](development/build-rules.md#repository-dependency-layers).

- Keep existing source packages unchanged except for Bazel definitions and
  required build support. Source/original-test changes need a demonstrated
  integration/testing blocker (including Lyrical/Clang compatibility) or a
  genuinely incorrect implementation. Put all new tests, adapters and fixtures
  under bazel/tests/<package>/; leave upstream test sources in place. Root
  composition consumes package targets without package-to-root dependencies.

- Keep component repositories independent of the metarepository's checkout
  layout. Interface collection lives under `bazel/interfaces/`, and product
  plugin assembly under `bazel/agnocast/`. Defer a separate autoware_bazel
  source repository until there is a concrete cross-repository need.
  ros2agnocast exports its upstream templates and helpers without depending
  on the metarepository. The root selects overrides and interface roots; its
  provider has no Agnocast dependency and can serve other consumers.
  Keep a single `//bazel/interfaces:all_interfaces` selection in
  `bazel/interfaces/BUILD.bazel`. Pair explicit compile/shared provider targets
  once per package, with optional narrowed interface roots; application roots
  can override the metadata selection. The set forwards metadata, CcInfo and
  shared runtime providers to consumers. The plugin takes only this set and
  retains its own Agnocast/RCLCPP dependencies; separate proof/sample sets and
  consumer-owned copies of the package registry are unnecessary.
  The same entries expose an optional all_interfaces_python projection of
  package-wide Python bindings and transitive schema indexes. C++ consumers
  keep their existing providers without acquiring that Python projection.
  The heap-hook component owns its Cargo extension; runtime launchers locate
  its artifact through repository-mapped runfiles rather than source paths.

- The first platform is x86_64 Ubuntu 24.04.
- Bazel 9.3.2 is selected by `.bazelversion`.
- The bootstrap uses the RCR's `lyrical.2026-10-05.rcr.0` `ros_core`
  release and the matching `lyrical.2026-10-05.rcr.3` `rosdistro` patch.
- LLVM 21.1.8 supplies the C/C++ toolchain, with glibc 2.34 as the Linux ABI
  floor.
- Fast DDS is selected for the bootstrap. Leaving RMW selection dynamic loaded
  1,188 packages during analysis; selecting `rmw_fastrtps_cpp` completed with
  371 packages while preserving the RCR shared-library layout.
- Starting with Autoware package integration, Cyclone DDS is the primary
  middleware target. Fast DDS is a Tier 2 compatibility target: keep it
  buildable and test it at explicit compatibility gates, but do not let it
  determine the primary package path.
  Routine tasks validate Cyclone DDS only. Reserve Fast DDS checks for major
  milestones and always obtain user approval before running any Fast DDS
  build, test, or behavior check.
- Routine validation builds affected targets, runs the changed module's full
  suite with Cyclone DDS and checks relevant behavior. Full system matrices
  are selected for communication-layer changes or scoped milestones, not
  automatically for each phase. Fast DDS remains explicitly approved Tier 2
  validation. Reuse evidence for unchanged code/configuration and distinguish
  complete sweeps from partial runs in the journal.
- The fixed Cyclone DDS smoke graph loads 352 packages and configures 70,383
  targets. Fast DDS remains available through `--config=fastdds`; its smoke
  graph loads 371 packages and configures 76,915 targets.
- The loopback smoke behavior needs no custom Cyclone DDS XML or host network
  tuning. Add either only when a later network topology demonstrates the need.
- Select RCR rclpy 10.0.11-1.rcr.2 directly. Its Python extension shares the
  ROS/DDS libraries with rosbag2_py so both extensions can shut down cleanly.
  See the [shared-library finding](UPSTREAM_RCR.md#rclpy-statically-embeds-rosdds-globals-in-its-python-extension).
- Committed Bazel inputs include the module lockfile. Registry ordering and the
  read-only RCR CI cache are repository configuration.
- Required dependencies present under src/ use their local snapshots. Add
  missing package-local Bazel definitions transitively, including message
  packages, rather than selecting an older registry version with an overlay.
  Registry sources supply dependencies absent locally; explicit source-selection
  comparisons are separate experiments requested by the user.
- A local Autoware ROS package is a package-local Bazel module selected by a
  root `local_path_override`; its immediately preceding `bazel_dep` omits the
  version, with version metadata retained in the package-local module.
  Registry comparisons require explicit user direction and compatible temporary
  version selection without changing consumer BUILD files.
- An interface package retains its manifest-level package dependencies in its
  `MODULE.bazel`. Each `ros_message` or `ros_service` declares only referenced
  interface targets, and `default_generators.dependencies` contains only
  packages referenced by generated types. The localization service validates
  this convention across an Autoware package boundary; the v2x package
  validates an unused manifest dependency.
- Source snapshots under `src/` remain ordinary tracked files.
- Bazel work must not depend on a sourced host ROS installation.
- Target build dependencies must be resolved and built by Bazel. Apt, pip,
  rosdep, and the existing Ansible roles are not dependency providers for
  Bazel targets; dependencies currently provisioned that way, including CUDA
  user-space libraries and tools, enter the experiment through pinned Bazel
  repositories or modules when a current target needs them. Host kernel
  drivers and the minimal tools needed to start Bazel remain platform
  prerequisites rather than target dependencies.
- `autoware_system_designer` and its related packages are outside this
  experiment. Their system-design workflow is orthogonal to building and
  running the selected Autoware subset, so their source snapshots remain
  untouched and no Bazel targets or removal work are planned for them.
- Developer-specific resource limits live in ignored `user.bazelrc`.
- Source compatibility changes and Bazel build definitions use separate commits.
- Validate Lyrical source compatibility independently while aligning with AWF
  fixes when their scope matches the current target. The AWF transition is
  tracked in [autoware#7404](https://github.com/autowarefoundation/autoware/issues/7404)
  and [autoware_core#1538](https://github.com/autowarefoundation/autoware_core/issues/1538).
  Record dated local-patch/upstream-PR associations in UPSTREAM_AWF.md, including
  overlap, differences, and missing validation. Our Ubuntu 24.04/Clang/RCR
  results do not establish AWF's Ubuntu 26.04/GCC or Humble/Jazzy compatibility.
- The journal is the reproducible experiment record; upstream notes contain only
  demonstrated, generally useful findings.
- For wrapper-derived nodes, Agnocast is compiled into Bazel targets
  unconditionally. `ENABLE_AGNOCAST` is a runtime choice: Bazel run and test
  actions select Agnocast by default, while `--config=no-agnocast` selects the
  RCLCPP backend from the same binaries. Existing plain rclcpp::Node components
  retain their native ROS contract and use the RCR's native component launcher;
  their validation selects RCLCPP without claiming Agnocast support.
- Agnocast bridge plugins are generated and linked inside the Bazel graph. A
  product-owned interface-set target supplies explicit package roots; an aspect
  follows their `RosInterfaceInfo` providers. No build step discovers types
  through `AMENT_PREFIX_PATH` or generates a package for a later build.
  Root-module plugin targets expand the upstream C++ templates using native
  Bazel actions, without a separate Python renderer or the ROS generation verb.
  Lyrical services also instantiate their synthesized event-message pub/sub
  plugins, matching the verb's all-interface behavior.
- Explicit BUILD declarations define supported interfaces. Developers register
  interfaces and their dependencies when needed; undeclared source files are
  outside the graph. Test generated targets and their consumers. All-interface
  collections expose the declared closure of selected product roots, without
  enforcing complete source-directory registration.

## Phase 0: bootstrap ROS with Bazel (complete)

Purpose: establish whether a minimal Lyrical C++ publisher and subscriber can be
built reproducibly on the development host without using the host ROS install.

Completed work:

1. Inspect the current RCR examples and release metadata for the supported Bazel
   version, toolchain registration, registry configuration, and Lyrical release
   module. Record the exact source revision or URLs consulted.
2. Add the minimal root workspace files and pin the selected Bazel version.
3. Add a publisher and subscriber using `rclcpp` and `std_msgs`.
4. Build from an environment that does not expose `/opt/ros` variables.
5. Run publisher and subscriber together and verify message delivery.
6. Repeat the build in a minimal Ubuntu 24.04 development image, then compare the
   relevant executable digest with the host build.

Exit criteria:

- Both smoke targets build without apt-installed ROS development packages.
- The subscriber receives messages from the publisher.
- Workspace versions and registry inputs are pinned.
- Host requirements and day-to-day commands are documented.
- Host and development-image output comparison has a recorded result, including
  any known limitation in what was compared.

Answers from Phase 0:

- `ros_core` provides the release selection for `rclcpp`, `std_msgs`, and their
  transitive dependencies; the matching `rosdistro` module supplies the RMW
  configuration and shared-library collection.
- Fast DDS avoids loading every available RMW implementation. The smoke graph
  remains broad: 76,915 configured targets and 7,352 declared actions.
- A clean caller environment needs only `HOME` and a path containing Bazelisk
  and system tools. Actions receive pinned locale and path values; ROS runtime
  variables are set by `.bazelrc`.
- The RCR configuration works on Ubuntu 24.04 after declaring direct root
  dependencies needed by root labels and selecting a platform ABI constraint.
- The development image needs CA certificates, curl, git, Python 3, unzip, and
  zip in addition to Bazelisk. It contains no ROS installation.

## Middleware gate before Phase 1 (complete)

Purpose: validate the middleware support policy on the existing smoke pair
before an Autoware package makes the graph larger.

Completed work:

1. Select `rmw_cyclonedds_cpp` as the default fixed RMW and retain Fast DDS
   behind an explicit compatibility configuration.
2. Build and run the talker/listener with Cyclone DDS in a clean caller
   environment. Begin with no custom Cyclone DDS XML or host tuning.
3. Build and run the same targets through the Fast DDS compatibility
   configuration.
4. Repeat both builds in the development image and compare the host and
   container executables for each configuration.
5. Record configured-target, package, action, and behavior results. Introduce
   middleware configuration or host setup only if a current test demonstrates
   that it is required.

Exit criteria:

- Cyclone DDS is the default and delivers five smoke messages.
- Fast DDS remains selectable and passes the same behavior check.
- Both configurations build without a sourced ROS installation.
- Host and development-image artifact comparisons have recorded results.
- Day-to-day commands for both tiers are documented.

## Phase 1: interface package layout (complete)

Purpose: establish a maintainable package-local module layout for Autoware
interfaces while preserving the RCR's generated target conventions.

Completed work:

1. Added `autoware_common_msgs` as a package-local module with one direct
   `rosidl_default_generators@0.0.0` dependency.
2. Declared `ResponseStatus` with `ros_message` and generated the package-level
   C, C++, Python, Rust, and protobuf targets with `default_generators`.
3. Selected the module from the root with `local_path_override` and consumed
   its paired `:cc`/`:cc_shared` targets from a C++ test.
4. Built the complete module surface and ran the consumer under Cyclone DDS,
   Fast DDS, and the read-only-source development image.
5. Selected the published `autoware_common_msgs@1.11.0-3.rcr.2` source by
   removing its local override and ran the unchanged root consumer.
6. Added `autoware_localization_msgs` with message and service targets. Its
   `InitializeLocalization` service directly depends on
   `autoware_common_msgs/ResponseStatus`.
7. Published and received generated `KinematicState` messages with Cyclone DDS,
   then repeated the behavior with Fast DDS.

Exit criteria:

- At least two interface packages build as package-local modules, including one
  cross-package Autoware interface dependency.
- A consumer switches between local source and the RCR without changing its
  BUILD target.
- The package convention and day-to-day commands are documented.
- A generated Autoware message passes Cyclone DDS behavior and the Fast DDS
  compatibility gate.

Answers from Phase 1:

- Package source selection belongs in the root module. Phase 1 compared local
  and registry sources through overrides. Current adoption omits root dependency
  versions for local modules; registry comparisons require an explicit source and
  version selection (see Current decisions).
- Cross-package interfaces retain the RCR target convention. The consuming
  package needs a direct module dependency, the referenced message target on
  the individual interface rule, and the package repository in
  `default_generators.dependencies`.
- Each additional local module needs one root `bazel_dep`, one root
  `local_path_override`, and its own package-local `MODULE.bazel`. No central
  target list was needed.

## Phase 2: complete the Autoware interface package set (complete)

Purpose: apply the demonstrated package convention to the remaining Autoware
interface packages in dependency order.

Begin with the smallest package layer that depends only on ROS interfaces or
the two modules already integrated. Add packages in bounded groups, build every
generated target for each group, and add consumer tests for new dependency
shapes. Do not add a generator until repeated package work demonstrates what it
must automate.

Completed initial slice:

- added `autoware_control_msgs` and `autoware_v2x_msgs`, each with four message
  definitions and no dependency on another unported Autoware package;
- built all 15 generated targets exposed by each module and passed a root C++
  consumer under the Cyclone DDS and Fast DDS configurations;
- validated same-package message dependencies and bounded sequences;
- retained the v2x manifest's `geometry_msgs` module dependency without adding
  it to generator inputs because no v2x interface references it.

The read-only development-image gate now covers the complete Phase 2 package
set. All 208 targets build and all five C++ consumers execute under both the
Cyclone DDS and Fast DDS configurations with the repository mounted read-only.

Completed base layer:

- added `autoware_system_msgs`, `autoware_sensing_msgs`,
  `autoware_map_msgs`, `autoware_planning_msgs`, and
  `autoware_perception_msgs`;
- built all 114 generated module targets and passed one representative C++
  consumer under the Cyclone DDS and Fast DDS configurations;
- selected `geographic_msgs@1.0.6-3.rcr.2` directly at the root because the
  `ros_core` release does not select packages outside its package set.

Completed dependent layer:

- added `autoware_vehicle_msgs` and `autoware_simulation_msgs` and built their
  complete 26-target and 13-target surfaces;
- selected the published vehicle version at the root while assigning the
  unpublished simulation module the local-only `0.0.0` dependency version;
- demonstrated that each referenced external interface, including
  `autoware_perception_msgs/Shape`, must be an explicit message-rule edge;
- built all 208 targets from the 11 interface packages together and executed
  all five C++ consumers under both middleware configurations.

`autoware_msgs` remains an ament metapackage rather than a Bazel module. It
contains no interfaces or generated outputs; its package manifest only groups
the same 11 modules that the combined build gate validates directly.

Exit criteria:

- Every interface package required by the first runnable Autoware core slice is
  available as a local module.
- Each added package's complete generated target surface builds with Cyclone
  DDS, and each bounded group passes the Fast DDS compatibility gate.
- Repeated registration or BUILD patterns are documented with enough evidence
  to decide whether automation is warranted.

All Phase 2 exit criteria are met.

## Phase 3: Autoware utilities and C++ package conventions (complete)

Purpose: establish the package-local Bazel conventions needed by Autoware C++
libraries and tests before selecting the first runnable core slice.

Begin with `autoware_utils_math`. It is a compiled library with an existing
GoogleTest suite but no runtime ROS dependency, so it isolates C++ packaging
and test behavior from middleware and core-package concerns. Add subsequent
utility packages in dependency order and introduce ROS-specific conventions
only when their source requires them.

Completed initial slice:

- added `autoware_utils_math` as a package-local module selected by the root;
- exposed its public headers and two compiled sources as one `cc_library`;
- built and executed the complete existing nine-file test suite as one
  `cc_test`;
- demonstrated that a test dependency in an overridden package module cannot
  be marked `dev_dependency`, because development dependencies are ignored for
  non-root modules.

Completed ROS leaf slice:

- added `autoware_utils_system` as a compiled library and
  `autoware_utils_rclcpp` as a header-only library;
- kept RCR shared-library closure on final `cc_test` targets because
  `cc_library` has no `dynamic_deps` attribute;
- executed both packages' existing tests with Cyclone DDS and Fast DDS;
- used `autoware_utils_rclcpp`'s polling-subscriber tests as the first utility
  publisher/subscriber behavior gate.

Completed generated-message and Boost leaf slice:

- added the header-only `autoware_utils_uuid` against the rosdistro's existing
  Boost.UUID target and `unique_identifier_msgs`;
- added compiled `autoware_utils_visualization` against RCLCPP and
  `visualization_msgs`;
- pinned external ROS packages at the root and kept package-local ROS
  dependencies at `0.0.0`, preserving root-controlled release selection;
- executed both test suites with Cyclone DDS and Fast DDS.

Completed service and diagnostics utility slice:

- added header-only `autoware_utils_logging` against RCLCPP, RCUtils, and the
  generated `logging_demo` service;
- added compiled `autoware_utils_diagnostics` against RCLCPP,
  `diagnostic_msgs`, and `diagnostic_updater`;
- validated the existing diagnostics publisher/subscriber characterization
  test with Cyclone DDS and Fast DDS;
- kept service-callback and timeout-transition behavior as explicit remaining
  test gaps because the existing package tests only construct those objects.

Completed geometry and TF utility slice:

- added the complete local `autoware_internal_planning_msgs` interface package
  as the first geometry prerequisite;
- integrated compiled `autoware_utils_geometry` from its current public
  message, TF2, Eigen, and Boost includes without adding unused `tf2_eigen`;
- integrated header-only `autoware_utils_tf` on the validated geometry target;
- pinned concrete TF2 RCR releases because their `0.0.0` modules are source
  stubs without Bazel overlays unless another root dependency selects a real
  release;
- passed the interface generator surface and both utility suites with Cyclone
  DDS and Fast DDS;
- deferred package shared libraries and compiled Boost shared pairs until a
  current downstream shared consumer reproduces that link requirement.

Exit criteria:

- The utility packages required by the first runnable core target build from
  their local source with public include paths matching their CMake consumers.
- Existing unit tests for every integrated utility package execute with Bazel.
- Repeated C++ library, test, ROS dependency, and runtime-data patterns are
  documented only after examples demonstrate them.
- The complete bounded utility set passes in the read-only development image.

The closing development-image gate passes with Cyclone DDS: all 26 selected
targets build and all nine utility suites pass 165 executed cases from the
read-only source mount. Two pre-existing geometry cases remain source-disabled
for known polygon-intersection edge behavior; they are not counted as passes.
JOURNAL.md records the exact image, commands, resource limits and XML results.
The documented additional service-callback/timeout coverage gaps do not change
the existing default-suite exit criterion. No Fast DDS repeat is required.

This utility baseline now supports the minimal core node and Agnocast
communication lane completed in Phase 4. Continue package adoption through
Phase 5.1's runnable dependency graph rather than expanding utilities in bulk.

## Phase 4: Minimal core and Agnocast communication lanes (complete)

Purpose: establish one runnable core node and a reusable communication behavior
gate without allowing an Agnocast-free package expansion to delay evaluation of
the Agnocast API and runtime.

The first lane is deliberately limited to `autoware_node`. Its existing node
initialization and executor test plus a Bazel-owned reliable publisher/subscriber
test define the core baseline. The baseline must pass with Cyclone DDS and at
the Fast DDS compatibility gate before another Agnocast-free core package is
selected.

The Agnocast lane starts after that baseline by integrating `agnocastlib` and
building `autoware_agnocast_wrapper` with `USE_AGNOCAST_ENABLED`
unconditionally. First run the compiled artifact with `--config=no-agnocast`
to isolate wrapper/API integration, then supply the heap hook and kernel/runtime
prerequisites required to run the same behavior with the default Agnocast
backend. The Fast DDS compatibility configurations remain composable with
both runtime selections.

Bridge support is part of this lane rather than a post-build packaging step.
Define a product-owned set of package-level interface roots, collect their
transitive `RosInterfaceInfo` providers during analysis, and generate each
bridge translation unit as a declared Bazel output. Link the resulting plugin
library in the same invocation. The current product set has 17 explicit roots:
12 Autoware interface packages, CIE config, sample and discovery interfaces,
std_msgs and std_srvs. Their transitive providers collect 175 descriptors.
Undeclared sources remain outside the graph; no source-completeness validator
or separate proof set is required. Synthesized service-event types bring the
plugin to 197 translation units and 394 exported typed factories. This gives
full-set compile/symbol coverage; communication tests sample concrete types.

Completed first Agnocast prerequisite slice:

- added the complete `agnocast_cie_config_msgs` message/service generator
  surface as a local-only module;
- exposed the CIE thread configurator's exported client and announcement
  transport library, which is the surface directly required by `agnocastlib`;
- passed its abstract Unix-domain-socket transport test with Cyclone DDS and
  Fast DDS without a kernel module or heap hook;
- subsequently adopted the scheduling core, pinned YAML dependency, both
  executables, all 137 C++ cases and seven Rust wire/transport cases when the
  component runtime required them (Phase 4.3).

Completed Agnocast shared-library slice:

- added `agnocastlib` as a local-only module and compiled the complete source
  surface of its exported CMake library into `libagnocast.so`;
- generated `agnocast_version.hpp` from the tracked manifest and template as a
  declared Bazel output rather than requiring a configured source tree;
- paired direct ROS compile providers with shared-library dependencies at the
  final `cc_shared_library` boundary, including conditional LTTng dependencies
  only when the rosdistro tracing feature is enabled;
- added only the Lyrical compatibility required by observed rclcpp 32,
  message_filters, TF2, and tracetools build failures;
- built the library with Cyclone DDS, Fast DDS, and tracing enabled, while
  deferring all kernel, heap-hook, discovery, component, and
  configurator-daemon runtime targets to their own behavior gates.

Completed kernel-independent Agnocast test slice:

- preserved the five existing CMake unit-test groups: the main mocked library
  suite, TF2 broadcasters, TF2 buffer, TF2 transform listener, and message
  filters;
- supplied compile-time headers from `agnocast_library` while linking tests
  across the local `libagnocast.so` boundary, allowing each test's existing
  mocks to interpose production symbols without duplicate static definitions;
- updated only test compatibility exposed by Lyrical rclcpp and TF2 APIs and
  corrected the message-filter fixture to construct the subscriber-side smart
  pointer it intends to exercise;
- passed all five groups with Cyclone DDS and Fast DDS without `/dev/agnocast`,
  the heap hook, or an installed ROS environment.

Completed wrapper fallback slice:

- added `autoware_agnocast_wrapper` as a local module whose library always
  exports `USE_AGNOCAST_ENABLED` and links the Bazel-built `libagnocast.so`;
- kept `ENABLE_AGNOCAST` solely as the runtime selector, so
  `--config=no-agnocast` exercises the RCLCPP backend from the same compiled
  wrapper and test binary;
- preserved the existing C++ behavior suite for generic pub/sub, polling
  subscribers, parameter clients, service introspection, message filters, and
  backend selection;
- passed all 36 tests with the Cyclone DDS fallback and the Fast DDS
  compatibility fallback without a sourced ROS installation;
- deferred the Python launch extension and the default Agnocast transport
  behavior until their current tests require launch packaging, the heap hook,
  kernel access, or component runtime support.

Completed heap-hook and wrapper C++ runtime gate:

- built the Rust heap hook from local sources with the RCR Rust 1.93.0
  toolchain, checksum-locked crates, and the real Bazel-built Agnocast shared
  library; selected its existing legacy-glibc bootstrap for the 2.34 ABI floor;
- added a runfiles-based preload launcher and passed all 26 existing allocator
  unit tests using their default bootstrap on Ubuntu 24.04;
- select the executor matching each test's node API: mixed ROS/Agnocast nodes
  use `SingleThreadedAgnocastExecutor`, Agnocast-owned nodes use
  `AgnocastOnlySingleThreadedExecutor`, and fallback uses the RCLCPP executor;
- initialize both contexts for the mixed C++ suite and use `spin()` with
  cancellation and joining for Agnocast callback dispatch;
- run the enabled kernel-backed gate with `--strategy=TestRunner=local` to
  avoid reused sandbox PIDs colliding on the host's PID-named shared memory;
- passed all 36 C++ cases without skips under both runtime selections
  and middleware configurations. Python launch packaging remains a separate
  planned gate before claiming adoption of the entire wrapper package.

Exit criteria:

- `autoware_node` builds from local source and its initialization, executor,
  and reliable loopback communication behavior pass with Cyclone DDS and Fast
  DDS.
- One Agnocast-enabled wrapper artifact passes its applicable communication
  behavior suite with the default Agnocast backend and with
  `--config=no-agnocast`; Fast DDS passes at the explicit compatibility gate.
- Heap-hook, kernel-module, allocator, component, and runtime prerequisites are
  introduced only when a current enabled target exposes them and are recorded
  explicitly.
- A product-owned interface set exposes standard and Autoware interfaces during
  analysis, and a Bazel-built plugin library bridges a representative message
  and service without an installed ROS environment or a second build.
- Further core selection is dependency-driven and may proceed alongside the
  Agnocast lane only when it does not expand the fallback baseline merely to
  avoid an Agnocast dependency.

### Validated gate: typed Agnocast bridge for the top-level interface set

The task covers the Bazel bridge generator and the single top-level interface
selection. Collect declared interfaces from the selected 15 Autoware,
Agnocast configuration, and standard ROS packages and their transitive
interface dependencies. Build `//bazel/agnocast:plugins` against that set.
Use the tracked Agnocast templates as action inputs; do not discover interfaces
through an installed prefix or invoke a second build.

Acceptance requires generator checks,
and both directions of payload-checked message/service behavior through the
loaded shared library. Run the bridge checks with the built heap hook and
kernel module with Cyclone DDS. Fast DDS checks require a separately approved
major-milestone compatibility gate. Recheck the
existing Agnocast library, heap-hook allocator, and wrapper suites as
regressions. Also check the moved build-support and component modules from
separate checkout directories when their source-selection boundaries change.
Commit the validated integration after documentation and source-fix review.

Source-completeness validation and its inventory repository were removed.
Explicit registration is the developer's responsibility. The provider-based
interface collection continues to serve arbitrary consumers.

The module-layout gate passes with Cyclone DDS: generator unit cases,
all 26 allocator cases, six bridge behavior cases, all
439 existing Agnocast unit cases, and the wrapper's 36 C++ cases with both
runtime selections. The earlier typed-plugin experiment also passed Fast DDS;
future compatibility checks require separate approval at major milestones.
Earlier separate-checkout checks passed before support was consolidated at
the root. The collector and plugin rules now live under `bazel/`; component
definitions do not refer to metarepository paths.
The production BridgeLoader gate now passes 11 cases: loader payloads,
service events, both automatic bridge directions and actual discovery-agent
startup/gossip. All 147 discovery-agent cases pass. The modern single-thread,
multi-thread and CIE containers, configurator, Python launch extension and CLI
are packaged with their ament resources and explicit runtime dependencies.

The wrapper message-filter Subscriber preserves its QoS profile on Lyrical.
All 37 C++ wrapper cases pass with each runtime selection; all 66 Python launch
cases pass. The complete 20-target library suite passes its supported cases
(673 total, five upstream unsupported-executor skips). No dependency-related
skip or test-group omission is accepted.

Phase 4.4 closes the Cyclone DDS runtime gate: seven functional launches/38
cases, all 128 one-to-one configurations/384 cases, 24 two-to-two configurations,
and nine service arrangements/45 cases pass without skips. The real CLI test
checks discovery, echo, recording, embedded schema and deserialized payload;
the complete CLI suite passes 95 cases. CUDA samples and kernel KUnit/build
remain separate platform tasks. These results validate user space against the
prepared 2.4.1 kernel module; they do not validate a new kernel build.
The approved Fast DDS milestone also passes all 39 regression targets, both
wrapper backends and the complete 12-target runtime gate, including both full
matrices. It exposed the rclpy shared-dependency omission and a bridge-manager
handoff race; both corrections have independent commits and reproducible
upstream notes. The source handoff fix aligns with draft AWF PR #1519.
Future Fast DDS checks require fresh approval.

Durable runtime decisions from these gates:

- Disable implicit Python initializer creation across the graph; otherwise
  transitive empty initializers hide generated namespace packages.
- Use the published ros2bag 0.33.4-1.rcr.0 Python provider rather than a host
  installation or a local overlay patch.
- Keep runtime payload in application/test data, outside the run-under tool's
  execution configuration. Give root ament indexes explicit export names and
  register ROS executables under lib/<package> for automatic discovery.
- Start Python without allocator preload, then set it for launched native
  processes after bootstrap. Preloading across Python exec stages can register
  the same PID twice with the kernel module.
- Spin multi-domain configurator nodes serially with one executor per context;
  shared scheduling state retains its original single-thread assumption.
- Declare both Python interface providers and generated ament IDL/index data
  for recording consumers. C++ plugin closure alone supplies neither.

### Phase 4 substeps: completed gates

Keep the existing Phase 0–4 numbers. Refer to incoming tasks by these stable
substep identifiers in plans, journals, and commits:

- **4.1 — Complete agnocastlib test adoption.** Register all 15 existing
  integration groups in addition to the five unit groups, prepare their real
  kernel/heap-hook and mock preload prerequisites, and pass the entire suite
  with Cyclone DDS without omissions or dependency-related skips.
- **4.2 — Production bridge activation.** Exercise ordinary plugin loading
  and automatic bridge requests using the root-generated library, including
  discovery-agent dependencies and existing tests when required by that path.
- **4.3 — Component and CLI runtime.** Build the component containers,
  configurator executable, and ROS-facing tools needed for normal Agnocast
  operation, with package resources and their existing applicable tests.
- **4.4 — Agnocast end-to-end closure.** Run the existing applicable sample and
  functional launch scenarios against the Bazel-built runtime, retain wrapper
  runtime-backend checks, and explicitly inventory remaining platform-only
  prerequisites. Complete Phase 4 only when these gates pass.

## Phase 5: Remaining autoware_core runnable slices (complete)

Phase 5.1 covers shared foundations; Phase 5.2 adopts sensing, perception,
localization, planning and control dependency slices; Phase 5.3 composes API
and system behavior. Choose packages from executable dependency graphs and pass
each declared package suite before advancing.

### Phase 5.1: Shared core foundations (complete)

Bound this subphase to five local autoware_core packages. Prepare and validate
one module at a time, committing each successful module separately:

| Order | Package | Build and acceptance boundary |
| --- | --- | --- |
| 1 | autoware_kalman_filter | Two-source Eigen library; both existing test files (23 test declarations). |
| 2 | autoware_qos_utils | Public compatibility header; one Bazel-owned consumer test constructing real RCLCPP publisher/service entities with the default macros. |
| 3 | autoware_signal_processing | All three filter sources; all three existing test files and their fixture header (12 test declarations). |
| 4 | autoware_interpolation | All four sources and public headers; all eight existing test files (32 test declarations). |
| 5 | autoware_vehicle_info_utils | Both sources, current and compatibility include paths, ament-indexed YAML/launch resources, calculator entry point, and both existing test targets (2 ROS parameter cases plus 13 pure geometry cases). |

All listed test cases have executed successfully; actual results and commands
are recorded per module in JOURNAL.md. Local-only modules retain their package
version metadata and use versionless root bazel_dep/local_path_override pairs;
no RCR counterpart is asserted. Reuse the already-selected Eigen, Boost.Optional,
ROS/message and geometry/TF providers.
Do not introduce another dependency version or source patch without an actual
current-target need.

Keep public libraries as cc_library targets following the Phase 3 convention;
introduce shared/install exports when a runnable consumer requires that boundary.
Final ROS executables/tests collect the shared closure of their static
libraries, including geometry's message/TF dependencies. Vehicle-info's
parameter test must locate its real YAML through the package index; its pure
suite remains a separate target. Preserve both scoped and legacy include paths.
The existing calculator uses pinned RCR Python/YAML dependencies and the same
index. Launch files are exposed as resources; launch composition is not a new
Phase 5.1 system-level gate.

Exit criteria: each module's complete existing suite and any specified consumer
check pass with Cyclone DDS; its exported headers/resources work without host
ROS, apt/pip target dependencies or metarepository labels inside the component;
and the final journal records actual commands, results and limitations. The
vehicle calculator also needs a direct run with its default indexed YAML. No
Fast DDS run, full communication matrix, or repeat of the whole development
image is an automatic requirement here. Reuse unaffected Phase 3/4 evidence.

All five module gates passed sequentially with Cyclone DDS: Kalman (23 cases),
QoS (one consumer case), signal processing (12 cases), interpolation (32 cases)
and vehicle-info (15 cases), totaling 83 executed cases with no skips or
failures. The vehicle calculator also passed its default indexed-YAML run.
Each module has its own validated commit and journal entry. No source
compatibility patches or new dependency versions were needed.

Domain-specific point/PCL, mapping/Lanelet2, motion/trajectory and solver
packages belong to their selected Phase 5.2 runnable slices. Component-interface
and global-parameter/API composition belongs to Phase 5.3; CUDA/TensorRT remains
Phase 6. Additional common packages are not implicit Phase 5.1 scope.

### Phase 5.2: Runnable dependency slices (complete)

Split by executable dependency groups, keeping the package as the validation
and commit boundary. The groups below order investigation; they do not authorize
adding every dependency or patch at once. Refine later groups from their actual
source/test graphs as they begin.

| Subphase | Runnable boundary | Dependencies to introduce when needed |
| --- | --- | --- |
| 5.2.1 | Vehicle velocity converter → stop filter → twist2accel | Reuse the wrapper, generated interfaces, geometry and signal processing. Establish switchable standalone nodes, component records, resources and package tests. |
| 5.2.2 | Gyro odometer and EKF localization | Localization utilities, remaining TF helpers and diagnostics; then GNSS conversion with geography support. |
| 5.2.3 | Point-cloud sensing and CPU perception | Point types, debug/TF/PCL utilities, crop/downsample/ground filtering, clustering and object conversion, selected in dependency order. |
| 5.2.4 | Map loading and map-dependent localization | Geography, Lanelet2 utilities/extension, projection/map loaders, height fitting and visualization; NDT scan matching and pose initialization after their actual prerequisites. |
| 5.2.5 | Planning and control | Motion/trajectory utilities, solvers, route/path generation, smoothing, planner plugins and pure pursuit, in executable/test dependency order. |

Phase 5.3 retains API/system composition. A shared interface-specification or
test-support package required by a Phase 5.2 executable enters as that slice's
prerequisite; it need not wait for whole-system composition. CUDA/TensorRT
remains Phase 6. Source-less grouping metapackages do not need artificial build
targets. Exclude system-designer packages throughout.

#### Phase 5.2.1: Velocity and acceleration nodes (complete)

Start with `autoware_vehicle_velocity_converter`, not the entire group at once.
Its existing suite consists of five algorithm cases and one RCLCPP pub/sub case
across two test targets. Retain both even though CMake omits the node target
when ENABLE_AGNOCAST=1. Run the complete existing suite with
`--config=no-agnocast`; its peers and executor are RCLCPP-only. Compile Agnocast
support unconditionally and test enabled behavior separately.

Validated integration pattern:

- package-local algorithm and node libraries, a shared component, component
  records, config/launch resources and the original two test files;
- a wrapper-owned Bazel adapter expanding its existing switchable-main template
  with the executor pair selected by this package's CMake:
  AgnocastOnlyCallbackIsolatedExecutor / SingleThreadedExecutor;
- root-owned standalone behavior tests that load the real parameter YAML,
  override the speed scale and check output/header/covariance plus orderly
  SIGINT shutdown with each runtime backend. The enabled case composes the
  existing root bridge plugins; no component depends on that root label.

The adapter supports only the currently needed executor pair. Extend it when a
current package needs another pair. Resolve rule-owned template and dependency
labels in the wrapper module. Reuse RCR component record generation and ament
resource rules instead of introducing another plugin registry. Keep component
source files unchanged until a build or behavior check demonstrates a need.

Validation order (build pause lifted; proceed sequentially):

1. Build the converter's complete target surface with Cyclone DDS.
2. Run both existing targets with no-agnocast, requiring all six cases and no
   dependency-related skips.
3. Run its standalone RCLCPP behavior test.
4. Prepare the existing kernel/heap-hook/bridge prerequisites and run the
   standalone enabled behavior test without preloading the Python driver.
5. Update the same journal entry with real results, commit the validated module
   and its necessary wrapper/root support, then prepare stop filter and
   twist2accel as separate module tasks. Their inspected test inventories are
   seven and twelve cases respectively; enumerate their required behavior
   checks before writing their definitions.

All three package gates passed with Cyclone DDS: six converter, seven stop-filter
and twelve acceleration cases, with no skips, plus eight standalone cases
across RCLCPP and Agnocast (both acceleration input modes). Shared dependencies
were built once and reused; native children alone received heap preload.
The installed 2.4.1 kernel/device is accessible from host execution. No source
compatibility patches were required. RCR debug messages 1.16.0-1.rcr.0 and
nav_msgs 5.9.3-1.rcr.0 are validated inputs for stop filter. The expanded bridge
library required a costly initial compile; subsequent node checks reused it.

Original package tests remain alongside their source. Added tests, adapters
and fixtures live under bazel/tests/<package>/ with root runtime composition.
Each validated package retains a separate commit and reproducible journal entry.
No Fast DDS, broad communication matrix or container sweep was run.
Phase 5.2.2 follows this slice.

#### Phase 5.2.2: Localization (complete)

Proceed in package boundaries: localization utilities, gyro odometer, EKF
localizer, geography utilities and GNSS poser. Introduce remaining TF/message
providers only when the selected source requires them. Keep the full existing
RCLCPP suites, including tests CMake omits when Agnocast is enabled; add targeted
enabled standalone checks for each node as in Phase 5.2.1.

All five package gates passed sequentially with Cyclone DDS:

| Package | Complete existing suite | Additional runtime gate |
| --- | --- | --- |
| autoware_localization_util | 33 cases across four targets | Existing suites exercise the library behavior. |
| autoware_gyro_odometer | 35 fusion/diagnostics/node cases | One standalone case per backend: all four outputs, covariance and healthy diagnostics. |
| autoware_ekf_localizer | 49 C++ cases across ten targets | Original XML launch behavior and exit assertions under each backend. |
| autoware_geography_utils | 21 cases across controlled grid-present/absent targets | Real pinned EGM2008 grid; no dataset-related skips. |
| autoware_gnss_poser | 44 node/characterization cases | One standalone case per backend with real geoid height conversion. |

This totals 182 C++ cases plus eight standalone/launch assertions, with
no failures or dependency-related skips. Keep the existing RCLCPP fixtures under
no-agnocast; enabled node behavior is validated separately. The only source
correction is EKF launch discovery synchronization in 5515a02e; production node
code is unchanged. Each package has its own integration commit and journal.

Validated inputs added for these targets are tf2_eigen 0.45.10-1.rcr.0,
sensor_msgs 5.9.3-1.rcr.0, RCR Lanelet2 extension 0.7.2-3.rcr.2 and its
transitive Lanelet2 1.2.1-8.rcr.2, plus the official egm2008-1 archive pinned by
SHA256 in the geography module. Reuse rosdistro's existing GeographicLib provider.
The real grid is a declared runtime/test resource, not a host install. Geography
exports geoid_grid and runtime_dynamic_deps for its consumers; no metarepository
label enters the component graph. Root bridge selection adds only the needed
Imu, DiagnosticArray and NavSatFix interface closures.

No Fast DDS, broad communication matrix or container rerun was required.
Phase 5.2 and Phase 5 overall remain in progress; the next slice after
point-cloud sensing/CPU perception is Phase 5.2.4 map loading/localization.

#### Phase 5.2.3: Point-cloud sensing and CPU perception (complete)

Use package gates in dependency order, reusing existing geometry, TF,
vehicle-info, wrapper and message support. Start with point types (33 existing
cases across two targets), then debug utilities (six static test declarations
across five case files plus their main) and crop-box filtering (ten algorithm
cases and one integration case). Add PCL utilities when a selected consumer
requires them (seven existing cases), then downsampling (twelve), ground
filtering (24), CPU clustering/object detection (25) and object conversion
(six). Inventory parameterized/expanded case totals and resource/runtime
requirements per module before implementation; these counts are source
inventories until commands validate them.

Point types uses only PCL common and the published point-cloud message wrapper;
do not pull the broad PCL shared provider into this first header-only boundary.
Add PCL conversion/filter/search providers when later nodes actually use them.
Select pinned Bazel dependencies instead of host apt/pip/rosdep installations.
CUDA targets and GPU behavior remain Phase 6. These particular filter/perception
nodes currently register ordinary RCLCPP components, so preserve their declared
backend rather than converting them to Agnocast as part of build adoption.
Run each complete existing suite with Cyclone DDS plus standalone/component
behavior appropriate to its executable outputs. No automatic Fast DDS or full
communication-matrix gate is added.

Point types passes all 33 cases with no skips using PCL common and the published
point_cloud_msg_wrapper 1.0.7-6.rcr.2. This pin is validated; no source patch or
broad PCL provider was needed. Debug utilities also pass all six existing
cases, validating autoware_internal_msgs 1.16.0-1.rcr.0 and the utility
1.4.2-4.rcr.2 counterpart with a local override. Crop-box filtering also passes
all eleven existing cases and one standalone cloud/polygon/published-time
check, preserving its ordinary RCLCPP component. Downsampling passes all twelve
existing cases and both standalone voxel/random behavior checks. Its native
expected header/manifest transition matches AWF core PR #1539; no algorithm
change is required by the pinned C++23 toolchain. Pinned pcl_conversions
2.10.0-1.rcr.0 and pcl_ros 2.10.0-1.rcr.1 provide the tested CPU PCL closure.
The local-only autoware_test_utils prerequisite also passes all 21 existing
cases plus its snapshot-executable service/YAML check; explicit fixture-owned
ROS shutdown fixes an observed process-exit failure. Ground filtering passes
all 24 existing cases and a standalone obstacle/published-time check after
portable float-constant and message-filter QoS fixes. Its existing rcpputils
expected header is available; no extra expected transition is needed. CPU
clustering/object detection passes all 25 existing cases plus both executable
centroid/debug-cloud checks without source changes. Object conversion passes
all six existing cases and its real executable field/UUID/twist check without
source changes.

Completion gate: 138 existing C++ cases across the eight package boundaries
above, plus eight standalone executable checks, all with Cyclone DDS and no
skips. Reuse the recorded module results; this is not an aggregate middleware
matrix or evidence for CUDA/GPU behavior. Source compatibility fixes remain
separate commits, associated with upstream where a matching fix exists. Phase
5.2.4 map loading/projection and map-dependent localization is next; introduce
its prerequisites only when the selected target needs them.

Source inspection finds no autoware_utils_pcl include/dependency in the selected
sensing/perception packages. Defer that utility's local adoption until an actual
consumer (such as NDT in Phase 5.2.4) requires it; this group uses native PCL
and conversion providers directly where its sources need them.

#### Phase 5.2.4: Map loading and map-dependent localization (complete)

Start with map projection, whose current source requires component-interface
specifications. Neither package has a published RCR module, so introduce local
modules in dependency order. Preserve the specifications package's full domain,
concept, manifest, type-hash and C++17 compatibility tests, including its opt-in
hash freshness check. Do not silently skip or refresh a dependency-skew failure.
Then validate the projection loader's two C++ suites and four original launch
suites with RCLCPP, plus relevant enabled Agnocast behavior. Reuse the existing
Lanelet2 extension/geography providers until a current consumer exposes a need
for local source adoption. Continue with both map loaders, height fitting and
map visualization, then NDT scan matching and pose initialization after their
actual prerequisites. Inventory each package's complete suite before coding it.
The specifications prerequisite passes all 30 existing cases, including C++17,
manifest regeneration and explicitly enabled type-hash freshness against its
unchanged committed fixtures. No source patch or fixture refresh is needed. Projection loader also passes
all fourteen C++ cases, four original ROS launch suites (eight cases), and both
RCLCPP/Agnocast publication probes without a production source patch. Its enabled
gate uses the existing MapProjectorInfo bridge plugin and built heap hook.
The map loader requires the unpublished local Lanelet2 utility library next.
Its first build exposes a missing current traffic-rule header in the newest
published extension 0.7.2, so select the local 1.3.0 extension snapshot. Preserve
the published target labels and Lanelet 1.2.1-8.rcr.2 family. All19 active extension
cases pass, plus 100 cases in its existing complete geography/projection/GNSS/test-
helper consumer suites, original projection launches, snapshot behavior and both
GNSS/projection backends. No extension source patch is needed. The utility's full 173-case gate now passes across all eleven suites. A focused
test-only fix replaces unspecified nearest-lanelet ID ties with distance/geometry
assertions; production selection stays unchanged. Plotting examples and Python
maintenance tools remain separate consumers from this compiled-library boundary.
Both map loaders now pass the complete 55-case C++ suite, both original launch
suites (four cases) and four executable pub/sub/service checks across RCLCPP and
Agnocast. No map-loader source patch is needed. Preserve the full C++ RCLCPP
contract rather than omitting its conditionally excluded node/service tests;
enabled behavior uses the real executable/hook/bridge. Height fitting and map
visualization are next. The legacy external-API map-hash Python node remains
Phase 5.3 system/API composition, separate from these two C++ loaders.
The central-interface dependency refactor is complete before height fitting.
It preserves the existing 22 metadata roots and 21 C++/shared provider pairs in
one declaration list, forwarding providers through all_interfaces. Narrow
sensor/diagnostic selections remain unchanged. Template checks, full generated
plugin compilation/linking and all eleven bridge-plugin runtime cases pass with
Cyclone DDS, with no skips. The manifest contains 207 interfaces (180 messages,
27 services); service-event factories remain included.

Height fitting is complete: all fifteen kernel and two fitting/TF cases pass,
as do whole-cloud and partial-service executable probes in both backends.
The opt-in MultiThreadedExecutor fallback preserves its CMake contract while
existing callers retain SingleThreadedExecutor. The internal-localization
1.16.0-1.rcr.0 pin is validated by these builds and service checks. Its consumed
PoseWithCovarianceStamped service and the parameter interface family are
registered only in the central declarations; AsyncParametersClient needs all
six parameter services. The expanded manifest has 229 interfaces. Wrapper
regressions pass (37 C++ cases per backend and 66 Python cases), along with all
eleven bridge-plugin cases. No duplicate plugin dependency list is required.
Map visualization is complete: all seven existing C++ cases, the original
launch suite, both executable publication/late-subscriber checks and eleven
bridge-plugin cases pass. MarkerArray is selected centrally; the expanded
manifest contains 234 interfaces (198 messages, 36 services). The original
SingleThreadedExecutor fallback and full RCLCPP test contract are preserved.
No production source compatibility patch is needed.

Continue in dependency-related work groups, preparing and validating prerequisites
and their consumer in one step. Retain package-scoped completion gates and
separate eventual commits. The NDT group integrates autoware_utils_pcl
and autoware_ndt_scan_matcher together. All seven PCL utility cases and all
52 NDT C++ cases across seven targets pass, together with the original two-case
NDT launch suite and actual activation/map-loading/alignment/shutdown in both
backends. Use the pinned LLVM 21.1.8 OpenMP library and preserve the x86 SSE4.2
contract on kernel/node/tests. The transitioned LLVM target supplies headers
but its linker inputs are lost through the native shared-library graph aspect;
a package-local cc_import of its declared archive restores native ownership and
passes compilation, linking and both runtime gates. No host OpenMP dependency,
production source patch or central-interface expansion is required.
Pose initialization is the current three-package group: component-interface
utilities, motion utilities and the pose initializer. Their complete existing
C++ gates pass (25, 118 and 23 cases). Preserve the manifest fragments, service/
subscription registration and introspection checks, and motion benchmark case.
The initial Clang/libc++ profile required moving named member-function pointers
into std::bind for RCLCPP trait matching. The current GNU profile restores all
six original bindings and passes the complete package suite; see the
[validated reversal](JOURNAL.md#gnu-callback-cleanup).
The executable gate checks DIRECT/AUTO initialization, reset/state publication,
trigger order, empty-input rejection and clean exit in both backends. Register
only LocalizationInitializationState from the ADAPI package centrally and run
the expanded bridge's full eleven cases. Both executable gates pass, including
trigger sequencing and state/reset publication through ordinary ROS peers, and
all eleven bridge regressions pass. The central manifest contains 235 interfaces
(199 messages, 36 services). Phase 5.2.4 is complete. Phase 5.2.5 planning/control is next.
Keep package commits separate and heavy builds sequential; routine Cyclone DDS
only. Phase 5.3 system/API composition and Phase 6 GPU integration stay separate.


#### Phase 5.2.5: Planning and control (complete)

The first related group integrates native control endpoints using the already
validated motion and component-interface utilities: autoware_adapi_specs,
autoware_command_gate and autoware_simple_pure_pursuit. Both executables derive
from rclcpp::Node in the current source. Preserve that contract with the RCR's
rclcpp_components_register_node macro, shared component metadata and native
single-threaded launcher rather than introducing a middleware source change.
Use the checked-in ADAPI message snapshots at 1.9.2 and add their missing
package-local generator declarations. The registry overlay is not a substitute
for local sources. The same audit selects local internal debug, localization
and legacy messages at 1.16.0; validate their affected consumer closure.

The complete 18-case command-gate and 13-case pure-pursuit suites pass, including
real component discovery/loading. Actual executable checks pass for four mode
changes and rejection of an unknown mode without publishing, and for straight
tracking, terminal braking, empty-trajectory fallback and lateral correction.
Existing package indexes expose the Python peers' C shared/type-support closure;
tests explicitly set LD_LIBRARY_PATH=lib. No additional runtime index is needed. No production source patch or change
to the central Agnocast interface set is required. These targets are native
RCLCPP/Cyclone DDS consumers. Local provider selection is also covered by the
root regression suite and all eleven bridge cases.

The next related group is autoware_pyplot, the optional visualization export
from autoware_test_utils, autoware_trajectory and autoware_route_handler. Preserve
PLOT compilation and enable trajectory's existing ENABLE_TEST_PLOT switch.
Acceptance includes pyplot's original test, all 20 trajectory test sources,
all six route-handler test sources, all 19 CMake-declared trajectory examples,
and the existing test-helper suite. Preserve route-handler's one upstream
DISABLED_ case and report it separately; add no filters or dependency skips.
Use a root-owned embedded-Python launcher with the selected Python toolchain,
pinned Matplotlib wheels and Agg rendering. Tests write figures to Bazel's
undeclared-output directory. Keep new harness sources outside components.
This group is complete: pyplot's one case, all 293 trajectory cases, 158 active
route-handler cases (one upstream-disabled case retained), all 21 test-helper
cases and all 19 trajectory examples pass. Trajectory and route-handler each
produce 87 SVG figures; pyplot produces two PNGs and one SVG. The current
launcher uses the root-selected GNU C++ runtime and pinned wheel/libgcc inputs
with ordinary extension bindings; the [GNU loader gate](JOURNAL.md#gnu-python-loader)
revalidates all four plotting/embedding runners. Trajectory keeps its upstream C++17 implementation contract and needs
current-target expected/TF header fixes plus a four-ULP floating-point test
comparison; the journal and UPSTREAM_AWF.md record scope and evidence.
The next larger group covers six packages: autoware_planning_test_manager,
autoware_planning_factor_interface, autoware_objects_of_interest_marker_interface,
autoware_planning_topic_converter, autoware_path_generator and
autoware_mission_planner. Inventory their complete existing suites together:
two manager targets, one factor target, one marker target, two converter targets,
one five-source path-generator target and four mission-planner targets. Preserve
original test mains, assertions and resource/configuration inputs. Validate
planning-factor in both wrapper backends; the other components retain native
RCLCPP. Root-owned checks exercise all four produced executables. Select the
RCR generated-parameter macro for the path generator's original YAML schema,
using Bazel-resolved Python tools rather than host generation or a handwritten
replacement header. The accepted input is generate_parameter_library
1.3.0-1.rcr.0, matching the current RCR snapshot; its Python generator and native
runtime helpers pass generation, compilation and executable parameter checks.
All 108 original cases across 11 targets pass with Cyclone DDS. Planning-factor's
seven cases additionally pass with ENABLE_AGNOCAST=1 and the built heap hook;
its corrected test uses the actual backend executor. Four root-owned executable
checks also pass. The group is complete, with no skipped/disabled cases. Source
changes are limited to the demonstrated mission-planner TF include blocker,
quaternion endpoint comparison and planning-factor callback dispatch in tests.
Keep each package and source compatibility fix in separate commits.
Next take the OSQP/QP and velocity-smoothing dependency group together, followed
by behavior/motion planner foundations and plugins.

The solver/smoothing group integrates autoware_osqp_interface,
autoware_qp_interface and autoware_velocity_smoother together. Preserve the
existing OSQP 0.6 API using BCR 0.6.3.bcr.3; multiple_version_override retains
RCR's 1.0.0.bcr.3 selection for its separate consumers. Package-local generated
forwarding headers supply the ROS vendor's osqp/ include namespace. This avoids
source/API changes while the current solver tests validate the chosen inputs.
Only the legacy ABI is linked into these consumers; combining both OSQP ABIs in
one process is not a supported result of this experiment. ProxSuite
0.7.3-1.rcr.0 supplies the QP interface's second backend.
The complete gate is both solver suites, all five CMake-registered smoother
targets plus its existing stop-velocity test file (omitted from CMake), and the
actual smoother executable under JerkFiltered, L2, Linf and Analytical in both
backends. Keep original C++ suites on RCLCPP, matching the upstream node-test
contract; use the prepared heap hook, kernel module and bridge composition for
the enabled executable gate. Do not omit original node-interface tests or turn
their RCLCPP-only acceptance into a claim of enabled C++ suite coverage.
This group is complete: eight OSQP-interface, 16 QP-interface and 67 smoother
C++ cases pass without failures/errors/skips/disabled cases. Each of the four
algorithms also passes through the actual executable in both RCLCPP and enabled
Agnocast modes, including velocity-limit acknowledgement and clean shutdown.

The next group covers local autoware_object_recognition_utils, behavior-planner
common, behavior planner, stop-line plugin and motion-planner common. Preserve
all eight object-recognition test sources, six behavior-common sources, two
planner test targets, three stop-line sources and three motion-common sources.
Preserve motion-common's original DISABLED_Benchmark separately.
Build both standard and experimental planner executables and the original
plugin XML's two factories. Native RCLCPP/Cyclone DDS is the selected gate;
root-owned executable checks must prove plugin discovery, initial loading,
unload/reload, original YAML parameter values and clean shutdown for both
factories. Keep test helpers outside the production library closure. This group
is complete: all 137 active existing cases and both executable/plugin lifecycle
checks pass, with no failures or added skips. Motion-common's one original
disabled benchmark remains separate. Source changes are limited to the proven
recognition-test TF include and behavior-common test shutdown corrections.
The experimental planner gate validates assembly/lifecycle; full experimental
scenario parity remains outside this gate. Next take the motion planner and
obstacle-stop plugin group with their actual dependencies.
The next group integrates motion velocity planner and its obstacle-stop plugin.
Keep the node's actual native RCLCPP contract despite its CMake wrapper macro.
The complete gate is both original planner targets (14 cases), all seven plugin
test sources (39 cases), and the real executable loading/unloading/reloading the
plugin with original config values and clean shutdown. Register original maps
and YAML fixtures, and expose the plugin index to the node suite. This group is
complete: all 53 original cases and the executable's active-duplicate rejection,
unload/reload, parameter and clean-shutdown check pass on Cyclone DDS. Reloading
needed one production correction: detect active module instances rather than
cached pluginlib classes. Source and build definitions remain separate commits.
Next inspect core planning launch/resource composition and the remaining
Phase 5.2.5 completion criteria; full scenario simulation remains Phase 7.
The final adoption gate composes autoware_core_planning and autoware_core_control
through their original XML and config resources. All six planning nodes start
together; control's default and command-gate-enabled branches pass separately.
The affected complete suites pass all 167 original C++ cases, seven existing
standalone checks and six new active/shutdown launch assertions. Original XML
needed the existing vehicle parameter file passed to three omitted consumers;
Bazel resource fixes preserve libexec names and unique component library names.
The journal records exact commands, failures, fixes and the related AWF PR.
All planning/control packages now have Bazel support. Phase 5.2.5 and Phase 5.2
are complete, reusing prior unchanged module/backend evidence. This gate does
not claim full scenario simulation, an Agnocast aggregate launch or a new
Fast DDS compatibility run.

### Phase 5.3: System and API composition (complete)

Inventory the current system/API executable dependency graphs and existing
suites, starting with local packages not yet exposed through Bazel. Introduce
only the selected runtime closure and validate complete package suites plus
relevant API/state transactions. Compose remaining real launch/resource
packages when a runnable consumer needs them; do not create artificial targets
for empty grouping metapackages. Keep system-designer packages out of scope.
Phase 5 is complete; runtime images and full driving simulation are
Phase 7, with GPU dependencies introduced separately in Phase 6.

#### Phase 5.3.1: AD API and RViz adaptors (complete)

Integrate local autoware_adapi_adaptors, autoware_default_adapi and the real
core API launch/resource package together. Preserve all 13 adaptor-helper and
15 API-conversion cases, both custom test mains and the original interface-
version launch suite. Register the five original wrapper executables, with
MultiThreadedExecutor fallbacks where CMake selects them, and package-qualified
physical component names. Compose the published container runtime provider
with wrapper launch support. Introduce no manifest-only Flask/global-parameter
runtime when the selected source path does not use it.

The complete native suites and original launch pass. The original core API XML
also passes routing/localization/adaptor transactions and clean shutdown in
both RCLCPP and enabled Agnocast configurations, with process/preload assertions
proving the three-process container and five-process standalone paths. No
source fix, new dependency version or product-interface selection was needed.
Global/model context and the separate loader-based test XML are covered in
Phase 5.3.2. Full vehicle behavior is not established by these API fixtures.

#### Phase 5.3.2: Global parameters and remaining core launch context (complete)

Select global-parameter/model resources and remaining real core launches from
their executable/parameter dependencies. Prefer local descriptions and introduce
xacro or other providers only when the selected launch actually needs them.
Inventory complete existing suites and declare configuration/state gates before
implementation. Keep empty grouping packages and system-designer out of scope;
full vehicle simulation remains Phase 7.

The current group covers six local resource modules: sample vehicle description,
global parameter loader and core sensing, perception, map and localization.
They have no registered runtime suites. Their declared acceptance is the
original combined XML/Python context with real model and map resources, global
vehicle/clock inheritance, map publications, typed sensing-to-localization relay,
component discovery and clean exits, with use_sim_time false and true. A
path-generator probe receives vehicle data solely through the global loader.
The original relay and typed data gate validate the published topic_tools
1.5.0-1.rcr.2 runtime provider for the absent local dependency. Pin that release
and its lockfile inputs. All six native test targets passed; the loader-based
API XML also passed with enabled Agnocast and verified process/preload behavior.
No source patch was needed. Clock selection is tested without advancing /clock.
A possible future improvement is a model-specific parameter-loader target for
each vehicle model. Each target would fix the model choice and explicitly depend
on that description's resource index, making the model dependency static and
letting applications select it through a Bazel label. This adds per-model
boilerplate; a shared helper could retain common loading logic. Keep this as an
unimplemented option while the current loader accepts runtime model selection.
Vehicle/sensor description rendering and the top-level GUI entry point remain
separate investigation boundaries; this group does not assert full driving.

#### Phase 5.3.3: Vehicle and sensor descriptions (complete)

Inspect the remaining local core resource packages and original top-level launch
includes. Identify the minimum vehicle/sensor description rendering consumer and
its complete tests before introducing xacro providers. Keep dynamic model choices
explicit in the product bundle and preserve original packages. Separate headless
resource/launch closure from GUI execution and Phase 7 full simulation.

The module group is local velodyne_description, both local sensor-kit
descriptions and autoware_core_vehicle. Their original resource-only CMake
packages register no runtime suites. The gate includes the original vehicle
XML for each sensor kit, requiring rendered URDF, resolvable mesh resources,
calibrated static transforms and clean shutdown. The original vehicle launches
validate RCR xacro 2.1.1-3.rcr.3 and
robot_state_publisher 3.5.6-1.rcr.0; pin both inputs. Both sensor-kit variants
passed rendered URDF, mesh lookup, static transform and shutdown assertions.

#### Phase 5.3.4: Top-level headless launch and final package closure (complete)

Finish the six remaining local packages: autoware_component_interface_admission,
autoware_marker_utils, autoware_interface_spec_lint, autoware_test_node,
autoware_testing and the top-level autoware_core resource package. Preserve
three original admission suites, the original marker-conversion suite (including
its custom main), and all original interface-lint pytest files, supplying real
sibling specs/configuration and the built manifest generator rather than skips.
Exercise the example node's original launch and native component registration;
run autoware_testing's original generic smoke suite against that real executable.
No component code or Python test needs a metarepository label.

The original top-level core launch unconditionally starts RViz. Demonstrate that
headless startup is blocked, then add a default-on launch_rviz option as a
separate source fix. Run that original launch with RViz disabled and all eight
functional groups enabled: real model/map resources, expected node graph,
vehicle parameters, typed sensing/localization relay, planning/control graph,
API version request and clean shutdown. Cyclone DDS/native RCLCPP is the declared
aggregate configuration; reuse earlier enabled Agnocast module/API evidence.
No Fast DDS run is authorized or required for this gate. GUI execution, driving
simulation, hardware/sensor drivers and image packaging remain later scope.

Close Phase 5 only after every package gate above passes without dependency
skips or deferred failures, the all-74-package declaration inventory is complete,
and source changes, definitions, journal and steady-state conventions are
committed at their respective boundaries.

All gates passed: 204 cases across ten test targets, with zero failures, errors,
skips or disabled cases. All 74 local core packages now have module/build
rules and root local selections. The complete original aggregate starts and
shuts down headlessly with all eight functional groups enabled; the default-on
launch_rviz option preserves the GUI launch default. The root Bazel index
currently supplies the headless closure; GUI consumers must add RViz runtime
resources explicitly. No full driving behavior or GUI rendering is claimed.
Prior unchanged Agnocast/module evidence remains applicable; no new middleware
matrix is required to close this phase. Phase 6 is next.

## Phase 6: CUDA and TensorRT on x86 (complete, 2026-11-23)

Bring the required GPU SDK and local CUDA consumers into the Bazel graph,
without host toolkit discovery or apt/pip installation. GPU drivers/devices
remain execution prerequisites. The foundations, CUDA transport and selected
consumer group below are validated on x86. Additional consumers and target
architectures remain separate experiments. Pin accepted versions and patches
only after current consumers pass their complete suites.

### Initial decisions and validation boundaries

- Keep hermetic Clang 21.1.8 as the host compiler and keep CUDA language flags
  local to targets that require them. The current root selection uses one shared
  libstdc++ 13.3.0 for application and SDK consumers; see the
  [runtime qualification](#cpp-runtime-qualification). Earlier libc++
  boundary/header experiments remain historical evidence in JOURNAL.md.
- Try CUDA 13.2.2, matching the JetPack 7.2.1 planning baseline. Fetch the NVIDIA
  [redistributable manifest](https://developer.download.nvidia.com/compute/cuda/redist/redistrib_13.2.2.json)
  and required component archives with checksums. Add SDK components when an
  actual consumer requires them, rather than reproducing a provisioning list.
- Evaluate upstream rules_cuda 0.4.0 against RCR's 0.3.0.rcr.0 before selecting
  the rule implementation. Inspect their toolchain/linking differences and
  exercise the current compiler/runtime closure. Do not pre-apply architecture,
  component-patching, CUDA-header or reproducibility patches.
- Start with explicit sm_120 code generation for the available x86 GPU. Keep
  that product selection separate from package rules. The broader architecture
  matrix, SBSA cross-build and sm_110 verification belong to Phase 8.
- Try TensorRT 10.16.1.11-1+cuda13.2 from checksum-pinned NVIDIA binary package
  payloads. Extracting .deb data archives through Bazel is acceptable and does
  not require apt installation. The public Ubuntu 24.04 x86_64/SBSA indexes
  checked on 2026-11-18 do not list 10.16.2, although JetPack 7.2.1 specifies
  it. Preserve this version gap explicitly; x86 validation cannot establish
  compatibility with the Phase 8 SDK. Do not assume an arbitrary patch-level
  substitution is equivalent.
- Declare TensorRT builder-resource libraries loaded at runtime, plus its
  required GNU runtime libraries. Audit GLIBC/GLIBCXX requirements and pin the
  user-space runtime closure instead of silently using host libstdc++/libgcc.
  Keep platform downloads lazy and runtime paths repository-mapping aware.
  Do not change the existing core ABI-floor claim based on an unchecked vendor
  binary. Engine generation/compatibility is specific to the execution target;
  do not assume an x86 test engine can be reused on Thor.
- Run complete original module suites on the actual GPU; inspect case counts
  and reject dependency-related skips or zero-case successes. Preserve existing
  test mains and any CUDA test-object registration needed by the linker.
  Separate successful compilation, GPU execution and reproducibility claims.
  Measure reproducibility before adding compiler wrappers or deterministic-output
  patches. Phase 6.1 records the initial CUDA/libc++ corrections and their
  replacement by stock headers under GNU; later consumers establish additional
  needs separately.

### Phase 6.1: CUDA foundation and direct-provider experiment (complete)

Select the minimal pinned SDK/rules closure and integrate local
autoware_cuda_utils, including every original CUDA test source and its existing
main. First inspect autoware_cuda_dependency_meta's build exports: it contains
no implementation or runtime payload and its CMake extras add -fno-lto to C/C++
flags to avoid duplicate fatbinData symbols. Try direct rules_cuda toolkit,
CUDA runtime and CCCL dependencies in the consumer, without a separate Bazel
module for that shim. Inspect emitted compile/link actions for LTO and required
flags and pass the complete consumer suite, including Thrust coverage, before
accepting the omission. If a required effect is missing, express it in the
owning CUDA target/toolchain or add the smallest justified compatibility target.
Preserve the original package/manifest; this is a Bazel mapping experiment, not
permission to discard real local libraries, interfaces or package resources.

Initial acceptance: upstream rules_cuda 0.4.0, CUDA 13.2.2 redistributables and
LLVM/libc++ 21.1.8 passed all 17 original CUDA-utils cases on
sm_120, with no skips. Only cccl, crt, cudart, nvcc and nvvm are needed here;
use shared cudart. Keep the toolkit/root architecture settings in
third_party/cuda/cuda.MODULE.bazel and .bazelrc, and the header library/tests package-local.
No dependency-meta Bazel module is needed for this validated non-LTO build.
The configured compile/link actions contain no LTO-enable flags; revalidate
that conclusion if LTO or device-link settings change.

The initial x86 libc++ experiment required a policy override and narrow CRT
math-header corrections. The current GNU 13.3.0 profile uses stock CRT and Eigen
headers: both Eigen host/device cases and all 17 original CUDA-utils cases pass,
so the unused compatibility patches and policy override are removed. Keep the
TensorView Clang lambda correction; its compiler-parsing issue is independent
of the standard library. See [current evidence](JOURNAL.md#unified-gnu-runtime).
ARM/SBSA remains unvalidated.

### Phase 6.2: TensorRT foundation (complete)

Integrate local autoware_tensorrt_common against the selected binary SDK and
explicit runtime closure. Expose the real ONNX fixture and run its complete
original suite, including engine builds on the GPU. Inspect any CMake-only
find-module/meta dependency for required effects before creating Bazel modules;
validate concrete headers, definitions, linkage and runtime behavior directly.

The declared gate is all 13 original TensorRT-common cases, using the real
checked-in dummy ONNX fixture and GPU engine builds, plus the complete unchanged
CUDA-utils suite as the affected SDK regression. Build the public shared-library
export, not only the static library. SDK inputs are the six pinned x86 NVIDIA
10.16.1.11-1+cuda13.2 header/runtime payloads, with declared builder-resource and
GNU runtime libraries; audit ELF ABI/dependency requirements. The initial
experiment tried the pinned GNU 12.2 runtime; the current profile selects the
root GNU 13.3.0 provider. Keep CMake-only finder/meta packages
out of the graph only if direct providers preserve their required effects.
New SDK/test support stays with its module; no model-repository import or DDS
matrix is part of this foundation gate.

Accepted result: the pinned x86 TensorRT 10.16.1.11-1+cuda13.2 SDK passes the
complete 13-case original suite through the real shared export, plus all 17
CUDA-utils cases. The SDK module owns six NVIDIA package URL/hash inputs,
shared imports, system header classification and runtime-only builder data.
The native test launcher uses resolved runfiles. Initial engine-build process
snapshots confirmed the then-pinned GNU 12.2 runtime; current consumers use the
root GNU 13.3.0 provider and its [qualification gate](JOURNAL.md#unified-gnu-runtime).
Inspected imported
libraries require at most GLIBC 2.27/GLIBCXX 3.4.22/CXXABI 1.3.11. Keep the
NVIDIA driver host-provided and leave runtime-image/platform validation later.

Two source corrections are required: profiler's direct `<sstream>` include and
filesystem-header availability detection. Record them separately from Bazel
rules and associate the useful findings in UPSTREAM_AWF.md. The CMake finder
and CUDA meta shim need no separate module for this direct-provider closure.
The 256-byte ONNX test fixture remains local; model-repository adoption is not
part of this gate. JetPack's 10.16.2 and SBSA are still unvalidated targets.

### Phase 6.3: CUDA transport (complete)

Integrate local negotiated interfaces/library/examples and cuda_blackboard in
dependency order, at package commit boundaries. Inventory all current original
suites and example/component behavior before implementation. Preserve native
versus switchable node contracts and require the specified Agnocast worker/
backend checks with their actual runtime prerequisites.

Package boundaries and gates:

- **6.3.1 — negotiated_interfaces (complete):** all four original messages, their nested
  dependencies and complete generated target surface; no original runtime
  tests are registered. Validate consumers in the negotiation-library gate.
- **6.3.2 — negotiated (complete):** both original sources, public/shared exports and all
  76 existing cases (12 combinations, 32 publisher, 32 subscription) with
  Cyclone DDS. Preserve actual negotiation/renegotiation and callback behavior.
  These are native rclcpp nodes, not Agnocast-switchable nodes.
- **6.3.3 — negotiated_examples (complete):** eight original component executables and
  the lifecycle publisher, original launch resources and representative
  standalone/composed, remapping, type-adapted and lifecycle behavior. There
  are no original runtime test targets; define added behavior gates before
  implementation and keep their adapters under bazel/tests/.
- **6.3.4 — cuda_blackboard (complete):** library, publisher/subscriber components and all
  eight original cases (four mailbox, two publisher, one async publisher and
  one worker announcement). Require real GPU execution with no device skips;
  the worker-announcement case explicitly selects ENABLE_AGNOCAST=1 and needs
  its IPC listener available. Scope backend and component behavior checks
  before implementation; enabled kernel-backed execution needs its actual
  module/device and heap hook. Runtime prerequisites are not build prerequisites.

Accepted results: all 52 example targets and ten delivery/shutdown scenarios
pass. Blackboard's eight original cases, enabled publisher/async repeats, exact
GPU image/point-cloud round trips and cross-process compatible image delivery
pass in both backends. The original composed image pipeline preserves pixels
and metadata after a separately validated demo-header fix. CUDA-utils' 17 and
TensorRT's 13 original GPU cases pass on NVIDIA 595.99.02. Direct Agnocast tests
use the declared heap hook with the bridge off; no bridge matrix is claimed.
Select cv_bridge 4.1.0-3.rcr.3 for the registry-provided NumPy dtype comparison.
Keep the NumPy 2 source backport for this release archive. See the
[release regression](JOURNAL.md#cv-bridge-rcr3-retirement).
The library/examples remain CPU-only; real GPU gates belong to CUDA consumers.

Keep each validated package boundary and its evidence in a separate commit.
No Fast DDS compatibility check is part of these routine gates.

### Model repository and runtime-path convention

Import model repositories as squashed Git subtrees under src/models/, retaining
upstream URL and immutable revision. Each repository owns one Bazel module,
one ament package index, its weights and associated metadata, and its own
MODULE.bazel/BUILD.bazel definitions. Package metadata and resource registration
stay inside that repository boundary; do not introduce a root-owned aggregate
model-data package. The root selects local modules and composes concrete bundle
targets as runtime dependencies. This exercises editable model-engineering
inputs without maintaining upstream forks. The same repository boundaries can
later be checked out independently through submodules or a hypothetical pinned
models.repos manifest. Keep that manifest idea as an option, not a mandatory
per-model Bazel adoption step. The first supported repository is tensorrt_yolox;
no models.repos manifest is implemented.

Add one package.xml and minimal ament_cmake CMakeLists.txt per imported model
repository, alongside its Bazel files, so both build paths share a package name
and metadata. package.xml enables colcon package discovery; Bazel can create an
ament-index marker without it, but shared metadata is the chosen convention.
The model repository need not already be a ROS package upstream. Validate
colcon discovery/build and indexed resource lookup with --symlink-install before
claiming support or that large model payloads are not copied. Colcon users must
obtain and build the model packages needed by their selected launch and source
the resulting environment. A future models.repos could select those checkouts;
Ansible hf downloads into HOME alone no longer supply the required indexes.
The tensorrt_yolox package validates this build/index pattern; apply it to each
subsequently selected model repository.

Choose subtree subpaths from existing model-data-directory-relative paths where
practical; decide remaining subpaths with each consumer. Special case: use
src/models/diffusion_planner without a version directory, importing only the
revision selected by autoware_launch. The inspected diffusion_planner.param.yaml
selects v5.0; confirm the active consumer when importing, pin its exact commit,
and omit unused per-version imports. Version identity belongs in provenance,
not this subtree's directory name. Preserve the upstream LFS/Xet storage format,
materialize actual model bytes and prove a fresh-checkout/build cycle, including
retrievable payloads for locally changed weights; importing pointers is insufficient.

Update every affected autoware_launch model-path argument/parameter with its
resource provider. Resolve each bundle exclusively through its own indexed
share directory, e.g. $(find-pkg-share <model_package>); source checkout paths
are not runtime paths. Remove the common model data_path argument and its
forwarding/defaults rather than maintaining a second external-directory branch.
Do not inject absolute workspace paths, retain HOME defaults or provide an
Ansible-directory fallback. Keep model files and associated metadata addressable
as one declared bundle, updating root and independently invoked nested launch
entry points. Diffusion resolves its single flat indexed bundle; no legacy
version-directory branch is required.

Consequence: this changes the existing Ansible hf-download-to-HOME plus colcon
workflow. Developers must also obtain the model repositories, materialize their
large files, colcon-build the packages and source their installation before
launching consumers. Missing model package indexes are missing required
dependencies, not a reason to fall back to HOME or reintroduce data_path. Declare
the corresponding model-package runtime dependencies in launcher packages.
Keep repositories/ and ansible/ reference-only: do not add mandatory
repositories/models.repos entries, remove artifact downloads or delete the role
as part of each Bazel model integration. Those roles remain unchanged, but their
HOME downloads alone do not satisfy the new index-only launcher contract.

A future models.repos must carry an explicit caveat: current upstream Hugging
Face refs do not contain the package.xml/CMake/build support added to our
subtrees. A raw checkout is therefore not automatically colcon-buildable; it
needs the corresponding metadata/support and validation. MODULE.bazel marks
Bazel adoption independently of that manifest. package.xml and a supported build
definition enable colcon discovery/build; successful validation establishes
compatibility. If a manifest is later introduced, test its checkout/materialized
payload/build-support procedure before claiming a working collaborative setup.

Each model task must test indexed lookup from a relocated/materialized
bundle, its complete consumer behavior, launcher runtime dependency declarations
and colcon build/symlink-install/environment sourcing. The diffusion migration
must additionally validate its flat single-revision layout.
A hypothetical manifest checkout is a separate future compatibility experiment,
not a required marker of Bazel adoption.
Initial inspection found 26 launch files with HOME model-root defaults and one
active diffusion version suffix. Adopt remaining model providers and their
affected launcher paths together; do not claim global argument removal before
all corresponding providers land. Phase 6.2 keeps its dummy ONNX fixture;
introduce pretrained model repositories when a selected consumer requires them.

### Phase 6.4: Representative GPU consumers (complete)

Select autoware_tensorrt_plugins, autoware_tensorrt_classifier and
autoware_tensorrt_yolox as a related GPU/inference group. Validate each complete
dependency closure and existing suite. Kernel-only reference checks may be an intermediate experiment,
but cannot close an otherwise partially integrated plugin package. Introduce
additional vendor/model dependencies only when that consumer needs them. Apply
the model repository/runtime-path convention above to the complete selected
consumer closure.

Package boundaries:

- **6.4.1 — Sparse-convolution providers (complete):** inspect the pinned cumm/spconv
  artifacts used by the plugin sources; validate their CPU/CUDA/C++ ABI and
  device support before accepting inputs. Keep reusable providers under
  third_party/ and root-owned version selection. A vendor download is not
  proof that its C++ API can be linked safely with this toolchain.
- **6.4.2 — autoware_tensorrt_plugins (complete):** build the entire seven-kernel cuda_ops
  library and all eleven plugin creators, including sparse-convolution plugins.
  Run all original parameterized reference-kernel cases on the GPU, plus added
  library loading/creator and real TensorRT execution/serialization checks.
- **6.4.3 — autoware_tensorrt_classifier (complete):** expose the full classifier and GPU
  preprocessing library. No original runtime suite is registered; add inference
  and CPU/GPU preprocessing behavior checks with explicit expected results.
  The deterministic test-only ONNX fixture needs no pretrained model module;
  introduce production model resources only at their real consumer boundary.
- **6.4.4 — autoware_tensorrt_yolox (complete):** integrate its required local utility and
  interface closure, real model bundles and launcher paths. Preserve all label,
  detector and ROS node tests, including GPU/model-dependent cases without
  skips. Check actual detection/segmentation outputs and node resources.

Dependencies and model imports remain separate validated package/repository
commit boundaries. Refine exact behavior fixtures before each implementation;
the accepted results follow. Do not widen into unrelated perception packages
or alter the existing runtime/backend contract.

Accepted results: the complete plugin library (seven CUDA/twenty-four C++
sources, eleven creators) passes all eighteen original cases and two added
native TensorRT loading/serialized-engine checks. The classifier passes five
added inference/preprocessing cases; YOLOX passes all fourteen original cases,
including real FP16 detection, segmentation and Cyclone ROS delivery. Its local
utility/interface/decompressor closure passes complete suites. Launcher tests
resolve twelve YOLOX model/metadata paths in five files through the repository's
own index and check both affected manifests. No dependency-related skips remain.

Accepted sparse SDK inputs: spconv 2.3.8/cumm 0.5.3, cu130-rev1 amd64 release,
checksum-pinned under third_party/spconv. Its container API requires GNU C++ ABI
and GLIBCXX 3.4.32; build the pinned GNU 13.3.0 runtime and isolate that consumer
closure behind TensorRT's versioned interfaces. A narrow C++17 TensorView
conditional patch permits Clang 21 compilation, with positive/rejected conversion
and real SDK GPU-sort checks. Keep the default application toolchain unchanged.
The full patch/provenance/commands are in the Phase 6.4.1 journal.

The first model subtree, tensorrt_yolox v1.0 at
424d6b9cb94c939ae9ce6a22380e46c13f76b1da, owns its module/ament/colcon metadata.
All five LFS payload hashes match; a fresh independent checkout retrieves them
from the project remote and passes Bazel resource/relocation and colcon symlink
checks. YOLOX consumers have no HOME-model fallback. Other model repositories
and removal of the remaining shared data_path plumbing are future consumer
migrations, not a completed whole-launcher conversion.

The accepted Phase 6.1–6.4 boundaries are complete. Individual sparse-plugin
numerical accuracy, INT8 calibration, performance, full perception/GUI launches and bit-
identical application binaries are not established by these gates. Runtime
bundles/full driving remain Phase 7; Thor-compatible software builds remain
Phase 8. No new Fast DDS acceptance run was performed; it still requires
explicit approval. The x86 TensorRT 10.16.1 versus JetPack 7.2.1's 10.16.2 gap
remains explicit for Phase 8.

### Phase 6.5: TensorRT runtime engine/cache experiments (complete, 2026-11-23)

Decision recorded 2026-11-23: retain on-device engine generation and the current
build_only behavior as the starting point. Make the runtime/cache path compatible
with indexed, read-only model resources and measure the resulting behavior before
choosing whether engine compilation belongs in Bazel actions. This follow-up
adds no engine-generation acceptance requirement to completed Phases 6.1–6.4 or
Phase 7. Phase 8 retains its JetPack software-compatibility scope.

Start with autoware_tensorrt_common and the existing YOLOX consumer/model group.
Keep ONNX, external weights and model metadata versioned in their owning model
module and discoverable through its ament index. Treat generated engines and
sidecars as derived artifacts in a separately selected writable runtime cache;
do not write into model repositories, runfiles or immutable deployment payloads.
Keep existing runtime generation available while these experiments establish
which changes are necessary. Broader Universe consumers follow their own module
boundaries when their integration exposes a need.

- **6.5.1 — Establish the runtime baseline (complete, 2026-11-23).** Inventory engine, JSON and applicable
  calibration/histogram outputs and the existing complete module suites. Record
  model/SDK/plugin identities, GPU/driver profile, precision and shape settings.
  Measure cold generation, warm reuse and representative inference behavior.
- **6.5.2 — Exercise a separate writable cache (complete, 2026-11-23).**
  The common library passes thirteen original and eight cache cases. YOLOX now
  forwards an optional engine_path through detector/node/launches; generated
  engine/JSON/calibration/histogram outputs follow its stem, while supplied
  calibration/histogram inputs remain with the read-only model. Generated tables
  take read precedence. Valid prepared engines/tables no longer require an image
  list, and warm inference passes with a read-only cache.
  Acceptance covers the complete fourteen-case original YOLOX suites, nine added
  native cache cases and the existing fixture/launch/model-resource checks with
  Cyclone DDS and Agnocast disabled. Positive real-model profiles are traffic-light
  FP16, published segmentation INT8/clipping and fresh segmentation MinMax.
  Retain TensorRT 10.16. Fresh traffic-light INT8 calibration at default builder
  level 3 remains unsupported, checked as a caught-error regression. The later
  6.5.4 gate qualifies an explicit level-0 workaround. The single-image calibration probe does
  not qualify production accuracy. No test/dependency skip is accepted.
  [Source pattern, profile decisions and exact gates](JOURNAL.md#2026-11-23-phase-652--yolox-engine-paths-and-calibration-inputoutput-separation).
- **6.5.3 — Record the compilation-placement decision (complete, 2026-11-23).**
  Retain runtime generation. For deployment/startup preparation, run an isolated
  on-device build_only process with the final model/SDK/GPU/settings profile,
  then use the same cache for inference. Normal generation remains available for
  development. Keep model inputs immutable and caches replaceable; do not add a
  general GPU engine-output Bazel rule now. At this baseline warm loading still
  initializes builder/parser and reads ONNX; 6.5.5 separates startup behavior.
  Neither gate alone justifies an inference-only SDK payload or a production
  GPU distribution claim. Automatic cache identity,
  atomic/concurrent publication and production calibration accuracy are not
  implemented by this experiment. Revisit a narrow Bazel action only when a real
  product needs a hardware-qualified prebuilt engine and has a provisioned GPU
  execution profile. Preserve separate compilation and inference acceptance.
  [Decision, evidence and limits](JOURNAL.md#2026-11-23-phase-653--retain-on-device-engine-preparation).

- **6.5.4 — Isolate the traffic-light compiler failure (complete, 2026-11-23).**
  A TensorRT/CUDA/OpenCV-only diagnostic reproduces the Myelin failure with the
  matching flags and after removing Autoware's preference/input-range overrides.
  FP16 at level 3 builds/runs; fresh MinMax INT8 at level 3 fails; level 0 builds
  and runs with actual Int8/Half tensor formats. Expose builder_optimization_level
  (0..5, default 3) through the YOLOX detector/node and three launchers. Validate
  level-0 cold/warm traffic-light inference and image-free build_only reuse; keep
  the default-level error regression. SDK/model/driver pins and original precision
  defaults stay fixed. Lower optimization can worsen inference performance;
  single-image success does not qualify production accuracy or latency. The
  independent compiler matrix is manual/opt-in; the complete module gate remains
  required. Deeper vendor compiler debugging is outside the bounded task; resume
  broader Universe adoption.
  [Reproducer, observations and workaround](JOURNAL.md#2026-11-23-phase-654--isolate-the-traffic-light-compiler-failure-and-expose-level-zero).

- **6.5.5 — Separate engine preparation from inference (complete, 2026-11-23).**
  Add an opt-in prepared-only TrtCommon configuration, preserving existing build
  behavior for other callers. Read metadata from the restored engine, reject
  missing/incompatible plans without regeneration, and test ONNX-free inference.
  Extract YOLOX preparation into a shared setup function and a standalone CLI;
  keep model provider selection at the root. The ROS node defaults to requiring
  a prepared engine; allow_engine_build=true is an explicit development fallback
  and build_only remains compatible. Preserve and run the whole original suites,
  then test standalone FP16/INT8 preparation, read-only ONNX-free inference,
  missing-cache behavior and the existing shared-library consumers. Functional
  startup separation does not yet imply a builder/parser-free linked SDK payload.
  Do not introduce an engine-output Bazel action or a GPU execution framework.
  Complete gates pass: thirteen original common plus eleven cache cases,
  fourteen original YOLOX plus fifteen cache/calibration/preparation cases,
  five classifier and twenty plugin cases, one SDK ABI case and six Python
  support cases, with zero native failures/errors/skips. Resume broader Universe
  coverage; do not extend this into an inference-only packaging framework.
  [Common loading](JOURNAL.md#2026-11-23-phase-655--prepared-only-common-tensorrt-loading);
  [CLI, startup contract and acceptance](JOURNAL.md#2026-11-23-phase-655--standalone-yolox-preparation-and-prepared-engine-startup).

A later Bazel experiment would declare ONNX/weights, compiler/plugins, build
settings and calibration inputs, with engine/sidecar outputs. Pin SDK inputs;
use execution-platform constraints for a provisioned GPU worker and an explicit
compatibility profile plus runtime prerequisite checks. CUDA compilation alone
must not acquire a physical-GPU requirement. Descriptive tags do not provision
or validate a device. Check cache isolation and inference equivalence before
accepting this path; do not assume bit-identical engines or portability across
GPU/SDK profiles. No GPU executor framework or cross-platform engine production
is introduced by this plan.

Record reproducible commands, measurements, diagnosed failures and the final
choice in the same module-task journal as the experiments progress. The initial
YOLOX baseline takes 38.04 s cold and 1.59 s warm, with all three existing detector
cases passing on each pass and unchanged engine hashes/mtimes.
This is one full-test-process observation on the selected GPU, not a portable
performance threshold. The complete existing common/YOLOX suites also pass with
no skips. The separate-cache gate and compilation-placement decision are complete
for the selected profiles above; no new GPU build rule is accepted.
[Reproducer and results](JOURNAL.md#2026-11-23-phase-651--yolox-runtime-engine-baseline).

### Deferred product-owned engine profiles

Decision 2026-11-23: keep Universe parameterized and concrete engine preparation
policy in bazel/ or autoware_launch and above. Follow the
[ownership contract](development/gpu-models.md#engine-compilation-policy); do not treat CLI
or component YAML defaults as a qualified product profile.

Defer a profile-rule/manifest framework until a real GPU perception product needs
an engine in its launch/deployment closure. Start with one explicit product-owned
invocation of the existing CLI and its complete consumer gate. Declare calibration
inputs actually read, bind preparation and inference to one profile identity, and
introduce reusable rules only when that consumer establishes their requirements.
A GPU-backed engine-output Bazel action remains a separate later decision.

The local experiment/yolox-aot-only branch (3fbc62ae) is a parked API-changing
preview, not an accepted module integration. Its CPU rejection checks do not
qualify full inference. Keep its test-adapter migration, valid-engine GPU/ROS
checks, CMake parity and SDK payload work deferred while broader Universe adoption
continues. Current Phase 6.5.5 behavior on bazel remains qualified as recorded.

## Phase 7 — Runtime packaging and planning simulation (complete, 2026-11-23)

Follow the [packaging and deployment requirements](#runtime-packaging-and-deployment-requirements).
Complete each distribution boundary before expanding the application closure.

1. **7.1 — Native headless core bundle (complete, 2026-11-20).** The original core
   launch and selected sample indexes are exported through rules_pkg 1.3.0's
   runfiles support, with a separate verification companion. Both original cases
   pass natively after relocation and in a read-only, unprivileged, network-
   isolated Ubuntu 24.04 filesystem without ROS/Python installs or source/cache
   mounts. Parent/child executable and loaded-library audits allow only the
   loader/glibc outside the application. The owning wrapper exports its mains'
   logging provider; root composition selects real GL dispatch, pinned GNU and
   source-built zlib runtime providers. Scope is x86_64 CPU/Cyclone DDS with
   Agnocast disabled. See the [reproducible gate](JOURNAL.md#2026-11-20-phase-71--native-headless-core-distribution).
2. **7.2 — Runtime distribution variants and service supervision (complete, 2026-11-21).**
   rules_img 0.3.22 adds the unchanged native payload at /opt/autoware to
   digest-pinned Ubuntu 24.04. OCI and Docker-load exports contain both layers;
   assembly needs no container daemon or image-side apt/pip/rosdep. Payload
   parity, all image
   structure assertions, both existing behavior/shutdown cases, and SIGINT
   shutdown through the normal unprivileged image entrypoint pass on native
   Docker Engine with read-only roots and no network/workspace/cache mounts.
   Scope remains x86_64 CPU/Cyclone DDS with Agnocast disabled. See the
   [reproducible gate](JOURNAL.md#2026-11-20-phase-72--thin-oci-core-distribution).
   The single-entrypoint variant is complete; the s6, systemd and OSTree
   variants below are additional completion gates. A pinned QEMU guest is an
   optional additional OCI packaging check; a bootable OSTree deployment would
   require its own guest boot gate. Neither establishes real-time or GPU support.
3. **7.3 — AWF planning simulation (complete, 2026-11-23).** The original
   planning_simulator.launch.xml and selected autoware_universe closure support
   the documented RViz pose/goal/Auto workflow and repeatable headless driving.
   All nine launch targets pass nineteen cases. Relocated native and isolated
   OCI distributions each pass the complete startup/driving/shutdown gate.
   Scope is the selected sample-vehicle, rule-based CPU/Cyclone DDS profile
   with Agnocast disabled; this does not establish full Universe coverage.
4. **7.4 — Package-owned launcher resource exports (complete, 2026-11-23).**
   The local autoware_perception_launch module exports the four selected YOLOX
   launch XMLs and manifest. The existing model-path fixture collection lives
   under bazel/tests/ and uses owning-module labels; root BUILD.bazel is removed.
   Both resource suites pass all four cases, and the unchanged simulator builds
   without a root package. Scope is file exports only, with no perception
   :ament_index or claim of a complete perception runtime.
   [Integration pattern and gate](JOURNAL.md#2026-11-23-phase-74--package-owned-perception-launcher-exports).
5. **7.5 — Deployment directory and builder-container conventions (complete, 2026-11-23).**
   Runnable products remain in bazel/runtime/; native/OCI/OSTree delivery and
   service definitions live under bazel/deployments/, and verification archives
   under bazel/tests/. Only the optional builder dev.Dockerfile remains in
   images/. All twelve deployment targets pass with Cyclone DDS/Agnocast off,
   both OCI exports pass analysis, and all four application/verification archive
   hashes remain unchanged. Costly targets are now disabled by default through
   a separately validated opt-in. Follow the steady-state
   [expensive-target convention](development/testing.md#expensive-targets) for affected
   work and requested milestones. Phase 8 is not started by this cleanup.
   [Directory relocation](JOURNAL.md#2026-11-23-phase-75--deployment-directory-and-builder-container-conventions);
   [opt-in verification](JOURNAL.md#2026-11-23-phase-75--opt-in-expensive-system-and-deployment-targets).
6. **7.6 — Sourceable native debugging distribution (complete, 2026-11-23).**
   Compose the original simulator's runtime closure, the existing interface
   selection's Python/index projection and standard ROS CLI extensions. The
   opt-in native archive provides setup.bash/install.bash, ros2 and matching
   Python. Its relocated clean-shell gate preserves all 5,212 declared resource
   paths, imports all 433 selected interfaces, loads thirteen CLI command
   families and passes real executable/launch introspection and live
   node/topic/service/parameter interactions with Cyclone DDS/Agnocast off.
   The generic collector, SDK corrections and both shared launcher profiles
   have separate complete gates. Reuse unchanged simulator-driving/OCI evidence;
   no builder image, build cache or compiler SDK is part of this distribution.
   [Usage](development/deployments.md#sourceable-native-debugging-environment);
   [integration and acceptance](JOURNAL.md#2026-11-23-phase-76--sourceable-simulator-debugging-distribution).

Phase 7.2 task boundaries:

- **7.2.1 — Single-entrypoint OCI image (complete, 2026-11-20).** Retain the
  validated native bundle, image exports and existing complete image gate.
- **7.2.2 — s6 service supervision (complete, 2026-11-21).** The separate OCI variant uses
  s6-overlay/s6-rc as PID 1, the unchanged core bundle and a small dummy
  prerequisite service. Use explicit readiness notification to gate core
  startup. On unexpected prerequisite loss, stop the managed core and expose
  the failure; recovery requires an explicit product restart. Define orderly
  reverse shutdown; startup dependencies alone do not implement this policy.
  SHA-256-pinned 3.2.3.2 release inputs live under third_party/s6/; product
  definitions stay under bazel/deployments/ and tests under bazel/tests/. Both original
  core cases and all readiness/failure/restart/shutdown checks pass with a
  read-only image, UID/GID 1000, dropped capabilities and no network/source/cache
  mount. The complete affected native/plain-image regressions also pass.
- **7.2.3 — systemd service supervision (complete, 2026-11-21).** The
  separate OCI variant uses pinned Ubuntu systemd 255.4-1ubuntu8.19 as PID 1,
  Type=notify readiness and strict core-to-prerequisite requirements. Both
  original core cases and the complete readiness/failure/recovery/shutdown
  contract pass. Applications run as UID 1000; the manager runs as root with
  a private cgroup namespace, SYS_ADMIN and a container-local AppArmor override.
  The entrypoint makes only its private cgroup mount writable; no host-cgroup
  bind mount, host manager or privileged-container mode is used. See the
  [systemd gate](JOURNAL.md#2026-11-21-phase-723--systemd-core-service-supervision)
  for the precise runtime contract and dependency/failure-policy findings.
- **7.2.4 — OSTree native distribution (complete, 2026-11-21).** Reuse the native core
  payload and the systemd/core-plus-dummy service composition for versioned
  delivery through pinned OSTree 2024.5-1build2. The selected scope is application
  trees on a fixed supported OS: the OCI systemd variant is an isolated test
  harness, not the delivery artifact. Immutable checkouts plus atomic active
  selection, followed by an explicit product restart, implement activation.
  Whole-OS/bootc deployment is deferred. No host OS conversion or QEMU boot is
  required for this application-only scope. Pin generic OSTree tools/dependencies
  under third_party/; keep product assembly with root runtime/distribution
  definitions and added tests under bazel/tests/. No target-side apt/pip/rosdep
  repair is allowed. The full gate passes for A→B→A, including 23,665 native
  file/link comparisons, integrity rejection, interrupted preparation, all
  managed core behavior and preserved synthetic vehicle records. See the
  [OSTree evidence](JOURNAL.md#2026-11-21-phase-724--ostree-application-tree-distribution).

The OSTree gate must exercise two immutable, distinguishable revisions: verify
repository integrity and provenance, install/activate the first revision, update
to the second, and roll back to the first. Check the active revision, complete
core behavior, the dummy prerequisite relationship and clean shutdown after
each transition. Demonstrate that interrupted preparation leaves the previous
revision usable and that writable configuration/state is preserved under the
documented compatibility policy. Use an isolated disposable runtime; if the
selected scope includes OS deployment, actually boot/reboot into the selected
deployment and verify the booted revision. An application-only demonstration
must not claim bootloader/kernel rollback or whole-OS update support. Select
the exact inputs and verification commands before implementation. This is a
local deployment/update experiment, not production OTA or fleet orchestration.
In the state-preservation fixture, distinguish synthetic vehicle identity and
calibration records from replaceable domain resources. Preserve the former
across updates/rollback; full domain switching remains deferred as described
under [later priorities](#later-phases). A bootc-compatible OCI OS image is a
candidate for the bootable scope, subject to base/ABI and boot validation.
See the upstream [OSTree overview](https://ostreedev.github.io/ostree/introduction/)
and [deployment contract](https://ostreedev.github.io/ostree/deployment/), reviewed
2026-11-20; the selected application-only inputs and runtime gate were validated
2026-11-21. No bootable OS deployment is established.

For both supervised variants, the dummy daemon is product demonstration support,
not a change to core packages. It announces readiness and remains alive while
the core runs. The acceptance gate must demonstrate delayed readiness without
early core startup, normal operation, prerequisite failure stopping the core,
explicit restart recovery, plus reverse shutdown with no surviving children.
Reuse the existing core functional assertions against the supervisor-started
core, with a root-owned external-runtime adapter where necessary; do not launch
a second independent core graph to stand in for the supervised application.
Keep nodes, parameters, map/URDF delivery, velocity relay, version API, graph
endpoints and executable/library closure checks. Validate the new image
structure/configuration and reuse unchanged native payload evidence. Each
variant's full gate must pass before its module task is complete.

Implement and validate these tasks sequentially with Cyclone DDS and Agnocast
disabled, respecting user.bazelrc. Fast DDS requires fresh approval; GPU,
mixed-deployment frameworks and Phase 7.3 implementation are outside these
tasks. QEMU is conditional on the selected OSTree deployment scope. Commit the
validated boundaries separately with their complete gates and journal entries.

Phase 7.3 task boundaries (selected 2026-11-21):

- **7.3.1 — Simulation primitives (complete, 2026-11-21).** Integrated local
  autoware_learning_based_vehicle_model, autoware_simple_planning_simulator,
  autoware_dummy_perception_publisher and autoware_vehicle_door_simulator.
  All ten original simulator and both original SDF cases pass, alongside root
  embedding/move/teardown and original-launch motion/perception/door checks:
  20 cases in six targets, zero failures/skips. Interpreter lifetime corrections
  are separate source commits; package build boundaries are committed separately.
  [Evidence](JOURNAL.md#2026-11-21-phase-731--vehicle-door-simulator).
- **7.3.2 — Selected Universe implementation closure (complete, 2026-11-22).**
  The default rule-based planning, control, simulated perception and supporting
  system/API implementation dependencies have package-owned Bazel definitions,
  separate validated module commits and complete scoped gates. Evidence uses
  CPU/Cyclone DDS with ENABLE_AGNOCAST=0; preserved original disabled/skipped or
  unregistered cases are identified in each module's journal, not silently
  counted as passing. Full simulator composition remains the next task.

  **Dependencies and interfaces.** Shared traffic-light/boundary libraries,
  freespace/Python bindings, RTC support, local Tier IV messages, Universe
  utilities and grid-map iterator are available with their complete gates.
  Generic grid-map 2.5.0 core/CV/ROS/messages/costmap definitions, Eigen hooks,
  pinned archive and resource indexes stay below components in third_party.
  [Grid-map convention](../../third_party/grid_map/README.md),
  [interface/RTC gate](JOURNAL.md#2026-11-21-phase-732--simulator-interface-collector-and-bridge-compilation),
  [Universe utilities](JOURNAL.md#2026-11-22-phase-732--local-universe-utility-library).

  **Mission and behavior-path planning.** Mission planner/manual lane selection
  cover real routing, goal/arrival and preferred-primitive update/reset. The
  behavior-path shared API, planner/helper and all eight selected scene factories
  pass their original suites and individual/joint planner gates. Sampler-common,
  Frenet and Bézier prerequisites generate actual trajectories; goal planning
  opts into libc++ PSTL locally with the pinned serial backend. Bidirectional
  traffic has no implemented parameter-update callback.
  [Mission gate](JOURNAL.md#2026-11-21-phase-732--manual-lane-selection),
  [scene composition](JOURNAL.md#2026-11-22-phase-732--goal-planner-scene-plugin),
  [sampler decisions](JOURNAL.md#2026-11-22-phase-732--sampler-common-library).

  **Behavior-velocity planning.** The existing core planner/stop-line foundation
  and RTC helper support the selected traffic light, detection area, virtual
  traffic light, no-stopping area, crosswalk, walkway, intersection and blind-spot
  factories. Standard/experimental entrypoints and complete compatible original
  suites pass; the launcher selects the experimental factories. Blind spot's
  obsolete unregistered utility file remains outside the supported suite.
  [Signal/area gate](JOURNAL.md#2026-11-22-phase-732--traffic-light-behavior-velocity-plugin),
  [remaining scene gate](JOURNAL.md#2026-11-22-phase-732--crosswalk-behavior-velocity-plugin).

  **Motion, parking and planning support.** Path smoothing, scenario selection,
  external velocity limiting, all selected motion factories and the acados-backed
  path optimizer pass complete component gates. Distinct plugin-private types
  and node-owned parameter lifetime preserve joint loading/reloading. Keep
  executable Python runfiles and declared solver generation in the graph.
  Costmap/freespace parking, remaining-distance/time, hazard-light selection,
  planning evaluation and all four enabled validation factories are available.
  Joint component gates use component configs; they do not prove simulator
  driving, parking or full-route numerical accuracy.
  [Motion group](JOURNAL.md#2026-11-22-phase-732--run-out-motion-plugin),
  [optimizer/SDK](JOURNAL.md#2026-11-22-phase-732--local-path-optimizer-with-generated-mpc),
  [parking](JOURNAL.md#2026-11-22-phase-732--costmap-generator),
  [support](JOURNAL.md#2026-11-22-phase-732--planning-evaluator),
  [validation](JOURNAL.md#2026-11-22-phase-732--planning-validator-node-and-status-interface).

  **Control.** Follower-base, MPC/PID controllers, required pure pursuit and both
  follower entrypoints pass their suites and scoped control-output checks.
  Command conversion/gating, mode transition, shift selection, lane departure,
  control validation, AEB, collision detection and control evaluation pass their
  complete gates. Preserve the selected safety defaults; obstacle-collision and
  predicted-path checkers stay disabled unless another selected implementation
  needs their libraries. Compatibility/source fixes remain separate commits.
  [Follower](JOURNAL.md#2026-11-22-phase-732--trajectory-follower-node),
  [command group](JOURNAL.md#2026-11-22-phase-732--external-command-conversion),
  [safety](JOURNAL.md#2026-11-22-phase-732--control-evaluation).

  **Simulated perception.** Tracking, map-based prediction, dummy traffic lights,
  evaluation/analytics, local muSSP and both local pointcloud/laserscan converters
  pass 183 active cases in fourteen targets. Recorded bag loading, conversion,
  traffic passthrough/expiry and ROS-time boundaries are exercised. The original
  CPU occupancy launch loads the real converter/mapper and produces the expected
  probability grid: 127 SDK/factory cases plus two launch/teardown checks pass.
  GPU pointcloud/fusion implementations remain outside this CPU scope.
  [Perception](JOURNAL.md#2026-11-22-phase-732--dummy-traffic-light-publication),
  [occupancy](JOURNAL.md#2026-11-22-phase-732--cpu-occupancy-grid-pipeline).

  **System and API.** Eleven monitor/MRM/diagnostic modules, fourteen node
  entrypoints and tree CLI pass 77 original graph cases plus fifteen installed
  profiles in sixteen targets. MRM handler startup is not full vehicle-state
  arbitration. Universe AD API passes sixteen standalone profiles and its
  original nineteen-node composed launch, service/heartbeat/HTTP/shutdown gate,
  retaining all fifteen existing core conversion tests (33 cases/three targets).
  [System](JOURNAL.md#2026-11-22-phase-732--dummy-diagnostic-publication-and-system-gate),
  [API](JOURNAL.md#2026-11-22-phase-732--universe-default-ad-api).

  **Closing product gate.** Root collection registers the mixed-package status
  providers and API version service once, expands the selected AD API closure
  and includes the occupancy LaserScan. All nine descriptor/template/wire checks
  (152 generated wire types) and the complete 433-interface/505-instantiation
  typed plugin build pass.
  This is compilation evidence; runtime middleware matrices are not rerun for
  unchanged bridge code in this CPU phase.
  [Evidence and commands](JOURNAL.md#2026-11-22-phase-732--selected-implementation-interfaces-in-product-composition).

  Keep default-disabled planners/monitors and orthogonal system-designer packages
  outside this selected profile. Omit CMake-only shims only after preserving their
  actual native-provider effects and validating consumers. Follow actual local
  source/launch declarations; the smaller core-only launch is not a substitute.
  The original entrypoint composition/startup gate is recorded in 7.3.3.
  Pixi comparison remains deferred until full Universe integration.
- **7.3.3 — Original launch and resources (complete, 2026-11-22).**
  Package-owned indexes supply the sample vehicle/sensor descriptions and launch
  identities, five configuration packages and eight original launch packages.
  The independent autoware_map_asset module owns the official tutorial map,
  acquisition pin and portable index; root selects it. Its SHA-256 is
  5536fce7bb8db7688fdf94ec004118b898637ad0d5b6175108b10989dd6e93b9.
  [Map provenance](../../assets/map/README.md),
  [resource evidence](JOURNAL.md#2026-11-21-phase-733--official-tutorial-map-and-scenario-resources),
  [launch ownership pattern](JOURNAL.md#2026-11-22-phase-733--autoware_map_launch-resource-closure).
  The map hash/XML executable passes the complete seventeen-target loader gate
  (62 cases); the viewer-TF provider passes its original case and both installed
  PCD/vector behavior checks. Map defaults resolve the logical asset without
  path injection, and the selected rule-based launch has no common model data_path.

  Root //bazel/runtime:planning_simulator runs the original XML with sample
  vehicle/sensor identities supplied as caller-owned data. The supported profile
  is CPU/Cyclone DDS, ENABLE_AGNOCAST=0, rviz=false, default rule-based planners,
  simulated perception/vehicle and API localization. Default safety nodes remain
  enabled. The root-owned Cyclone URI raises the demonstrated RMW index capacity
  from 32 to 119; it is shared by the full test and runnable target. No host DDS
  installation/tuning or container is required. Compatibility fixes remain
  separate from build definitions: shared utility SDK ownership, stale diagnostic
  paths and the predictor's synchronized parameter defaults.

  The final eight original subsystem/full-launch targets pass all sixteen
  behavior/shutdown cases. All affected native suites and existing standalone,
  wire/resource checks pass; unchanged passing results are reused. The actual
  product command starts 56 processes and loads 41 components from a clean
  environment outside the checkout, then all 56 exit cleanly on SIGINT and the
  runner returns zero. This establishes startup and resource composition,
  not autonomous driving. RViz, route/engagement/motion and expanded distribution
  acceptance remain 7.3.4; no Fast DDS or enabled-Agnocast product result is claimed.
  [Exact product gate and remaining scope](JOURNAL.md#2026-11-22-phase-733--original-headless-planning-simulator-product).
- **7.3.4 — Lane-driving acceptance (complete, 2026-11-23).** The fourteen
  local RViz plugin modules pass all forty exported factories. The original
  window renders the map/panels/overlays with OpenGL 4.6; its actual
  pose/goal/Auto interaction produces visible motion, Routing Arrived,
  Motion Stopped and 0 km/h, followed by 57 clean exits. Typed driving passes
  with 16.70 m displacement, 3.60 m/s peak speed and 0.03 m final error.
  The combined affected module gate passes 29 targets. Source compatibility
  and collision-type fixes are separate from package BUILD definitions.
  Expanded native and isolated OCI distributions each pass all three
  startup/driving/shutdown cases with 57 clean processes, reaching final errors
  of 0.01 m and 0.04 m respectively. The normal OCI entrypoint loads all 41
  components and stops all 56 processes cleanly; its loaded-library audit
  permits only the base loader/glibc outside the application. Routine evidence
  stays CPU/Cyclone DDS with Agnocast off; Fast DDS requires fresh approval.
  [Product composition and exact driving gate](JOURNAL.md#2026-11-22-phase-734--original-rviz-runtime-and-typed-lane-driving).
  [GUI interaction](JOURNAL.md#2026-11-23-phase-734--original-rviz-lane-driving-interaction);
  [native distribution](JOURNAL.md#2026-11-23-phase-734--extracted-native-simulator-distribution);
  [isolated OCI distribution](JOURNAL.md#2026-11-23-phase-734--isolated-simulator-oci-distribution).

The version 1.4.0 tutorial and the current
[lane-driving page](https://docs.autoware.org/main/simulation/planning-simulation/lane-driving/)
were compared 2026-11-21: both use sample_vehicle/sample_sensor_kit, the original
entrypoint, pose/goal selection and ChangeOperationMode. The local entrypoint
selects Universe launch packages, rule-based planning, simulated perception,
vehicle simulation and localization_sim_mode=api; default scenario_simulation
and use_sim_time are false. The legacy HOME/data_path argument still present in
unadopted launcher paths is not a new supported resource convention. Resolve
that boundary when those consumers enter the graph, without unrelated edits now.
Routine 7.3.1 validation is CPU/Cyclone DDS with Agnocast disabled. No Fast DDS,
GPU, full communication matrix, QEMU or deployment-framework work is scheduled.

The local standalone autoware_simple_planning_simulator manifests do not require
Universe planning implementations. Its
[standalone repository](https://github.com/autowarefoundation/autoware_simple_planning_simulator)
and AWF's [extraction discussion](https://github.com/orgs/autowarefoundation/discussions/6892)
support investigating a core-only closed loop with that simulator and explicit
simulation inputs. This is source-level feasibility, not runtime evidence.
The current autoware_launch/planning_simulator.launch.xml selects the Universe
launch stack; preserving that exact workflow requires its actual dependency
closure. Review that boundary before implementing 7.3, rather than substituting
a core-only launch and declaring the documented simulator milestone complete.

## Phase 9: Broader Universe coverage (in progress)

Phase 8 retains its reserved JetPack software-compatibility scope. Execute
Universe coverage first under the agreed priority, preserving existing phase
identifiers and package-level validation/commit boundaries. Group related
packages for implementation and sequential builds; do not reopen the completed
simulator/packaging gate or run expensive targets automatically.

### Whole-repository scope and inventory

The 2026-11-23 census at 3f34693a finds 244 ROS packages under
src/universe/autoware_universe: 107 package-local MODULE/BUILD pairs with matching
root overrides and 137 packages without them. See the
[package ledger](UNIVERSE_COVERAGE.md) for category counts and exact assignments.
The presence of a definition is not a completion metric. Previous phase results
qualify their recorded targets/configurations; the final audit checks complete
package contracts and reuses unchanged passing evidence.

Keep all current Universe packages in scope, including examples, Python/tools,
resource providers, optional plugins and GPU/model consumers. Existing
system-designer exclusions are outside this census. Other local repositories,
including scenario-simulator sources, enter transitively when required; this
roadmap does not imply full adoption of every imported repository. Use direct
providers for an inspected source-less shim only under the existing working
rule and full affected-consumer gate. Do not create dummy libraries or silently
exclude packages to improve coverage counts.

### Phase 9.1: Radar input conversion and filtering (complete, 2026-11-23)

| Module | Complete acceptance |
| --- | --- |
| autoware_radar_objects_adapter | All 39 original conversion cases and seven original ROS node cases; switchable component/executable and indexed launch/config resources. |
| autoware_radar_tracks_noise_filter | Original noise-classification case and driver; ROS partition/header behavior check. |
| autoware_radar_threshold_filter | Original threshold case and driver; ROS filtering/header and parameter behavior check. |
| autoware_radar_scan_to_pointcloud2 | No original C++ suite; added ROS geometry/intensity/header and publication-configuration checks. |
| autoware_radar_static_pointcloud_filter | No original C++ suite; added synchronized radar/odometry/TF partition checks, including rotated sensor frames. |

Use local sensing/perception messages, geometry/utilities and PCL/TF providers.
radar_msgs is absent locally; the official RCR 0.2.2-5.rcr.2 release is accepted
by the complete affected builds/tests and recorded registry hashes.
All existing cases and root-added behavior checks are required. Routine gates
use Cyclone DDS with Agnocast disabled, matching original ROS integration tests;
no communication-layer change or Fast DDS run is scheduled. Build the selected
components, standalone executables and indexes, and keep new tests under bazel/.
Document/fix only demonstrated compatibility or implementation failures.

All five component/executable/resource-index builds and 55 native cases pass:
48 original plus seven ROS behavior checks, with zero failures/errors/skips.
Two redundant test-body ROS initializations are removed. The static filter uses
current Message Filters headers/QoS and returns the transformed sensor velocity
before ego compensation; the rotated-frame regression fails before that return
fix and passes afterward. No GPU, Fast DDS or expensive simulator/deployment
rerun is part of this group. Further Universe groups follow runnable dependency
closures; Phase 8 and engine-profile infrastructure remain deferred.

### Phase 9.2: Radar object conversion, fusion and tracking (complete, 2026-11-23)

Integrate one module at a time, preserving original suites and adding root ROS
behavior coverage for previously untested nodes. Routine gates use Cyclone DDS
and no-agnocast; preserve wrapper support where the component uses it.

| Module | Acceptance status |
| --- | --- |
| autoware_radar_tracks_msgs_converter | Complete: component/executable/index and three ROS behavior cases; no original C++ suite. |
| autoware_radar_fusion_to_detected_object | Complete: component/executable/index, six estimator and two synchronized ROS cases; current Message Filters API. |
| autoware_radar_object_tracker | Complete: four original cases plus four model/publication ROS cases, utility/component/executable/index builds; portable model includes. |
| autoware_simple_object_merger | Complete: four original ROS and two added timer/TF cases; both detected/tracked executables/plugins and indexed resources. |

Phase 9.2 closes with 25 native cases passing (eight original plus 17 added),
zero failures/errors/skips. All four package gates pass independently; unchanged
results are reused rather than rerunning the group. No Fast DDS, GPU, simulator
or deployment gate is required by this slice. Next: 9.3 shared time, logging and
command-mode types. CARLA v2 import remains deferred until near 9.20.

### Phase 9.3: Shared time, logging and command-mode types (complete, 2026-11-23)

Inventory each public header/library and component contract before implementation.
These packages register no original functional suites. Add standalone consumer
checks under bazel/tests and build each module's full public targets and index.
Use the pinned LLVM/Lyrical profile, Cyclone DDS for ROS behavior and no-agnocast;
no new communication-layer or costly product/deployment gate is implied.

| Module | Acceptance status |
| --- | --- |
| autoware_time_utils | Complete: library/index and four public interpolation/stopwatch cases. |
| autoware_glog_component | Complete: local dependency gate, indexed component/executable and two logger lifecycle/configuration cases. |
| autoware_command_mode_types | Complete: independently compiled headers, indexed package and two ID-domain consumer cases; direct cstdint dependency. |

Phase 9.3 closes with eight added consumer cases across these three packages,
15 local glog native/driver targets and all five existing CIE container launch
cases passing, zero failures/errors/skips. Root selects the local glog 0.6.0
snapshot through the existing shared SDK; native build features and full direct
consumer evidence are recorded in JOURNAL. No Fast DDS, GPU, simulator or export
rerun is claimed. Next: 9.4 CPU point-cloud and IMU preprocessing.

Upstream Universe#13540 has removed command-mode packages in favor of
driving_mode_manager. This plan covers the retained snapshot; source-refresh
work must revisit that architecture and the inventory explicitly.

### Phase 9.4: CPU point-cloud and IMU preprocessing (complete, 2026-11-23)

Integrate PCL extensions first, then the preprocessor's required local transform
buffer/dependency closure, followed by IMU correction. Build sequentially and
commit each complete module separately. Routine ROS gates use Cyclone DDS and
no-agnocast; explicitly check newly introduced enabled-only transport behavior.

| Module | Complete acceptance scope/status |
| --- | --- |
| autoware_pcl_extensions | Complete: all original point-type instantiations/index and six compiled API cases; field-limited and repeat-search regressions fixed separately. |
| managed_transform_buffer (prerequisite) | Complete: 12 original cases plus two external lookup/conversion cases with RCLCPP and Agnocast-only contexts; library/index/example build. |
| CGAL (prerequisite) | Complete: pinned 6.1.3 archive, explicit Boost/GMP/MPFR providers and six numerical checks; polygon consumers pass in the preprocessor. |
| autoware_pointcloud_preprocessor | Complete: 23 nodes/core/helper/index build, 185 original C++ cases, eight Python scenarios, nine added checks and node-free example; crop-box transport also passes Agnocast-only. |
| autoware_imu_corrector | Complete: both libraries/nodes/index/configuration, all nine original cases and two added correction/estimator frame cases; both added cases also pass Agnocast-only. |

Accepted CGAL 6.1.3 and Sophus 1.22.9102-4.rcr.2 satisfy the complete CPU
consumer gate. CGAL keeps GMP 6.3.0.bcr.2 and MPFR 4.2.2.bcr.1 to preserve
the existing shared build-rule baseline; see the CGAL journal for the experiment.
All original module suites and selected backend behavior gates pass, zero
failures/errors/skips. Source fixes are separate commits: PCL representative
state, managed-TF quaternion normalization, CPU voxel geometry/Lyrical APIs,
upstream-aligned Python row comparison and IMU TF directions. No Fast DDS/GPU
or expensive product rerun is claimed. Definition coverage is now 117/244;
127 packages remain without definitions. Next: Phase 9.5.

### Phase 9.5: Clustering, shape estimation and map-aware detection (complete)

Completed 2026-11-24. All ten package boundaries in the coverage ledger expose
libraries/components, executables and indexed resources, with their complete
original suites and selected added behavior gates. Package/provider boundaries
and demonstrated source fixes are separate signed-off commits. Builds ran
sequentially with Cyclone DDS; unchanged passing evidence is reused.

| Module | Primary cases (original + added) | Selected behavior/configurations |
| --- | ---: | --- |
| autoware_cluster_merger | 3 + 2 | Identity/transformed-frame payload and header preservation. |
| autoware_ground_segmentation | 3 + 2 | Original PCD fixtures, grid/non-grid scan modes; both added cases also pass Agnocast-only. |
| autoware_occupancy_grid_map_outlier_filter | 0 + 2 | Both radius modes, connected ExactTime inputs, TF and confidence partition. |
| autoware_compare_map_segmentation | 4 + 10 | All four static/dynamic variants, real map RPC/odometry, sparse cells/boundaries, elevation/lanelet filtering. |
| autoware_elevation_map_loader | 0 + 2 | Fresh map generation and saved-cache reload, inpainting off/on. |
| autoware_detected_object_validation | 12 + 5 | Occupancy, 2D/3D obstacle support, detected/tracked lanelet flow; both lanelet cases also pass Agnocast-only. |
| autoware_raindrop_cluster_filter | 5 + 1 | Nonempty intensity/confidence/label/range policy; added case also passes mixed ROS/Agnocast. |
| autoware_shape_estimation | 37 + 2 | Full original suite with CUDA off/on; geometric transport also passes Agnocast-only. Actual GPU batch-one/two, full/partial batches and cloud repetition/downsampling use a synthetic ONNX protocol fixture. |
| autoware_euclidean_cluster | 27 + 3 | Plain, voxel and semantic nonempty clustering; mixed voxel and Agnocast-only semantic profiles also pass. |
| autoware_detection_by_tracker | 0 + 4 | Nearest-track extrapolation, missing-track output, split-cloud merge and wide-cloud division for either target; full added suite also passes mixed ROS/Agnocast. |

Across the module gates, all 91 original and 33 added primary cases pass, plus
all twelve selected enabled cases with built/preloaded heaphook. The CPU-only
shape gate separately repeats its 37 original cases and geometric transport.
No required test group is skipped. Synthetic GPU/geometry checks establish
protocol and behavior integration, not trained-model accuracy or vehicle replay
performance. Fast DDS and expensive simulator/deployment gates were not selected.

Prerequisites include the complete 137-case GridMap/PCL provider gate, the
previous full preprocessor/filter-base gate and the 33-case object-recognition
utility suite. Geometry-only shape and clustering providers keep TensorRT/node
policy out of CPU consumers. Their shared owners explicitly export compiled
utility/object/interpolation dependencies. The actual tracker consumer exposed
and validated contraction of object recognition's PCL dependency to transforms.

Source fixes cover current ROS/TF/Message Filters/libc++ compatibility, dynamic
map-grid/index/distance and lanelet sampling, padded semantic-cloud output, and
preservation of the best divided detection candidate. JOURNAL.md records exact
commands, diagnosed failures and repeatable patterns. UPSTREAM_AWF.md associates
local fixes with inspected current sources and related PRs without treating
unrelated upstream work as a matching fix.

Definition coverage is now 133/244, leaving 111 packages without definitions.
Phase 9.6 is already complete; next is Phase 9.7 traffic-light geometry/fusion/
postprocessing. The full package-contract audit remains Phase 9.20.

### Phase 9.6: Object association, geometry and postprocessing (complete)

Completed 2026-11-24. All six package modules expose their original components,
executables and indexed resources. Package boundaries are committed separately;
the image locator's demonstrated Lyrical header correction is a separate source
fix. Root selects geometric_shapes 2.3.4-1.rcr.0 from RCR for OBB collision checks
because that implementation is absent locally; its compile/shared providers pass
the complete predicted-path consumer gate without a duplicate SDK definition.

| Module | Original cases | Added cases (Cyclone/RCLCPP) | Added Agnocast-only cases |
| --- | ---: | ---: | ---: |
| autoware_detected_object_feature_remover | 2 | 2 | 2 |
| autoware_image_object_locator | 0 | 2 | — |
| autoware_object_merger | 11 | 5 | 5 |
| autoware_object_sorter | 4 | 2 | 2 |
| autoware_predicted_path_postprocessor | 39 | 6 | — |
| autoware_tracking_object_merger | 0 | 2 | 2 |

The complete group gate builds 74 non-test targets and ten test targets: all
56 original and 19 added cases pass. All eleven selected enabled state/transport
cases also pass with the built/preloaded heaphook. Check payload/header and
covariance/identity preservation, TF/projection, stable filtering order,
association priorities, shape union and all three path interpolation modes with
normal/debug publication. Reuse unchanged passing results. No Fast DDS, GPU or
expensive product gate is required for this CPU group. Exact commands, SDK
warning boundaries and transferable fixture lessons are in the package journals,
ending with [group acceptance](JOURNAL.md#2026-11-24-phase-96--predicted-path-processing-and-group-acceptance).

Phase 9.5 is also complete, as recorded above. Subsequent groups keep their
existing phase identifiers; next is Phase 9.7.

### Phase 9.7: Traffic-light geometry, fusion and postprocessing (complete)

Completed 2026-11-26. All nine ledger packages expose their original components,
executables and indexed resources. Package/provider boundaries and demonstrated
source fixes are separate signed-off commits. Complete original suites run with
Cyclone/RCLCPP; selected wrapper peers additionally run Agnocast-only with the
prepared heaphook/device. Unchanged passing evidence is reused.

| Module | Primary cases (original + added) | Behavior and selected configurations |
| --- | ---: | --- |
| autoware_traffic_light_category_merger | 7 + 0 | Original synchronized empty/nonempty category flows; current Message Filters API. |
| autoware_traffic_light_selector | 23 + 1 | Four-stream association with known pixel offset, IDs/categories/header retention. |
| autoware_traffic_light_arbiter | 46 + 2 | External priority and mismatched-group policy; both added cases also pass Agnocast-only. |
| autoware_crosswalk_traffic_light_estimator | 18 + 1 | Mapped conflicting pedestrian color inference and retained vehicle group/stamp; added case also passes Agnocast-only. |
| autoware_traffic_light_map_based_detector | 24 + 0 | Calibrated projection and delayed TF interpolation/ROI widening; current TF2 headers. |
| autoware_traffic_light_occlusion_predictor | 0 + 3 | Foreground/background/reset, distance bound and real paired car/pedestrian output. |
| autoware_traffic_light_multi_camera_fusion | 95 + 2 | Exact/skewed approximate triplets, conflict output and diagnostics; both added cases also pass Agnocast-only. |
| autoware_traffic_light_recognition_marker_publisher | 0 + 3 | 64-bit regulatory group identity, multiple housings, text/color/geometry, no-map suppression and replacement. |
| autoware_traffic_light_visualization | 63 + 1 | Image pixels, lazy subscriptions, both image output modes, bulb extraction and map markers; added map peer also passes Agnocast-only. |

All 276 original and thirteen added cases pass, zero failures/errors/skips;
six selected added cases also pass Agnocast-only. Source fixes preserve test
semantics and correct demonstrated compatibility/map-identity issues; upstream
checks and commit associations are in UPSTREAM_AWF.md. Since image_geometry
sources are absent locally, root selects release 4.1.0-3.rcr.2; its eighteen
native C++ SDK cases pass. A narrow header-only prime synchronizer preserves
perception_utils's full eight-case suite. Independent image/map components keep separate shared SDK
closures and declare image transport's plugin index with its consumers.

No Fast DDS, GPU, simulator, GUI or deployment rerun is claimed. Model execution
remains in Phase 9.13. Definition coverage is 142/244, with 102 packages remaining;
next is Phase 9.8 localization adapters, landmarks and monitoring.

### Phase 9.8: Localization adapters, landmarks and monitoring (complete)

Completed 2026-11-26. All nine package boundaries expose their original libraries,
components/executables where applicable, and indexed resources. Original suites
run with Cyclone/RCLCPP; both wrapper monitors additionally pass their selected
Agnocast-only peers with heaphook/kernel2.4.1. Package/provider boundaries and the
OpenCV source compatibility fix are separate signed-off commits.

| Module | Primary cases (original + added) | Behavior and selected configurations |
| --- | ---: | --- |
| autoware_landmark_manager | 0 + 2 | Serialized map subtype/ID filtering, marker geometry and pose correction with either orientation policy. |
| autoware_geo_pose_projector | 0 + 2 | Projector readiness, calibrated origin/height, retained header/covariance contract and TF off/on. |
| autoware_pose_covariance_modifier | 0 + 5 | NDT/GNSS/mixed selection, covariance interpolation, suppression and expiry. |
| autoware_pose_initialization_requester | 0 + 1 | UNKNOWN/UNINITIALIZED/INITIALIZED transitions, AUTO/empty-pose request and multithreaded service progress. |
| autoware_localization_error_monitor | 2 + 3 | Healthy/warning/error diagnostics and ellipse payload; all three added cases also pass Agnocast-only. |
| autoware_pose_instability_detector | 3 + 2 | Original abnormal-data suite, consistent motion and pose jump/debug residual; both added cases also pass Agnocast-only. |
| autoware_pose_estimator_arbiter | 9 + 0 | Seven C++ shared-data/example-rule cases plus two original Python relay/shutdown cases; preserve both libraries and MultiThreadedExecutor. |
| autoware_ar_tag_based_localizer | 1 + 2 | Original constructor, generated AprilTag/blank-image behavior, static camera TF, interpolated pose and covariance. |
| autoware_lidar_marker_localizer | 0 + 3 | Both native point layouts, activation, reflector voting, corrected pose/covariance, debug cloud and flat-intensity rejection. |

All fifteen original and twenty added cases pass, zero failures/errors/skips;
five added monitor cases also pass Agnocast-only. ArUco sources are absent locally; root pins
5.0.5-3.rcr.2 alongside the existing OpenCV SDK. Portable OpenCV header names
replace installation-prefixed names; UPSTREAM_AWF.md records current upstream
checks and source association. Landmark support explicitly exports the compiled
utilities reused by its consumers.

LiDAR requires only point-layout predicates from the preprocessor. Publish a
narrow shared layout provider, retain its API through the filter base, and
preserve canonical PCL ownership. The complete preprocessor acceptance passes:
185 original C++ cases, eight original Python cases and all existing external
checks/example, plus the four selected Agnocast-only filter cases. Use padded
native-layout fixtures rather than weakening production layout admission.

Definition coverage is 151/244, with 93 packages remaining. These synthetic gates
qualify module behavior, not physical sensor/vehicle accuracy. No Fast DDS, GPU,
GUI, simulator or deployment gate is claimed. Next: Phase 9.9 YabLoc visual
localization.

### Phase 9.9: YabLoc visual localization (complete)

All five packages have module-owned definitions, original resources and their
complete selected Cyclone/RCLCPP gates. Keep package and source-compatibility
commits separate; exact commands and diagnosed failures are in JOURNAL.md.

| Package | Integrated surface | Passed gate |
| --- | --- | --- |
| yabloc_common | Eleven support/node sources, ground server and map decomposer | Four transform/codec/ground/map cases |
| yabloc_monitor | Availability module and monitor component | Missing/fresh/expired pose transition |
| yabloc_image_processing | All six image components and executables | Four raw/PNG, segmentation/detection, projection and overlay cases |
| yabloc_particle_filter | Two messages, shared support and three node components | Three original resampler cases, three prediction/correction cases, generated wire types and interface consumers |
| yabloc_pose_initializer | Five sources, multi-threaded executable and indexed model default | Three real-model/readiness/fallback cases plus model-resource and launch-path gates |

The separate src/models/yabloc_pose_initializer subtree owns module/package
autoware_yabloc_pose_initializer_models and both original materialized weights.
Its indexed ONNX path, hashes, relocation and colcon symlink installation pass.
The existing upstream ONNX/NHWC implementation needs no new inference patch.
Common ownership exports are qualified against every affected YabLoc suite;
unchanged monitor results are reused. Universe coverage is 156/244, leaving 88
packages without definitions. No field accuracy, Fast DDS, GUI, simulator or
deployment gate is claimed. Next: Phase 9.10 trajectory contracts and common
motion checks.

### Phase 9.10: Trajectory contracts and common motion checks (complete)

Adopt the five common checkers first, then adapters/concatenation/gating,
validator and ranking, and modifier/selector with their complete local closure.
Inventory each original suite before implementing its module; retain plugin,
parameter generation, interface and solver contracts when their consumers expose
them. Common boundary/obstacle/traffic-light libraries retain their complete
original suites; goal/path nodes receive public behavior checks. Select Cyclone
DDS and Agnocast for wrapper-enabled transport, with actual runtime prerequisites.
Use module-sized commits and reproducible journal entries. No Fast DDS, simulator
or deployment gate is selected. Coverage starts at 156/244.

| Common package | Passed gate |
| --- | --- |
| autoware_boundary_departure_checker | All 38 original cases |
| autoware_goal_distance_calculator | Three rotated-frame/live/freshness cases |
| autoware_obstacle_proximity_checker | All eleven original cases |
| autoware_path_distance_calculator | All three route/TF/timer cases on RCLCPP and Agnocast-only |
| autoware_traffic_light_compliance_checker | All 23 original cases |

| Trajectory assembly package | Passed gate |
| --- | --- |
| autoware_trajectory_adapter | Four selection/output/latency cases on RCLCPP and Agnocast-only |
| autoware_trajectory_concatenator | All17 core and five original wrapper cases; all five wrapper cases also on Agnocast-only |
| autoware_trajectory_gate | All eight original core cases and real service/routing/status/timeout behavior on both backends |

All twelve Phase 9.10 packages are complete: five common checkers, three
trajectory-assembly packages and the validator, ranker, modifier and selector.
Validated Universe coverage is 168/244, leaving 76 without definitions. The
required Cyclone/RCLCPP suites and selected Agnocast-only behavior gates pass.
No Fast DDS, simulator or deployment gate was selected. Next: Phase 9.11,
additional planners and behavior plugins, following the existing ledger order.

| Trajectory processing package | Passed gate |
| --- | --- |
| autoware_trajectory_validator | All 73 original cases, four report wire types and collector consumers; all four indexed plugins and active/shadow filtering/report transport on both backends |
| autoware_trajectory_ranker | All 40 original cases; six indexed metric classes and scoring/metadata/live parameter updates on both backends |
| autoware_trajectory_modifier | All 216 original cases, temporal-model generation and actual MPC solve; all 14 indexed plugins and two-candidate stop/selection transport on both backends |
| autoware_trajectory_selector | All ten original cases; actual concatenation/validation/ranking/adaptation and trajectory/score/indicator publications on both backends |

The modifier's solver-header projections are supported by the separately
validated acados SDK extension. Exact commands, source compatibility associations
and limitations are recorded in the respective module journals.

### Phase 9.11: Additional planners and behavior plugins (complete)

Start with direction-change, dynamic-obstacle-avoidance and external-request
lane-change managers. Preserve their original one/two/two-case suites; the
single direction-change case is a placeholder, so add real normal-route path
publication and initialization/parameter checks. Qualify individual and joint
plugin discovery using the existing executable/runtime harness with Cyclone DDS.
These three behavior-path plugins use RCLCPP; no native Agnocast or Fast DDS gate
is selected for them. Then adopt the remaining velocity plugins, publish the
sampler provider before its behavior plugin, and finish the standalone planners.
Use the existing 13-package ledger, module-sized commits and complete suites.
Coverage starts at 168/244. No simulator or deployment gate is selected.

Roundabout's installed TTC plotting tool requires ImageIO. Select its 2.38.2
universal wheel through third_party/imageio with a pinned URL/SHA-256 and reuse
the RCR NumPy/Pillow providers. The GIF roundtrip gate validates this dependency
before qualifying the complete plotting entrypoint with the roundabout module.

| Package | Passed gate |
| --- | --- |
| autoware_behavior_path_direction_change_module | Original placeholder plus finite-path/invalid-context behavior, individual startup/parameter update and eight-package joint composition |
| autoware_behavior_path_dynamic_obstacle_avoidance_module | Both original cases, individual startup/update/shutdown and nine-package composition |
| autoware_behavior_path_external_request_lane_change_module | Both original cases, both exported factory initializations/parameter update/shutdown and ten-package composition |
| autoware_behavior_velocity_no_drivable_lane_module | Five trajectory/polygon cases, indexed parameters, individual and joint experimental factory unload/reload; both walkway profiles pass |
| autoware_behavior_velocity_speed_bump_module | Five polygon/height-speed cases, indexed parameters, individual and three-package experimental factory composition |
| autoware_behavior_velocity_template_module | Unchanged-trajectory and empty-visualization behavior, indexed parameters, individual and four-package experimental factory composition |
| autoware_behavior_velocity_occlusion_spot_module | All five original cases, both factory lifecycles, standard two-package and experimental five-package composition |
| autoware_behavior_velocity_roundabout_module | Decision/object behavior, installed TTC plotting/GIF output and both factory lifecycles/compositions |
| autoware_path_sampler | Finite Frenet/Bézier candidates, node interpolation regressions, indexed component/executable and DDS trajectory/fallback behavior |
| autoware_behavior_path_sampling_planner_module | Real planner path/context checks, direct sampled generation/reuse, indexed factory/parameter updates and eleven-scene composition |
| autoware_surround_obstacle_checker | All three original cases: stop/hold/release and object/point-cloud planning factors; indexed component and executable |
| autoware_in_lane_mrm_planner | All 71 original cases, both node factories, stopping/profile latch/release on RCLCPP and native Agnocast, and actual rosbag recording/analysis |
| autoware_minimum_rule_based_planner | All 17 original cases, both modifier factories, candidate identity, optimizer debug publication and obstacle stop/recovery on both transports |

All thirteen packages are complete. Validated coverage is
181/244 (63 remaining). Phase 9.11 is complete.

Path-sampler acceptance exposes two independent implementation defects: spline
derivatives before the first interval and reference velocity/elevation copying.
Keep their corrections separate from build definitions; preserve complete
provider/consumer gates and direct boundary regressions in the root test layer.
The behavior plugin uses the smaller sampling providers directly. Its direct plan/reuse test
qualifies actual sampling independently from clear-road manager activation;
no additional behavior-path executable registration is required.

### Phase 9.12: Control gates, operators and calibration tools (complete)

Adopt all nine ledger packages in four execution groups: collision checking
(obstacle, spheric, predicted path); command gate and stop-mode operator;
joystick and control-performance analysis; steering-offset and accel/brake
calibration. Keep module commits independent and build sequentially. Inventory
and preserve each original suite; packages with empty/no tests need actual
algorithm/ROS behavior checks. Select Cyclone DDS for all packages, adding native
Agnocast behavior where the current node contract uses it. Gates cover collision
and recovery, command selection/filtering and stop transitions, synthetic joystick
commands, performance metrics, and deterministic calibration data/tools. Real
vehicle calibration accuracy is outside these software gates. No Fast DDS,
simulator or deployment gate is selected. Coverage starts at 181/244.

All nine complete module gates pass. Coverage is 190/244 (54 remaining).
Collision checks include real clear/collision/recovery behavior; command/operator
checks cover source arbitration, filtering, stop and expiry. The command gate
also passes its selected ROS-aware Agnocast executor profile with child-only heap
hook preload. All four joystick configurations, analytical performance metrics
and steering off/manual/auto persistence pass. Calibration replay verifies changed
raw/occupancy maps and CSV exports; reporting, original helper publishers,
service/client and the actual XML launch pass. Its scientific tools share the
pinned generic SciPy provider with acados. Preserve the two demonstrated
calibrator correctness/path fixes separately from build rules. See the
[calibrator journal](JOURNAL.md#phase-912-calibrator)
for full commands and the Python entrypoint/index pattern. No selected gate is
skipped; hardware accuracy, Fast DDS, simulator and deployment checks are outside
this phase. Next: Phase 9.13, traffic-light model execution and image tracking.

### Phase 9.13: Traffic-light model execution and image tracking (complete)

Progress: 5/5 module gates complete; coverage 195/244 (49 remaining).

Start at 190/244 packages. Adopt ByteTrack first, preserving its tracker/wrapper,
node and visualizer libraries, both components/executables and indexed Kalman
configuration. There is no original functional suite; require identity through
low-score association, temporary loss/reacquisition, expiry/new identity and live
tracked/UUID/image outputs with raw and default compressed transport. Inspect
actual source dependencies before retaining CUDA/OpenMP manifest shims.

Then adopt calibration-status classification and traffic-light classification,
fine detection and their composed pipeline with the complete original suites,
declared model/metadata providers and real GPU inference. Select model revisions
from current launch/test contracts. Keep model preparation choices in the root
product and writable engine caches outside indexed source/model data. Use Cyclone
DDS and the actual nodes' backend contracts; no Fast DDS, simulator or deployment
export gate is selected. Missing runtime/model prerequisites leave the affected
module incomplete rather than skipping tests. Commit each accepted module and
source compatibility fix separately.

Results: all five module gates pass, including their complete original suites
and live tracking/GPU behavior. The composed pipeline runs whole-image detection,
map selection and car/pedestrian classifiers on real weights. Its root-owned
FP16 profile qualifies cold preparation, unchanged warm caches, active execution
and clean shutdown. Canonical utility/vision owners and package-specific CUDA
helper SONAMEs permit composition without source algorithm changes. See the
[pipeline journal](JOURNAL.md#phase-913-pipeline) for commands and limitations.
Next: Phase 9.14, CUDA sensing and LiDAR model inference.

### Phase 9.14: CUDA sensing and LiDAR model inference (complete)

Progress: 7/7 module gates complete; coverage 202/244 (42 remaining).

CUDA preprocessing is accepted: all 15 original CUDA cases, five live original
XML profiles, three native transport/numerical cases in both selected runtime
profiles and the complete affected CPU suite pass. Keep the source timestamp/
teardown corrections separate from build support. Direct CUDA providers satisfy
the inspected shim's non-LTO effect; see the
[module gate](JOURNAL.md#phase-914-cuda-preprocessor).
Apollo is accepted with the v1.0 model revision
0b4e73bcfecfa9660c3d2782e2888aca5c2fdc2b: all three indexed model choices pass
cold/warm FP32 GPU XML execution, feature/clustering and portable resource checks.
See its [model provider](JOURNAL.md#phase-914-apollo-models) and
[module gate](JOURNAL.md#phase-914-apollo).
CenterPoint's v4.1 model revision 494c8171def40bd36cc2feb323e0a5acbfab132b has
validated LFS/index/colcon providers and native FP16 cold/warm execution for all
four bundles. All nine enabled original cases, eight perception SDK cases and
four new GPU kernel cases pass; inactive legacy drivers are inventoried
explicitly. See its [model gate](JOURNAL.md#phase-914-centerpoint-models) and
[module gate](JOURNAL.md#phase-914-centerpoint).
FRNet model v2.0 revision a53a1c11b0b28d31fd50a03abef5db0e830a5b3c has
validated OT128/QT128 LFS/index/colcon providers and cold/warm FP16 XML execution,
plus complete CPU/layout and device-kernel companions. Its demonstrated M_PIf
compile failure is corrected with CUDA's single-precision constant. See its
[model gate](JOURNAL.md#phase-914-frnet-models) and
[module gate](JOURNAL.md#phase-914-frnet).
TransFusion v2.1 revision 8f07eb93038bfd62e35d1f78e56a6b3fb76b12aa passes
LFS/index/colcon, all enabled originals, four current-API GPU cases and cold/warm
native FP16 execution. The reproduced padded-shuffle data-loss correction is
associated partly with closed/unmerged AWF PR #11712; launch extent is a separate
fix. See its [model gate](JOURNAL.md#phase-914-transfusion-models) and
[module gate](JOURNAL.md#phase-914-transfusion).
PTV3 model v0.1.1 revision d62e52800ecb7de41fa9cc530df2d5d18624cf2b
provides all three LFS-materialized encoder/head inputs and ML metadata via a
validated indexed/colcon provider; see the [model gate](JOURNAL.md#phase-914-ptv3-models).
PTV3 is accepted: all 55 original cases and FP16 cold/warm encoder plus both
task heads pass. Select the explicit pinned plugin/GNU runtime and current TF2
headers; see its [module gate](JOURNAL.md#phase-914-ptv3).
CUDA ground segmentation is accepted with both original DSOs/command/component,
six native cases in RCLCPP and enabled Agnocast, and the shipped composable launch.
The tested ROS/negotiated-input and compatible-output contract is explicit; the
reproduced empty-frame/row-size correction is a separate source commit. See its
[module gate](JOURNAL.md#phase-914-ground-cuda).
Next: Phase 9.15, BEV and multimodal perception fusion.

Accepted SDK input: keep Eigen 5.0.1.bcr.1. Its initial libc++ invocation-trait
correction is recorded in the [SDK experiment](JOURNAL.md#phase-914-eigen-cuda).
The current GNU profile passes the stock-header host/device gate and removes
that unused patch; see [runtime qualification](JOURNAL.md#unified-gnu-runtime).

Start at 195/244 packages. Adopt CUDA point-cloud preprocessing first, preserving
all five components/commands, both libraries and all 15 original cases. Require
actual GPU filtering/concatenation, added filter-family behavior and component
communication with Cyclone DDS. Build Agnocast support unconditionally and check
the applicable enabled runtime path with the existing CUDA-blackboard providers.
Then adopt Apollo, CenterPoint, FRNet, TransFusion and PTV3 with complete original
suites, real GPU/model profiles and repository-owned model indexes. Finish CUDA
ground segmentation after its preprocessing provider. Select concrete model and
precision policies at product level, keep caches writable and indexed inputs
immutable, and commit each module/model boundary separately. No Fast DDS,
simulator or deployment export gate is selected.

<a id="phase-915"></a>

### Phase 9.15: BEV and multimodal perception fusion (complete with BEVFormer deferred, 2026-12-01)

Phase-exit evidence: 4/5 module gates complete, with BEVFormer deferred.
The four available-model consumers are accepted. BEVFormer is explicitly deferred
under the [scope decision](JOURNAL.md#bevformer-scope-deferral); its gate remains incomplete.
Image-projection/PointPainting passes all 15 original and 10 companion cases,
plus the selected enabled Agnocast camera-association gate. See its
[module experiment](JOURNAL.md#phase-915-projection-fusion).
BEVFusion passes four native CUDA cases and three default-path/cold-warm runtime
cases, including both modalities and all-six-camera readiness. Its initial gate used a libc++ caller through the Point2Voxel C adapter. The
current GNU profile uses the direct SDK API, with model-consumer qualification
tracked in the runtime task above.
See the [BEVFusion gate](JOURNAL.md#phase-915-bevfusion).
StreamPETR passes all four GPU and two Python cases, including its three native
FP16 stages, five-camera readiness, temporal updates and desynchronization
recovery. See the [StreamPETR gate](JOURNAL.md#phase-915-streampetr).
BEVDet passes three helper and two Python cases, including calibrated six-camera
FP16 cold/warm inference, markers, current headers and clean shutdown. Its local
vendor passes all six cases. See the [BEVDet gate](JOURNAL.md#phase-915-bevdet).
Moving-vehicle temporal accuracy is not qualified by the stationary fixture.

Start with image-projection fusion and its PointPainting provider. Preserve all
four enabled original suites, four CPU fusion components and the CUDA PointPainting
component. Add camera projection/association, synchronization/history and actual
GPU/model output checks. Then adopt BEVFusion, StreamPETR, BEVDet and BEVFormer,
with separate model/vendor prerequisites and complete module gates. Inspect each
component's concrete calibration, transform, image/LiDAR and temporal contracts
before selecting its root-owned synthetic inference profile. BEVFormer is deferred
pending a qualified ONNX provider. The 2026-12-01 recheck confirms that the
upstream SharePoint link still returns HTML, and the suggested checkpoint mirror
has safetensors but no ONNX. The pinned DerryHub small custom-plugin export
configuration matches the node's five input and three output names/shapes; this
is a plausible exporter rather than an unrelated substitute. Its legacy
PyTorch/MMCV/MMDeploy native stack and CUDA 11.x/TensorRT 8.5 setup still require
an independently qualified export environment. Produce and inspect the actual
graph, validate custom operators and a numerical reference, then adopt the model
provider and complete temporal/six-camera runtime checks. Keep this package
unchecked until those gates pass; successful helper compilation or a synthetic
graph would not close it. See [pinned inputs and next gate](JOURNAL.md#phase-9202-bevformer-prerequisite).
Continue unaffected module integrations.
No future patch is selected in advance. Routine validation uses Cyclone DDS; select applicable
Agnocast behavior from each component's actual transport. No Fast DDS, simulator
or deployment export gate is selected. Keep each validated boundary separate.

PointPainting model v5.0 selects immutable revision
33119d71afd53fbc3994dcffc71e6247b76cdd5a, matching the inspected source/reference
artifact policy; verify materialized hashes and indexed/colcon paths before
native inference. See the [model experiment](JOURNAL.md#phase-915-pointpainting-models).

BEVFusion model v2.0 selects immutable revision
e1bf164b909d3c6c2642012f9b5ee4d827753220. All three weights and both ML parameter
sets pass materialization, isolated-index and colcon symlink/default-path checks.
See the [provider experiment](JOURNAL.md#phase-915-bevfusion-models). Native
camera/LiDAR and LiDAR-only execution have passed the module acceptance gate.

StreamPETR model v1.0 selects immutable revision
90f37d64186686ebc458509d69d3d4ca16d185c7, with three verified ONNX stages,
five-camera metadata and memory lengths 1024/1280. The independent index and
colcon symlink/default-path checks pass. See the
[provider experiment](JOURNAL.md#phase-915-camera_streampetr-models).

BEVDet model v1.0 selects immutable revision
391466349a1b39c93b9865364a8088110ca8d97b. Its single materialized weight,
independent index, colcon symlink and standalone/parent path checks pass.
See the [provider experiment](JOURNAL.md#phase-915-tensorrt_bevdet-models).
The local vendor and native six-camera consumer pass their complete gates;
see the [consumer experiment](JOURNAL.md#phase-915-bevdet).

### Execution order through complete Universe coverage

The following groups are the initial route through every remaining package.
Their exact package lists live once in the ledger. Counts below are stable
group assignments, not current remaining counts; use the ledger checkboxes for
completion. Implement related packages together and build sequentially; preserve module-sized commits/journals. Refine
within-group execution batches at task start. A prerequisite exposed by a real
consumer can be integrated earlier without changing these stable identifiers.
Dependency versions and source patches remain hypotheses until a current
consumer exposes and validates their need.

| Phase | Package group | Assigned packages | Principal gate |
| --- | --- | ---: | --- |
| 9.2 | [Radar object conversion, fusion and tracking](UNIVERSE_COVERAGE.md#phase-92-radar-object-conversion-fusion-and-tracking) | 4 | Conversion/fusion/tracking/merge outputs and complete original/ROS suites |
| 9.3 | [Shared time, logging and command-mode types](UNIVERSE_COVERAGE.md#phase-93-shared-time-logging-and-command-mode-types) | 3 | Time/logging/type consumers and resource/entrypoint contracts |
| 9.4 | [CPU point-cloud and IMU preprocessing](UNIVERSE_COVERAGE.md#phase-94-cpu-point-cloud-and-imu-preprocessing) | 3 | All CPU filter/IMU suites, point fields, TF and timestamps |
| 9.5 | [Clustering, shape estimation and map-aware detection](UNIVERSE_COVERAGE.md#phase-95-clustering-shape-estimation-and-map-aware-detection) | 10 | Geometry/map detection plus any required CUDA/learned-shape configuration |
| 9.6 | [Object association, geometry and postprocessing](UNIVERSE_COVERAGE.md#phase-96-object-association-geometry-and-postprocessing) | 6 | Association, covariance/identity, ordering and message flow |
| 9.7 | [Traffic-light geometry, fusion and postprocessing](UNIVERSE_COVERAGE.md#phase-97-traffic-light-geometry-fusion-and-postprocessing) | 9 | Map/ROI/visibility, synchronization, state arbitration and visualization outputs |
| 9.8 | [Localization adapters, landmarks and monitoring](UNIVERSE_COVERAGE.md#phase-98-localization-adapters-landmarks-and-monitoring) | 9 | Initialization, projection/covariance, landmarks, arbitration and diagnostics |
| 9.9 | [YabLoc visual localization](UNIVERSE_COVERAGE.md#phase-99-yabloc-visual-localization) | 5 | Image/map fixtures, particle-filter state, initialization and monitor behavior |
| 9.10 | [Trajectory contracts and common motion checks](UNIVERSE_COVERAGE.md#phase-910-trajectory-contracts-and-common-motion-checks) | 12 | Bounds/rules, trajectory continuity, ranking/selection and gate state |
| 9.11 | [Additional planners and behavior plugins](UNIVERSE_COVERAGE.md#phase-911-additional-planners-and-behavior-plugins) | 13 | Complete planner suites, plugin factories, lifecycle/reload and outputs |
| 9.12 | [Control gates, operators and vehicle calibration tools](UNIVERSE_COVERAGE.md#phase-912-control-gates-operators-and-vehicle-calibration-tools) | 9 | Control/operator transitions, command outputs and calibration replay/tools |
| 9.13 | [Traffic-light model execution and image tracking](UNIVERSE_COVERAGE.md#phase-913-traffic-light-model-execution-and-image-tracking) | 5 | Declared models, actual GPU inference, composed pipeline and image tracking |
| 9.14 | [CUDA sensing and LiDAR model inference](UNIVERSE_COVERAGE.md#phase-914-cuda-sensing-and-lidar-model-inference) | 7 | CUDA filters and LiDAR model/plugin profiles with actual GPU execution |
| 9.15 | [BEV and multimodal perception fusion](UNIVERSE_COVERAGE.md#phase-915-bev-and-multimodal-perception-fusion) | 5 | Multi-camera/LiDAR association, temporal state and GPU outputs |
| 9.16 | [Learned prediction, planning and control](UNIVERSE_COVERAGE.md#phase-916-learned-prediction-planning-and-control) | 4 | Declared model/Python/native closures and prediction/planning/control outputs |
| 9.17 | [System command modes, MRM, diagnostics and monitoring](UNIVERSE_COVERAGE.md#phase-917-system-command-modes-mrm-diagnostics-and-monitoring) | 18 | Service/plugin state, diagnostics, monitors and required OS/device/tool inputs |
| 9.18 | [Evaluation and simulator adapters](UNIVERSE_COVERAGE.md#phase-918-evaluation-and-simulator-adapters) | 8 | Metrics, protocol/scenario inputs, simulator services and failure/recovery |
| 9.19 | [Remaining RViz and interactive tools](UNIVERSE_COVERAGE.md#phase-919-remaining-rviz-and-interactive-tools) | 7 | Factories, Qt resources/slots, interactions and required graphical checks |
| 9.20 | Existing declarations and full package-contract audit | All 244 | Reconcile targets/tests/resources/configurations with accepted evidence |
| 9.21 | Composed products and distribution closure | Product gates | Affected end-to-end runtime and deployment acceptance |

The 137 pending packages are assigned exactly once across 9.2–9.19. A manifest
prerequisite check finds no remaining-package edge from an earlier group to a
later group; within-group providers precede consumers. This is a manifest-level
planning check, not proof of complete build/launch dependencies. In particular,
existing occupancy-grid and behavior-path packages name the still-unadopted
preprocessor/sampler in their manifests; inspect actual optional/source contracts
when 9.4/9.11 provide them and again during the baseline audit.

### Phase 9.16: Learned prediction, planning and control (complete)

Integrate Diffusion Planner, SIMPL Prediction, Smart MPC and TensorRT VAD at
separate module boundaries, with independently validated model providers.
The [Diffusion Planner baseline](JOURNAL.md#phase-916-diffusion-planner) passes
all 122 original cases, four native GPU/ROS cases and resource companions,
including affected SDK/plugin gates. The [SIMPL baseline](JOURNAL.md#phase-916-simpl-prediction)
passes all 49 original cases, two GPU/ROS cases and both resource companions;
its v0.1 provider also passes colcon interoperability.

The [Smart MPC baseline](JOURNAL.md#phase-916-smart-mpc) now passes all seven
CPU controller/native NN/Cyclone cases, including the actual indexed executable,
legacy sample checkpoint, iLQR/MPPI/hybrid outputs, MLP/LSTM parity, short
simulation and native font exception after ROS. Its CMake has no original
functional suite. The generic scientific-Python provider passes all four cases.
The exposed [GNU ABI export correction](JOURNAL.md#phase-916-exception-ptr-abi),
[unwinder bootstrap](JOURNAL.md#phase-916-python-unwinder) and
[checkpoint compatibility fix](JOURNAL.md#phase-916-smart-mpc-checkpoint) have
separate evidence. Offline GPy training, online adaptation and vehicle accuracy
are not claims of this runtime baseline.

VAD first adopts the official v0.1 model repository at immutable
1539e852f94d7a9afdc32b90cf65149fd0b429aa under src/models/vad,
with its own model index and colcon metadata. Its [resource gate](JOURNAL.md#phase-916-vad-models)
passes indexed lookup, materialization/relocation and colcon symlink/hash checks.
The [native integration](JOURNAL.md#phase-916-vad-native) passes all five native
cases and both two-case resource companions with Cyclone DDS and Agnocast off.
The complete library, three CUDA kernels, component and command build. The gate
qualifies the six-camera 640x384 export, original FP16 backbone/FP32 heads,
first-frame and temporal inference with BEV-buffer reuse, finite six-command
planning output, separate writable engine caches, raw/compressed plugin loading
and actual ROS publication. CMake declares no original functional suite.
Synthetic fixtures qualify execution, not driving accuracy or full CARLA
integration. Phase 9.17 is next; keep the existing SDK/compiler/SM pins.

### Phase 9.17: System command modes, MRM, diagnostics and monitoring (complete)

9.17.1 qualifies the command-mode decider framework and default policy plugin
at separate commit boundaries. All four framework and four policy cases pass,
including status/readiness/expiry, actual component/service/publication behavior,
mode conversion, manual/Autoware availability, retained-mode behavior and MRM
fallback. Its interface prerequisite also passes fifty generated wire-type
round-trips. Neither component declares original functional tests.
Use Cyclone DDS with Agnocast disabled for this RCLCPP-node baseline; build the
original switchable executor command and reuse unchanged executor qualification.
This does not claim an enabled-Agnocast runtime check for these commands.

9.17.2 qualifies the switcher framework (two cases) and all seven plugin
factories/behaviors (three cases), plus both ElectionStatus interface companions.
9.17.3 qualifies the driving-mode manager's sixteen original cases, generated
interfaces, live RCLCPP/Agnocast orchestration and top-level interface consumers.
Its independent timeout-fixture correction also passes isolated and shuffled
checks. 9.17.4 starts with the redundancy framework: all fifty-five original
cases, its wire-type closure and component service/publication checks pass,
including enabled Agnocast. The concrete provider package now passes all fifty
original cases, its three-class factory check and real CBOR/Unix-datagram protocol
check; the enabled original profile and wrapper protocol also pass. ADAPI
forwarding now passes both ECU-role cases on RCLCPP and enabled Agnocast.
The related MRM/service integrations and the final diagnostics/monitoring group
are complete. Phase 9.18 is next.
Keep required local dependencies in the graph,
inventory complete original suites and external prerequisites per module, and
validate transitions, timeout/recovery and plugin/resource discovery. The
[coverage ledger](UNIVERSE_COVERAGE.md#phase-917-system-command-modes-mrm-diagnostics-and-monitoring)
owns the eighteen-package inventory. Run sequential builds and complete module
gates before committing each boundary; system/simulator or deployment gates are
needed only when a changed product actually requires them.

#### Phase 9.17.5: MRM operators and service orchestration (complete)

The in-lane stop operator, steering-hold stop operator, reset manager,
topic relay controller and generic service divider are integrated together with
the 9.17.4 ADAPI gate. All eleven primary runners pass: 31 original and fifteen
added native cases plus 92 wire types. Five enabled companions pass thirteen
cases, and the original enabled logic runner passes seventeen. Preserve both
original steering-stop runners and all seven original divider cases. Add public
behavior companions for mode/profile and relay transitions, initialization/reset
orchestration, serialized/TF relay, all eight divider factories and diagnostics.
The current consumers require local ChangeTopicRelayControl and ResetMrm service
declarations; qualify those interfaces separately from implementation commits.

Use each package's existing library/component/command/index and test labels.
Prepare related packages and run their gates together to amortize build work;
keep acceptance and commits per package. Select the primary RCLCPP profile and
required enabled companions explicitly, following the original CMake backend
conditions. The [shared runtime support](JOURNAL.md#phase-917-system-test-runtime)
records grouped commands without introducing aggregate targets.

#### Phase 9.17.6: Diagnostics and monitoring (complete)

Graph merging/examples, ADAPI visualization, system monitoring and Velodyne
monitoring pass their complete selected x86 gates. All 119 selected targets
build; all sixteen primary runners pass, including the 49 original monitor
cases without skips, two graph examples, seventeen utility cases, real
NVML/CPU/memory/network behavior, marker/entrypoint and HTTP diagnostics checks.
The merger also passes with enabled Agnocast and the heap hook. Preserve the
original disabled copyright check; no dependency-related skip closes a module.
All three reader help paths execute successfully without privileged operations.
Pinned transformation/HTTP/Linux-tool providers and narrow stop-watch headers
replace implicit environment/umbrella dependencies. Keep demonstrated source
compatibility and mount-resolution fixes separate from build definitions.
The [journal](JOURNAL.md#phase-917-monitoring-gate) records commands, diagnosed
failures and limitations. Universe coverage is 228/244; Phase 9.17 is closed.

### Phase 9.18: Evaluation and simulator adapters (complete)

#### Phase 9.18.1: ROS evaluators and simulated infrastructure (complete)

Prepare seven related packages together: evaluation adapter, kinematic and
localization evaluators, scenario-simulator metric adapter, dummy infrastructure,
fault injection and redundancy command selector. Preserve every original native
and launch test. Add standalone peers for packages without functional tests and
for diagnostic conversion beyond the original metric-conversion case.

Declare the required local tier4_simulation_msgs interfaces and external-API
EngageStatus/SetVelocityLimit interfaces before consumers. Reuse the pinned RCR
diagnostic_aggregator and existing SDK providers. Expose narrow legacy accumulator
and polling-subscriber headers without importing the compiled utility facade.
Root selects local overrides and owns the all_interfaces collection.

The scenario adapter's current implementation consumes ROS metrics/diagnostics
and produces UserDefinedValue messages. Its original test needs no external
scenario-simulator service or client SDK. Add external inputs only when an actual
consumer or original test requires them.

All 111 selected targets build and all sixteen primary Cyclone/RCLCPP runners
pass, including every original case and both provider suites. The evaluation
adapter and selector also pass all six enabled Agnocast cases with the heap
hook. Correct the demonstrated localization message_filters headers and QoS API
without changing synchronization or tests; deliver that source fix separately.
Keep per-package commits after acceptance. Coverage advances to 235/244. The
[journal gate](JOURNAL.md#phase-918-ros-adapter-gate) records exact commands, prerequisites and package contracts.

#### Phase 9.18.2: CARLA client and adapter closure (complete)

Inspect the existing autoware_carla_interface implementation, client acquisition,
entrypoints, interfaces and original tests. Integrate its required local source
and pinned SDK/runtime closure. Declare a real CARLA service and scenario inputs
where required by acceptance; distinguish protocol peers from full simulator
qualification. The separately proposed CARLA v2 import remains deferred to the
later full-load milestone.

The current package has four original Python suites and no original live-server
suite. Qualify those without import skips, both C++ component commands, the
camera combiner, indexed sensor calibration and the native client's bounded
failure path. Required prerequisites are the local Lanelet2 extension Python
bindings, registry Lanelet2 Python binding builds and a Python 3.14 CARLA 0.9.15
client provider. Keep the protocol version aligned with this adapter's documented
environment. Real CARLA world/vehicle/sensor and full-stack simulator qualification
remain separate from these package gates.

All 53 non-test targets and sixteen runners pass with 81 cases and no required
skips: native client 3, Lanelet2 Python 19, local extensions 6, sensor resources 2,
cv_bridge 17 and adapter 34. Root pins the Python-3.14/client-0.9.15 wheel and
repairs declared native runtime paths; narrow Boost.Python/Lanelet2/cv_bridge
SDK patches and one source logging correction are qualified separately.
Universe coverage is 236/244. Phase 9.18 is closed; Phase 9.19 is next.
See [module patterns, failures and acceptance](JOURNAL.md#phase-9182-carla-gate).

### Phase 9.19: Remaining RViz and interactive tools (complete)

Prepare all seven ledger packages together, retaining separate package commits.
None has an original functional suite. Preserve CMake's plugin classes, library
names, moc headers and installed resources, using the selected Qt/RViz providers.
Add the ViewController factory base to the existing root factory companion.

Acceptance includes every exported factory plus real initialized RViz contexts:
bag pause/resume/rate services, active-generator score selection/reset, manual
lane-selection requests, traffic-signal map/GUI/publication/reset behavior,
traffic-light and feature-cloud rendering/properties, and camera controllers/tools.
Use authenticated X11 and the selected graphics runtime with Cyclone DDS; these
module gates do not require the full planning simulator or OCI export. Keep
source changes limited to demonstrated compatibility or correctness blockers.

All seven package gates and the entire shared RViz test suite pass: 28 runners,
including 21 factory runners covering 50 exported classes and seven initialized
Qt/ROS/rendering workflows. The selected indexed SVG icon decodes successfully;
rendered text/bulb, feature-cloud and panel captures were inspected. Separate
source fixes cover portable widget includes, MarkerCommon durations and the
camera scheduler's override signature. No full simulator/OCI rerun is required.
Universe coverage advances to 243/244; the deferred BEVFormer model input remains
unresolved. Phase 9.20's full contract/evidence audit is next.
See the [complete gate and per-package adoption patterns](JOURNAL.md#phase-919-rviz-gate).

### Phase 9.20: Existing declarations and full package-contract audit (complete with BEVFormer deferred, 2026-12-01)

Before the package-contract inventory, consolidate build-support conventions.
The interface descriptor regression now checks provider metadata during analysis;
the complete interface consumer suite remains required. Interface manifests,
Agnocast factories, runtime Python manifests, and launcher templates already use
native Starlark actions and need no generator rewrite. Keep content processing
and runtime behavior in declared tools under the
[language convention](development/build-rules.md#build-support-languages).
The shared Debian payload provider now uses native repository extraction;
all 105 raw tar payloads and both assembled SDK archives remain byte-identical.
See the [analysis-test evidence](JOURNAL.md#phase-920-interface-analysis) and
[payload-equivalence experiment](JOURNAL.md#phase-920-native-deb-payloads).
#### Phase 9.20.1: Build-support conventions (complete, 2026-11-30)

Audit standard-rule reuse, declared tools/execution platforms, runtime closure,
and module ownership. Preserve the executable-template and SDK system-header
helpers where standard alternatives change behavior. Acados action inspection
confirms its declared execution tools and GNU libraries. All 443 root local
override pairs and third-party discovery exclusions pass structural inspection.
Fix runtime-provider composition to preserve inherited aliases and reject
conflicting mappings. The complete six-runner runtime suite passes.
See the [audit decisions and regression evidence](JOURNAL.md#phase-9201-runtime-aliases).

Retire dependency patches when a published release provides the same behavior
and passes the affected gates. The rules_python bootstrap quoting correction
is supplied by 2.5.1. The two local Autoware modules now request a published
rules_python minimum, allowing removal of the override and workaround package.
The complete 19-runner consumer gate passes locally, reported 2026-12-01.
LLVM qualification remains separate from this upgrade.
See the [upstream release experiment](JOURNAL.md#rules-python-251).

#### Phase 9.20.2: Package-contract inventory and evidence reconciliation (complete with BEVFormer deferred)

Review the full 244-package inventory against declarations, public build/runtime
roles, original tests, resources, supported configurations, and journal evidence.
Keep the deferred BEVFormer model prerequisite visible. Declaration presence
remains 243/244 and does not close the acceptance audit. Prepare related gaps in
batches and keep fixes and their verification per module. Reuse unchanged
passing results; run only affected gates.

The initial query loads all 243 declared modules and accounts for root-owned
tests before identifying review candidates. Prioritize the remaining CUDA
occupancy-grid/fusion surface, then optional examples and backend profiles.
Keep comment-disabled tests distinct from active-suite gaps. See the
[inventory findings and open scopes](UNIVERSE_COVERAGE.md#phase-9202-inventory).
The [CUDA occupancy-grid module task](JOURNAL.md#phase-9202-occupancy-cuda)
passes its complete original/added CPU and GPU suites, including Agnocast
transport and CPU launch checks with CUDA devices hidden.
The optional Diffusion backend task also passes enabled and default-off gates.
Select same-release ONNX Runtime 1.32.0 headers/providers with cuDNN 9.21.0.82
to match the existing CUDA 13.2.2/TensorRT 10.16.1.11/GNU profile; no toolkit
upgrade is required. Actual provider execution, all model stages, planner behavior
and installed external-container loading are qualified separately from accuracy.
See [SDK rationale](JOURNAL.md#phase-9202-onnxruntime-sdk) and
[backend evidence](JOURNAL.md#phase-9202-diffusion-ort).
The classifier now qualifies CPU HSV, default headless GPU and opt-in Qt/X11
window profiles, including the independently corrected RGB contract. See
[profile evidence](JOURNAL.md#phase-9202-classifier-profiles).
The [244-row contract matrix](UNIVERSE_AUDIT.md) now records 243 accepted
selected-profile module gates and the deferred BEVFormer prerequisite. All 173
historical module gates have matching GNU evidence with their required enabled
peers. The installed YOLOX command/window and both shape command profiles also
pass; see [command evidence](JOURNAL.md#phase-9202-yolox-commands) and
[shape profiles](JOURNAL.md#phase-9202-shape-native-commands).
The shared main now respects constructor-triggered shutdown. Its complete
wrapper and lifecycle gates pass, followed by all 75 affected Universe consumer
gates; see [source correction](JOURNAL.md#phase-9202-constructor-shutdown) and
[evidence reconciliation](JOURNAL.md#phase-9202-gnu-module-refresh).

Phase 9.15 and Phase 9.20 close with 243 accepted selected-profile module gates
and one explicitly deferred package. BEVFormer's gate remains incomplete; retain
its source and model/export prerequisites for a separate future task. The
[scope decision](JOURNAL.md#bevformer-scope-deferral) does not waive any required
test for the accepted packages. Do not substitute synthetic model execution or
declaration presence for the deferred gate. Accuracy, other platforms and
unselected debug/training profiles retain the matrix limitations. Full modular product/release acceptance
remains Phase 9.21; module results do not imply that product gate has passed.

### Per-group adoption and acceptance

Before implementing each module, inventory its CMake targets, original test
files/drivers/data, optional compile branches, parameter schemas, executables,
components, plugins, Python entrypoints and indexed resources. Identify required
backend/platform/model configurations and real runtime prerequisites. Later
ledger entries are planning scopes, not frozen test counts or supported-profile
claims. Preserve source and original tests under the working rules; added peers,
adapters and fixtures belong in bazel/. Introduce dependencies/compatibility fixes
only after the current target demonstrates their need, preferring local snapshots.

Use `python3 bazel/tests/universe_coverage/inventory.py <package> ...` to list
manifest dependencies, source/test files, resource directories and CMake test
declarations. Omit package names to inventory the whole snapshot for 9.20. This
read-only report supports manual contract review; it does not evaluate CMake
conditions, prove Bazel source coverage or replace behavioral evidence.

Build the affected libraries/executables/indexes and pass the complete existing
suite plus relevant behavior checks in every required configuration. Packages
without original functional tests need meaningful public-API/ROS behavior gates.
Resource-only/header-only packages are checked against their actual contract and
compiled/runnable consumers. Missing models/services/devices or dependency-related
skips leave a gate incomplete; do not rename a smaller passing slice as full
package integration. Record exact results and remaining limitations per module.

Use Cyclone DDS for routine checks; select Agnocast configurations according to
the actual module/test contract and communication changes. Preserve unconditional
wrapper support and validate newly required enabled-path behavior when that path
enters a product. Reserve broader communication matrices for explicitly scoped
milestones. Propose a Tier-2 Fast DDS milestone after primary gates pass, and
obtain fresh approval before any Fast DDS build/test/check. GPU consumers need
real required GPU checks; CPU-only compilation is not their completion gate.

Reuse the existing pinned SDK/toolchain/runtime providers where applicable.
Bring new SDK/tool/Python inputs into controlled Bazel providers when exposed;
apt/pip/rosdep/Ansible installation is not a target dependency strategy. Models
follow the existing per-repository subtree/LFS/index/colcon convention and
launch-selected flat diffusion layout. Declare required images, bags, maps,
calibration and external services. A mock/replay is useful evidence but does not
replace an original required real-service/device test or qualify vehicle accuracy.

Concrete precision/calibration/optimization/model choices remain product-owned.
The first actual model consumer needing an engine in its launch closure triggers
one explicit product preparation profile, possibly in 9.5 or a later GPU group.
Keep the qualified engine APIs until a replacement passes its full consumer
gate; defer generic profile rules and GPU build actions until needed. Keep source-owned resources with src/,
deployment-selectable resources under assets/ and product composition under bazel/.

### Phase 9 completion gate

Close 9.20 only when every non-deferred ledger package has a documented
build/resource role, its supported public targets/entrypoints/plugins/interfaces are represented and
its complete required test/configuration evidence is accounted for. Audit baseline
modules as well as new ones; reuse unchanged passing results and run only gates
affected by uncovered gaps or changed closures. Correct platform constraints and
Bazel declarations alone do not substitute for required runtime evidence. Track
external prerequisites as incomplete rather than silently narrowing acceptance.
The explicit BEVFormer deferral is the sole current package exception; keep it
visible in the census and audit matrix without claiming 244/244 integration.

In 9.21, compose affected representative sensing-to-perception, localization,
planning/control and system flows with explicit models/maps/parameters; check
plugin coexistence, data/control delivery, state/recovery and ordered shutdown.
Check the changed native distribution/debug environment and affected simulator/
OCI/OSTree outputs only when their closures actually change, with --config=expensive
for the costly gates. Do not run the full simulator/export suite after each group.
This remains functional software integration; production accuracy, timing and
physical-vehicle qualification require their own evidence. Publish the exact
platform/backend/model profile matrix and unresolved scope before claiming full
Universe support. Phase 8 retains its separate JetPack compatibility definition.

### Phase 9.21: Full modular runtime acceptance (complete for selected profiles)

Keep ML models in the Bazel graph and software release. Separate only selected
deployment `_asset` packages and configuration, preserving repository-owned
indexes and source-owned resources. Require writable persistent asset state,
baseline differences and explicit activation without silently resetting edited
calibration. Prove two asset selections with one software digest and preserve
edits across restart, same-baseline software updates and rollback.

The [parked deployment-resource-state experiment](JOURNAL.md#parked-deployment-resource-state)
provides a validated local deployer and native/OCI/application-only OSTree
examples. Its implementation is not merged into bazel. Select it for later
product acceptance separately from the modular replay/closed-loop gate below.
Preserve direct executable software trees in OCI/OSTree and copy only asset
state at deployment. Do not nest software archives for runtime installation.
The parked PoC has one software-owned run entrypoint, a fixed injected baseline,
one persistent dirty working set and a generated-output directory. It has no
launch profile or vehicle-assignment field. Restarts/software updates keep that
baseline and working set; new resource deployment/migration is deferred.
Centralized engine-output build actions remain deferred; target-device
preparation retains its existing role. External model injection and its cache
contract remain a separate possible future task.

Goal: a Bazel-built modular Autoware product consumes sensor inputs and drives a
simulated vehicle through sensing, localization, perception, planning, control
and system diagnostics. Keep the product/profile contract independent of the
simulator backend; a single drive does not cover every alternative Universe
package or establish vehicle qualification.

Phase 9.21.2 imports
[autoware_carla_interface_v2](https://github.com/autowarefoundation/autoware_carla_interface_v2/tree/f5fc3e6b02dbab0cb9e253e4b3ca3e8ed04724c8)
as a squashed subtree under src/universe/autoware_carla_interface_v2.
Its CARLA 1.0 native ROS 2 design needs a separate typesafe_carla client provider.
Preserve the existing CARLA 0.9.15 provider and Universe interface in the census.
The imported source is unchanged. The client gate, all nine simulator-free
original test files and package runtime checks pass under GNU/Cyclone.
The five live-server cases pass with the selected native Cyclone profile.
The bounded LiDAR-only closed-loop product passes; fault and load gates remain.

Complete the CARLA work in this order:

1. Qualify typesafe-carla 0.8.15 with its matching 0.19.3 toolchain/runtime,
   package resources, four console scripts and all original tests. Nine original
   test files need no server; the tenth contains four live-server checks.
   Supply pyproj and hilspy so optional-dependency guards cannot hide tests.
   Reject skipped checks and disable compilation on Python import.
2. Use an operator-provided CARLA 1.0 installation outside the checkout and
   product dependency closure. Record its archive checksum or OCI digest and
   startup settings. Select Cyclone DDS explicitly. Run the live-server suite
   against a dedicated instance and qualify actual message schemas,
   QoS, clock, LiDAR/IMU/vehicle feedback and control delivery against Lyrical.
   The identified fixed native server and indexed Town10HD resources are available.
   An offline native-client import is not this compatibility gate.
3. Compose the modular product with the matched sensor kit and map asset.
   Keep one world-tick owner. Initialize localization once; require computed
   NDT/EKF and object detections, autonomous motion, obstacle stop and arrival.
   Do not use continuously supplied simulator poses or object truth.
   Keep evaluator truth outside the product's input topics.

The external-fixture driver and interface pass their GNU/Cyclone gate with
sixteen fixture checks, 69 original offline cases, three runtime checks,
three resource checks and five live cases. typesafe-carla's release and
development backends each pass their four-case gate. Root selects client
1.0-f522b4626 and server 1.0-d795c0dc1 from explicitly identified artifacts.
See the [fixed fixture result](JOURNAL.md#phase-9212-carla-fixed-fixture).
Keep that server outside the Autoware product graph.

The indexed Town10HD asset and AWSIM description/launch resources pass lookup,
PCD and generated-transform checks. The map's colcon symlink-install also passes.
The root sensor profile accounts for the VLP-16 scan-frame offset and selects
clockwise [0, 360) degree azimuth. Release 1.0 lacks those attributes and produces
clouds that Autoware's ring filter discards. The fixed server's native gate now
checks angle semantics as well as delivery and control QoS.

//bazel/runtime:modular_carla builds with the replay implementation set, CARLA
map and AWSIM kit. Computed NDT/EKF, routing, perception, trajectory generation
and autonomous engagement pass. Product-owned diagnostic cadence avoids the
one-second publication/timeout race. The bounded straight-road product gate
passes physical obstacle stopping, continuation and arrival with a 1.354 m
physical goal error and zero final speed. See the
[product result](JOURNAL.md#phase-9212-carla-product).
The optional newer driving-mode graph warning remains outside this selected
operation-mode API profile. Keep the simulator client/spawner in the fixture.

The existing scenario runner's command launcher can start a built product as a
process group and invoke its AD API bridge. Prefer that integration point to a
Docker/colcon installer. The inspected runner also depends on Codon checking,
map bindings and a larger Python application. Qualify a pinned runner closure
after the server/interface gate; do not add a replacement scenario framework
or auto-download a nightly. Its external traffic-light input cannot qualify
camera recognition. HILS, physical CAN devices and additional sensor profiles
remain separate from this native ROS 2 closed-loop profile.

| Step | Acceptance scope |
| --- | --- |
| 9.21.1 | Complete for the selected LiDAR-only profile, 2026-12-01: pinned raw-sensor replay through sensing, NDT/EKF, clustering/tracking/prediction, route planning, controllers and diagnostics. Camera/traffic-light and radar input profiles remain unqualified. |
| 9.21.2 | Complete for the selected LiDAR-only straight-road profile, 2026-12-02: computed localization/perception, routing, engagement, physical obstacle stop, continuation and arrival. No continuous pose or object-truth substitution. Arbitrary junctions and camera/radar remain unqualified. |
| 9.21.3 | Complete for selected LiDAR/NDT faults, 2026-12-03: missing/frozen sensor data and process termination produce diagnostic failure, rejected engagement, braking and physical stops. Fresh-input recovery and product restart restore driving; owned processes and actors are cleaned up. Other fault classes remain unqualified. |
| 9.21.4 | Complete for the selected LiDAR/CPU profile, 2026-12-04: all five fresh 1.0x trials pass after bounding observer work, with complete observed raw/NDT coverage and clean shutdown. Keep the 300 ms budget and all rate/coverage gates. Complete functional replay gates also pass. See the [load result](JOURNAL.md#phase-9214-replay-load). |

For 9.21.4, qualify the existing O1/GNU/Cyclone LiDAR/CPU replay product at
1.0x recorded time. Keep CARLA stopped. Select load_profile.json before
acceptance: discard eight sensor seconds of warm-up and the final second, require
95% observed raw delivery and 90% NDT/input stamp coverage, and apply declared
per-stream rates, gaps and p95/p99 age budgets. Use a 300 ms concatenated-cloud
p95 total-age budget for the existing kit's acquisition/synchronization semantics.
Require playback pace within
5%, bounded backlog drain, product PSS below 8 GiB, mean CPU below 16 logical
cores and p95 below 24 on the stated 32-thread host. Bound observer CPU below
half a logical core. Use unreported profiling/measurement probes, then five
fresh sequential trials. Keep all functional replay checks and clean shutdown.
The accepted replay profile uses passive OpenMP waiting, a fallback thread
count of one (explicit NDT registration count remains four) and an explicit
8 MiB Cyclone receive-buffer request. That OS socket request is a runtime
prerequisite; launchers do not modify host sysctls. These settings do not by
themselves establish that the load budgets pass.
The pinned ROS launch correction starts each shutdown grace period after
queued interrupt delivery. It preserves the existing timeout values and direct
signal API. An isolated original-test loop fixture supports Python 3.14.
See the [dependency diagnosis](JOURNAL.md#phase-9214-launch-shutdown).
Record hardware, input identity, process counters and GPU telemetry. This CPU
profile contains no neural/GPU workload; global GPU use is context, not product
GPU throughput. Output age is clock-relative freshness, not a causal
sensor-to-actuator latency measurement. Report observed loss/coverage without
claiming attribution of every internal DDS drop. Do not lower these budgets
merely to accept a failing run. Other profiles and production optimization
comparisons require separate measurements.

The 2026-12-04 diagnostic comparison reproduces low observed NDT coverage even
without PSS reads; PSS sampling is not a necessary cause. Follow-up profiles
identify repeated handling of unused default subscription QoS event waitables.
The load peer omits those callbacks while preserving explicit QoS, typed checks
and required delivery. All five fresh unprofiled, full-sampling trials pass:
observer CPU ranges from 0.263 to 0.267 cores with complete observed NDT coverage.
The complete existing sensing, perception and modular replay gates also pass.
Keep profiling results separate from acceptance; earlier NDT rejections and
failed cohorts remain in the journal. This closes Phase 9.21 for its selected
replay, bounded closed-loop and fault profiles, not camera/radar/neural capacity,
other platforms or production real-time safety.

For 9.21.3, retain the bounded 9.21.2 product and external fixture. The selected
missing/frozen-stamp LiDAR and NDT termination gates pass with Cyclone DDS.
Input recovery holds STOP until explicit engagement and renewed physical motion.
Process recovery uses complete product restart, fresh initialization and routing;
automatic node respawning is not selected. Require owned-process cleanup before
restart and live-actor cleanup afterward. Keep the bounded 45 s response waits
at 0.2x simulation speed separate from real-time safety-performance requirements.
Reuse unchanged module evidence. See the [failure and recovery result](JOURNAL.md#phase-9213-carla-failures).
Physical actuator faults and other sensor failures remain outside this gate.

Phase 9.21.1's selected profile passes the complete official recording at the
tutorial's 0.2x rate, preserving its recorded clock and matched 54SUE map. The
sample kit processes real VLP16/VLS128 packets, IMU and vehicle feedback. NDT/EKF,
ground removal, occupancy, clustering, tracking/prediction, route planning and
controllers produce actual outputs through the final seconds. All processes
shut down cleanly. Root owns the explicit product closure; source launch packages
expose their configurable resources. A single GNSS/heading seed uses the matched
lanelet road elevation; no continuous localization or object truth is injected.
The full gate also runs from Bazel-built runfiles without a running build server.
See the [product experiment](JOURNAL.md#phase-9211-modular-replay) and
[developer procedure](development/simulation.md#composed-lidar-replay).

This recording contains no camera/radar/TF or computed Autoware outputs. Neural
inference and traffic-light recognition are not selected. Recorded steer-only
control feedback remains unchanged; open-loop commands do not establish autonomy,
actuation, arrival, physical accuracy or real-time capacity. Those limitations
remain explicit for the closed-loop, failure and load gates that follow.

Replay separates Autoware load from simulator rendering competition; synchronous
simulation can slow its clock and hide a real-time throughput shortfall. Record
wall-time versus simulation-time progress. Use rendered offscreen cameras for
camera coverage; renderer-less runs do not qualify it. External simulator traffic
signals cannot qualify camera recognition. Pin maps, sensor calibration, model
profiles and scenarios with each result. Evaluate the existing
[CARLA scenario runner](https://github.com/autowarefoundation/autoware_carla_scenario)
and its command launcher before writing a new framework; use controlled inputs
and our built runtime rather than automatic dependency installation or nightlies.
All required original adapter tests and real-server checks remain part of its
module gate. These are opt-in costly gates under --config=expensive; defer exact
scenario counts, thresholds and compatibility fixes until implementation.

### Phase 9.22: Universe product distribution and reproducibility (complete, 2026-12-06)

Deliver the selected 9.21 LiDAR/CPU product through the native, OCI and
application-only OSTree conventions established in Phase 7. Package its complete
runtime closure, not every mutually exclusive Universe implementation. Keep the
recording and verification peers separate from the software distribution, and
keep CARLA outside the product. Retain one software-owned entrypoint and indexed
map/configuration resources. ML models remain software inputs where selected;
runtime-generated engines, logs and bags remain writable outputs.
CPU detection algorithms do not make this product CUDA-free: the selected
pointcloud occupancy-grid node requires an NVIDIA GPU/driver. Native/OSTree
execution uses host device access; OCI execution supplies it through NVIDIA CDI.

| Step | Acceptance scope |
| --- | --- |
| 9.22.1 | Complete for the selected LiDAR/CPU product, 2026-12-04: relocated full replay with 68 clean processes, native/debug distributions, all 492 interface imports and live CLI checks. Existing simulator debug and launcher regressions also pass. See the [native result](JOURNAL.md#phase-9221-universe-distribution). |
| 9.22.2 | Complete for the selected product, 2026-12-04: native/image payload identity, non-root isolated OCI replay with NVIDIA CDI, normal entrypoint SIGINT shutdown, OSTree integrity/provenance and A/B/rollback-A replay. Core helper and modular debug regressions also pass. See the [assembly result](JOURNAL.md#phase-9222-universe-distribution). |
| 9.22.3 | Complete for the selected product, 2026-12-06: after the pinned NVCC producer correction, native archives, OCI descriptor graphs/exports and OSTree archives/commits/checkouts match exactly across the host and container build histories. Each builder recompiles the five CUDA sources and device link using only its own prior outputs; both new native replays pass with 68 clean processes each. See the [complete comparison](JOURNAL.md#phase-9223-build-reproducibility) and [version-bound workaround](JOURNAL.md#phase-9223-nvcc-correction). |

For 9.22.3, record the actual builder image digest from images/dev.Dockerfile,
Bazel/toolchain identities, source/model/asset pins and effective flags. The
Dockerfile's apt bootstrap is not fully pinned; an observed image digest freezes
that builder instance. Exclude user.bazelrc and apply the same explicit resource
limits. Use different checkout paths and independent action caches; sharing
checksum-verified dependency downloads is permitted, sharing compiled outputs
is not. Retain execution evidence that the independent actions actually ran.
A matching remote-cache download is not an independent rebuild.

Compare every payload path, file hash, mode and symlink destination. Compare
native archive bytes as well as their unpacked contents. For OCI, compare image
manifest/config/layer digests rather than relying on the export tar's ordering.
For OSTree, compare commits and checked-out contents as well as transport
archives. Fix demonstrated nondeterminism in its producer; do not normalize
away meaningful differences after the build. Host–host and container–container
repeats can distinguish nondeterminism from environment effects when needed.

Report only byte identity for the tested product/configuration and recorded
environments. A container shares its host kernel and does not prove portability
to every host or architecture. Runtime-generated files are outside the software
identity comparison. Production OTA, external asset deployment, neural/GPU
throughput, Fast DDS and ARM64 remain separate gates. Costly checks are opt-in
through --config=expensive; reuse unchanged product behavior evidence while
iterating, but require actual packaged execution for this phase's acceptance.

## Phase 8 — JetPack 7.2.1 software compatibility (in progress)

Cross-build selected AArch64 targets on the Linux x86_64 builder, retaining
component module boundaries. Qualify binary architecture, link/resource closure
and CPU behavior through emulation. Physical Thor execution, GPU behavior,
drivers, kernel-coupled Agnocast execution, performance and real-time behavior
remain unverified; they are not completion requirements for this software gate.
Keep the existing x86 profile available throughout.

| Subphase | Scope and exit gate | Status |
| --- | --- | --- |
| 8.1 | Define execution/target/runtime contracts, analyze explicit platforms and inventory architecture-bound inputs with their owning follow-up. | Complete, 2026-12-07; [audit evidence](JOURNAL.md#phase-81-target-contract). No application cross-build is qualified yet. |
| 8.2 | Qualify the existing LLVM cross toolchain, target C/C++ runtime and a pinned QEMU user-mode runner. Cross-build the existing generic runtime probes and ROS talker/listener; inspect ELF and action inputs, then pass filesystem/exception/shared-library and Cyclone DDS message exchange checks under emulation. | Complete, 2026-12-07: both ARM runtime variants, the native tool prerequisite, fresh Cyclone DDS exchange/shutdown and all six native generic-runtime runners pass. [ROS/action evidence](JOURNAL.md#phase-82-ros-bootstrap). |
| 8.3 | Expand through CPU dependencies to core_headless, including its graphics dispatch payload and ARM Python/index closure. Cross-build the selected core package suites and run all applicable CPU checks, including the existing headless-core behavior/shutdown gate in an environment that supports its complete subprocess tree. | In progress: [upstream QEMU composition](JOURNAL.md#phase-83-upstream-qemu), [ARM headless graphics](JOURNAL.md#phase-83-arm-graphics), [both target CPU companions](JOURNAL.md#phase-83-x86-qemu), [process-tree runner](JOURNAL.md#phase-83-arm-vm), [allocator layout probes](JOURNAL.md#phase-83-foonathan-layout) and [Foxglove target inputs](JOURNAL.md#phase-83-foxglove-target) pass their gates. Closed with recorded environment limitations, 2026-12-08: ARM core/product builds and 197 CPU runners pass. Nine original timing-sensitive runners remain unqualified on this x86/QEMU device; retain their failures and native deadlines. See the [accepted scope](JOURNAL.md#phase-83-emulation-limit-disposition). |
| 8.4 | Qualify CUDA cross compilation/device link for sm_110 and JetPack-compatible TensorRT inputs. Start with the existing generic RDC fixture, TensorRT common/plugins and occupancy grid; expand through the selected modular_replay product closure. Verify ARM host objects/DSOs, GPU code and complete link/resource closure. | Complete for the selected software profile, 2026-12-09: all four component/product gates pass. ARM GPU and full replay execution remain unverified. |
| 8.5 | Assemble AArch64 native, OCI and application-only OSTree products for the selected core and modular replay closures. Verify architecture/payload parity, OCI platform/base and OSTree checkout identity. Execute the CPU core product and its behavior/shutdown checks under emulation; compile/assembly evidence alone covers the GPU-requiring replay product. | Artifact gates pass, 2026-12-10: [all six ARM products](JOURNAL.md#phase-85-arm-packaging) build; OCI payloads and both OSTree checkouts per product match their native archives, including corrected core permissions. Packaged CPU execution attempted: both original behavior/shutdown cases fail under QEMU's startup/shutdown delays. Runtime qualification remains incomplete; repeat unchanged on a sufficiently fast ARM environment. Carry forward 8.3's accepted emulation limits. No bootable Thor OS image or production OTA claim. |

The 35-runner CPU foundation group now has complete passing evidence across
the recorded runs, including the [object-recognition graphics closure](JOURNAL.md#phase-83-guest-graphics),
[guest runtime composition](JOURNAL.md#phase-83-guest-runtimes) and
[trajectory fixture correction](JOURNAL.md#phase-83-unique-nearest-fixture).
The [15 Agnocast CPU runners](JOURNAL.md#phase-83-configurator-platforms) also
pass, including the configurator's Rust transport. The original
[map-loader](JOURNAL.md#phase-83-map-fixtures-restored) and
[visualizer](JOURNAL.md#phase-83-visualizer-fixture-restored) launch fixtures are
restored; their three ARM runners remain unqualified. The [core-context](JOURNAL.md#phase-83-context-readiness),
[planner](JOURNAL.md#phase-83-motion-planner-budgets),
[ADAPI](JOURNAL.md#phase-83-adapi-timeouts-restored) and
[headless-product](JOURNAL.md#phase-83-core-behavior) results used temporary
scaled budgets. Their five ARM runners remain unqualified with the restored
ordinary deadlines; the earlier runs remain historical behavior evidence.
Map/localization therefore retains 63 of 68 current passing runners,
planning/API 37 of 39, and composition 19 of 21. Sensing/perception/control
passes all 28. The [linspace endpoint correction](JOURNAL.md#phase-83-linspace-endpoint)
passes the complete native, native-FMA and ARM math suites; the
[QuickHull progress correction](JOURNAL.md#phase-83-quickhull-progress) passes
all 80 active original geometry cases on native and ARM, retaining the same
two pre-existing disabled cases. The stopwatch failures remain unqualified
timing checks, with original tests unchanged.
A [fresh run of all nine restored-deadline runners](JOURNAL.md#phase-83-original-deadline-check)
fails on the recorded startup/elapsed-time checks, with no compilation errors
or fixture changes. [Accept the current device's emulation timing limitation](JOURNAL.md#phase-83-emulation-limit-disposition):
close 8.3 with 197 of 206 CPU runners qualified and these nine explicitly
deferred. Their failed results remain failures; no source deadline changes,
passing skips or full ARM module-qualification claim follow. Resume them in a
suitable ARM execution environment. Carry this limit into product packaging,
while proceeding with GPU cross compilation. Reuse unchanged plotting/product
evidence where implementation and configuration are unchanged.


Before each package group, enumerate its full existing suite and the applicable
CPU, cross-compile and hardware-only cases. Preserve hardware-only cases as
unverified evidence; do not turn them into passing skips or claim that an ARM
build proves the module's hardware behavior. Reuse existing targets and suites;
do not create aggregate targets merely to batch work. Fast DDS still requires
fresh explicit approval. BEVFormer retains its existing deferral.


### Phase 8.4 — GPU cross-build sequence

Keep the CPU target, GPU architecture and execution tools independent. Each
provider/component retains its own complete build gate and separate commit.

| Subphase | Scope and exit gate | Status |
| --- | --- | --- |
| 8.4.1 | Qualify pinned CUDA 13.2.2 target SDK selection and x86 execution tools. Cross-build the existing Eigen and two-source RDC fixtures for AArch64/sm_110; inspect host ELF, embedded GPU code and device-link actions, and retain native GPU regression coverage. | Complete, 2026-12-08: both cross fixtures link; ARM relocation controls and all three native GPU cases pass. [Evidence](JOURNAL.md#phase-841-cuda-cross). No ARM GPU execution claim. |
| 8.4.2 | Select exact JetPack-compatible ARM TensorRT inputs, qualify provider/API/link closure and build complete TensorRT common/plugins surfaces. Keep native SDK/runtime selection working. | Complete, 2026-12-08: [SDK/common/plugin evidence](JOURNAL.md#phase-842-tensorrt-provider) and [sparse prerequisite](JOURNAL.md#phase-842-spconv-cross). All 17 cross targets build; seven native runners cover 47 distinct active cases. ARM GPU execution remains unverified. |
| 8.4.3 | Cross-build the complete occupancy-grid module, including CUDA kernels and fusion executables/tests; inspect ARM/GPU outputs and dependencies. | Complete, 2026-12-09: all 14 cross targets build; module outputs and 735 runtime ELF files are AArch64, with sm_110 device code. All eight native runners pass 17 cases. [Evidence](JOURNAL.md#phase-843-occupancy-cross). ARM GPU execution remains unverified. |
| 8.4.4 | Expand through the selected modular_replay closure, resolving only exposed architecture-specific dependencies and recording any unavailable provider precisely. | Complete, 2026-12-09: product builds; all 1,188 runtime ELF files are AArch64, with 291 indexed packages and 76 component-index markers. The [AD API gate](JOURNAL.md#phase-844-adapi-python) and [GNU provider/product gate](JOURNAL.md#phase-844-python-unwinder) pass: 25 native cases plus both ARM QEMU probes. Full ARM replay/GPU execution remains unverified. |


### Dependency portability cleanup (complete, 2026-12-08)

The [initial audit](JOURNAL.md#third-party-portability-audit) distinguishes
necessary patches from avoidable local APIs. The
[completed review](JOURNAL.md#dependency-portability-cleanup) records the accepted
changes and retained providers; follow the
[dependency maintenance convention](development/build-rules.md#build-support-languages).

- [x] Review executable/test APIs. Remove the sole-use C++ plotting provider;
  retain the generic GNU Python, TensorRT/ONNX Runtime and Linux-tool adapters
  for their demonstrated initialization, dlopen and direct/indexed invocation
  requirements. No additional custom rule family is introduced.
- [x] Adopt onnxruntime_prebuilt 0.2.0 using the exact current 1.32.0
  archive/checksum; preserve the complete provider and Diffusion Planner gate.
  See [maintained acquisition qualification](JOURNAL.md#onnxruntime-maintained-acquisition).
- [x] Evaluate BCR tensorrt_headers separately from proprietary runtime inputs.
  Retain the qualified SDK's matching headers; the registry candidate selects
  a different header revision and supplies no proprietary runtime. TensorRT RTX
  and the library-only BCR systemd overlay do not replace the selected payloads.
- [x] Retain the 26 compatibility patches: no replacement has been qualified
  to retire their behavior. Keep missing-provider definitions small and suitable
  for upstream porting.

Changed provider/consumer boundaries have their complete acceptance evidence;
unchanged adapters reuse their recorded passing configurations. The final review
is documentation-only. Phase 8.3's accepted emulation timing limitations remain
recorded above; proceed to the Phase 8.4 GPU cross-build closure.

The optional goal-planner C++ plotting examples are now deliberately excluded
from integration coverage, and their third-party provider is removed; see the
[scope decision](#future-python-goal-planner-visualizations). The three ARM core
plotting suites pass
their [complete module gates](JOURNAL.md#phase-83-plotting-runtime); other core
CPU suites remain separate acceptance work.

Defer the strategy for Python-bundled native binaries. Prioritize broader build
coverage and gradually reduce reliance on prebuilt pip/pip_ros inputs through
source-built providers where practical, while preserving public imports, APIs
and Bazel targets. Retain the qualified SciPy, imageio, transforms3d and Hilspy
providers; changing their acquisition helper alone is not a coverage improvement.
CARLA consumes Hilspy's interface independently of whether its implementation
comes from a wheel or a source build. A future provider change must qualify its
native dependencies and complete affected consumer suite. See the
[decision](JOURNAL.md#python-provider-coverage-direction).

<a id="phase-81-target-contract"></a>

### Phase 8.1: target contract and dependency audit (complete)

The [archived JetPack 7.2.1 release](https://developer.nvidia.com/embedded/jetpack/downloads/archive-7.2.1)
confirms Jetson Linux 39.2.1, Ubuntu 24.04, CUDA 13.2.2, TensorRT 10.16.2
and cuDNN 9.20.0 (checked 2026-12-07). Keep this baseline: the moving downloads
page now describes 7.2.2 with TensorRT 11.4.1. Release metadata is not an SDK
artifact pin; select exact archives and verify their checksums in the owning
dependency task. The existing x86 TensorRT 10.16.1 and cuDNN 9.21 inputs are not
evidence of compatibility with this target SDK.

| Role | Contract |
| --- | --- |
| Builder and execution tools | Linux x86_64; pinned Bazel 9.3.2 and Clang 21.1.8. ROS/acados generators, compiler, archivers and image/OSTree assembly tools execute here. No target driver or target kernel module is needed to compile. |
| CPU target | Linux little-endian AArch64 ELF, LP64 GNU ABI, initially generic CPU code without builder-native instruction tuning. Explicit //bazel/platforms:linux_aarch64; it does not inherit @platforms//host. |
| Compiler runtime inputs | Retain the existing GNU glibc 2.34 compile/link floor and libstdc++ 13.3.0 selection as the first cross-toolchain hypothesis. Source-built target runtimes must be ARM; execution runtimes must remain x86. Qualify the existing GNU patches on ARM before accepting them there. |
| Application runtime | Ubuntu 24.04 AArch64 userspace, including its real loader/glibc. The compiler's older ABI floor does not lower imported SDK/wheel requirements. Inspect PT_INTERP, symbol versions, DT_NEEDED, dlopen resources and Python SOABI throughout the product. |
| GPU target | Thor compute capability 11.0, hence planned sm_110, independently of AArch64 CPU selection. Use x86 execution tools with ARM target CUDA libraries; do not substitute an ARM nvcc executable for a cross compiler. NVIDIA's [compute-capability table](https://developer.nvidia.com/cuda/gpus) confirms the device family. |
| Behavior runner | Start with an explicitly invoked, checksum-pinned x86 QEMU AArch64 user emulator and matching target loader/sysroot. For launcher subprocesses/services use a qualified ARM VM or explicitly provisioned binfmt environment. Do not silently install a host-wide handler. |

The existing //bazel/platforms:linux remains the unchanged native default.
The new //bazel/platforms:linux_x86_64 states the initial execution constraints
explicitly. Platform declarations alone do not select every binary SDK, enable
emulation or qualify a build. Phase 8.1 added no build config; the
[8.2 bootstrap](#phase-82-cross-bootstrap) introduced a CPU cross profile.
The current --config=linux-aarch64 and separate --config=qemu keep
CPU selection and test execution explicit; see the
[cross-test guide](../../bazel/tests/cross/README.md).
Keep CPU platform selection, GPU architecture and emulator execution distinct.

Audit of the current tracked inputs and already materialized pinned registry
definitions, 2026-12-07. These are observed restrictions and follow-up gates,
not claims that missing ARM inputs have been acquired or compiled:

| Owner / inspected inputs | Finding and next experiment |
| --- | --- |
| LLVM 0.8.25.rcr.0; root MODULE.bazel, toolchain/declare_toolchains.bzl and platforms/common.bzl | Already declares linux_x86_64_to_linux_aarch64; query confirms the x86 execution/ARM target constraints. ARM GNU loader/runtime rules exist. Root requests only X86 in llvm.configure; inspect actual compiler backend/action selection and request AArch64 if needed for source-built LLVM tools. Start here in 8.2, without replacing the toolchain. |
| RCR rosdistro Python MODULE and rosidl_generator_cpp aspects | pip_ros already declares linux_aarch64 alongside linux_x86_64; the C++ generator executable uses cfg="exec". Verify actual native wheel/interpreter and generated typesupport selection through the 8.2 ROS action graph, then Python imports in 8.3. Metadata support alone does not prove wheel availability. |
| Root python_libgcc_linux_x86_64; third_party/scipy, python_ml, hilspy | Custom numerical/native wheels and GNU unwinder payloads explicitly select x86_64/Conda linux-64. Provide ARM variants for selected target consumers, keep x86 variants for execution consumers, and test native imports/exception paths. Pure Python and architecture-neutral model files can be reused. |
| third_party/graphics_runtime | amd64 Debian payloads and x86_64-linux-gnu paths also enter native_runtime for core_headless. Resolve ARM dispatch/dependency payloads in 8.3 even though this product is headless; removing RViz does not remove this dependency. |
| third_party/acados | CasADi wheel, renderer and private generator runtimes are x86 execution inputs; codegen.bzl already uses cfg="exec" and x86 execution constraints. Keep those inputs. BLASFEO uses TARGET_GENERIC; qualify generated C and source-built solver libraries on ARM when their consumers enter the closure. |
| src/core/agnocast heaphook and CIE thread-configurator modules | Cargo platform_triples list only x86_64-unknown-linux-gnu. Add the target triple and qualify Rust FFI/runtime compilation when core reaches them. ENABLE_AGNOCAST=0 changes runtime selection, not whether support is compiled. Kernel/device behavior remains separate. |
| third_party/cuda and .bazelrc | Redist includes only linux-x86_64 and the product globally selects sm_120. Inspect rules_cuda's cross-toolchain support before composing execution NVCC with ARM headers/libraries and sm_110 in 8.4. Requalify the internal NVCC RDC source-path option with the cross action graph. |
| third_party/tensorrt | Six amd64 10.16.1.11 packages, hardcoded x86 include/library paths and Conda unwinder. Acquire exact ARM 10.16.2-compatible inputs and parameterize the provider; do not just remove target_compatible_with. Test link/API/symbol closure in 8.4; no GPU inference claim. |
| third_party/spconv, onnxruntime | spconv/cumm packages are amd64; ONNX Runtime selects linux-x64 native binaries and x86 cuDNN 9.21. Identify ARM build/artifact and matching SDK options only for consumers selected into 8.4. These may require source builds or an explicit unresolved-profile limitation. |
| third_party/linux_tools; autoware_system_monitor | Utility payload paths and source monitor declarations are x86-specific; distinguish tools executed by build/verification from utilities shipped for target subprocesses. Select ARM utilities before qualifying these consumers; retain host hardware assumptions as separate test prerequisites. |
| third_party/carla and typesafe_carla | Current native client wheels/toolchain are x86-only. They do not enter the initial core/replay ARM product gate. Keep CARLA server external and its live gate x86-qualified; do not broaden Phase 8 to port the simulator. |
| bazel/deployments, third_party/s6, systemd, ostree | Base image pull and image targets select amd64. s6/systemd runtime payloads require ARM variants if selected; OSTree assembly executable may stay x86 in execution configuration. The assembled application tree and base must be ARM. Qualify default core/replay variants in 8.5; additional service variants remain separate. |
| Source-owned CPU declarations | NDT's -msse4.2 is already conditional on x86_64, rather than unconditional. Preserve that selection and test ARM math/behavior. Audit selected transitive registry source rules through configured actions; this inventory does not claim every package's architecture assumptions are solved. |

8.1 acceptance is metadata analysis and an actionable input inventory. It passes
with zero build actions and no downloaded SDKs or emulated application execution.
8.2 must first produce an ARM ELF and message exchange; 8.3–8.5 remain pending.

<a id="phase-82-cross-bootstrap"></a>

### Phase 8.2: CPU cross bootstrap (complete)

Retain LLVM 0.8.25.rcr.0/Clang 21.1.8 and the existing source-built GNU runtime
selection. The prebuilt execution compiler already emits AArch64; the C++
bootstrap needs no compiler upgrade or change to llvm.configure's source-built
backend selection. The named config selects the explicit ARM target and x86
execution platform. GPU architecture and SDK selection remain for 8.4.

The initial bootstrap selected Ubuntu QEMU 8.2.2 and arm64 libc6
2.39-0ubuntu8.12, both checksum-pinned. The current
[cross-test composition](../../bazel/tests/cross/README.md) replaces the local
emulator rules with BCR rules_qemu 0.4.0 and its static QEMU 11.0.0 provider,
while retaining the same independent ARM loader/libc fixture. It is not a
complete Jetson OS image or a replacement for compiler headers/link inputs.
It installs no host packages or binfmt handlers. Emulated processes share the
builder's kernel/network; preserve the historical bootstrap evidence in the journal.

Use standard shell tests with explicitly wrapped ARM ELF children and declared
target runtime files. Only the QEMU profile registers the test toolchain that
maps these native emulator harnesses to the x86 worker. Keep Bazel's ordinary
test-platform checks enabled outside this explicit profile. An ARM declaration
alone must not advertise that ARM binaries execute natively on an x86 worker.
An execution-tool fixture must also receive its runtime in the execution
configuration; genrule srcs do not provide that transition.

The ARM C++ static/dynamic dependency probes and native x86 tool prerequisite
pass their original assertions. ELF checks confirm their distinct architectures
and ARM interpreter; QEMU rejects an x86 executable as a negative control.
The ROS companion also passes five increasing samples through Cyclone DDS and
publisher SIGINT shutdown. Action records and ELF inspection confirm x86 Python
generation and ARM application compilation, with ARM shared libraries in the
executed test closure. Both emulated runners pass freshly with the final
launchers; all six native generic-runtime runners pass after the fixture
correction. See the [ROS bootstrap evidence](JOURNAL.md#phase-82-ros-bootstrap).

This completes 8.2 for the selected bootstrap targets, with no new compiler or
ROS source patch. Full core, ARM Python applications, GPU SDKs and deployable
products remain 8.3–8.5. No hardware-dependent test is counted as passing or
skipped acceptance. The next task is the CPU core dependency closure in 8.3.

## Later phases

Priority agreed 2026-11-21: the completed 7.2 distribution variants and 7.3
original planning-simulator workflow establish the selected autoware_universe
closure. Broaden Universe coverage in groups of related
packages with complete package suites and relevant behavior gates. Preserve
existing phase identifiers; refine broader coverage tasks when that closure is
known. Vehicle-specific provisioning and operating-domain redeployment remain
deferred until substantial Universe coverage is available; do not introduce
Ansible deployment roles, fleet tooling or a domain-switching framework now.
Retain the ownership distinction between software releases, model/map/parameter
resources, individual vehicle identity/calibration records and runtime state.
Any later redeployment milestone should prove A → B → A resource selection,
compatibility rejection and recovery while preserving vehicle records. This
does not expand Phase 7.2 beyond its agreed distribution/service demonstrations.

From phase 1 onward, runnable slices use Cyclone DDS by default. Propose Fast
DDS compatibility checks at major milestones after the Cyclone DDS exit
criteria pass; run them only after explicit user approval.

Potential topics such as OSQP compatibility, OpenMP, CMake parity,
runtime-image deduplication, and remote caching will be evaluated when a current
target requires them.

### Future Python goal-planner visualizations

Scope decision, 2026-12-08: deliberately exclude the optional C++
plot_map_case1 and plot_map_case2 examples from this Bazel integration's coverage.
Remove their build/index targets, standalone rendering companion and the sole-use
matplotlibcpp17 provider. They are not failing, skipped or unfinished acceptance
gates. Preserve upstream C++ examples and their default-OFF CMake BUILD_EXAMPLES
option in the source snapshot. The goal-planner library/plugin, original unit
suite and real plugin-loading companion remain in scope. Keep autoware_pyplot
for its independent trajectory/route-handler consumers.

- [ ] Design Python visualizations for the two example use cases, consuming
  planner-produced geometry or suitable fixtures without duplicating planner
  algorithms. Use Python Matplotlib directly, with standard Python dependencies
  and portable indexed resources; do not restore a C++ plotting-wrapper SDK.
- [ ] Define the new feature's headless command/rendering checks when implemented:
  meaningful candidate paths, actual nonblank figures, arguments/resource lookup
  and clean exit. This future feature is separate from current integration gates.

See the [removal evidence](JOURNAL.md#goal-plotting-coverage-exclusion).

### Deferred Bazel/Pixi comparison

Priority agreed 2026-11-22: complete the full autoware_universe Bazel integration
before starting a direct Pixi comparison. The selected planning-simulator
dependency closure alone does not satisfy this prerequisite. After Phase 7.3,
continue broader Universe adoption in related package groups; keep the comparison
outside current phase gates and preserve the existing phase identifiers.
Do not introduce Pixi manifests, recipes, packaging adapters or benchmarks now.

Once full Universe integration is complete, define an equivalent product and
test scope using the same source revisions, models/maps and behavior checks.
Record toolchain/dependency differences separately so they are not mistaken
for build-system effects. Compare:

- Fresh-machine setup, required host inputs and clean-build time.
- Small-edit rebuild/test time and reuse of cached outputs on another machine.
- Upstream-update effort and ongoing build-definition/package maintenance.
- Product/resource selection and native runtime dependency closure.
- Native deployment and OCI/application-only OSTree assembly, including the
  same isolation, startup/shutdown and applicable update/rollback checks.

Use [AWF's Pixi report](https://github.com/orgs/autowarefoundation/discussions/7050)
as a starting reference, alongside the documented
[ROS package backend](https://pixi.prefix.dev/latest/build/backends/pixi-build-ros/)
and [native packing tools](https://pixi.prefix.dev/latest/deployment/pixi_pack/).
Their documented capabilities are not evidence that an equivalent Autoware
deployment or performance comparison has passed. Decide from measured benefits
and maintenance cost; no comparative performance or total-cost advantage has
been established by this experiment.

## Runtime packaging and deployment requirements

Phase 7 establishes the runtime distribution gates below; incomplete experiments
do not establish deployment support. Production OTA remains deferred. Phase
7.2.4 demonstrates local OSTree application installation/update/rollback.

### Environment responsibilities

| Environment | Responsibility |
| --- | --- |
| Builder host | Kernel, hardware/device access and optional container engine. GPU/kernel-backed tests need their execution prerequisites here. |
| Build environment, native or containerized | Minimal audited bootstrap tools to start Bazel; target toolchains, generators, libraries and SDKs come from pinned Bazel inputs. |
| Runtime, native or containerized | Application bundle plus an explicit OS/ABI baseline, configuration, device access and required host services/drivers. No Bazel installation or source workspace is required on the deployed device. |

Prefer native builds and native execution. Keep build containers and runtime
containers independently optional; use containers for isolation and distribution
without duplicating dependency resolution through rosdep, apt or pip. Audit the
remaining bootstrap and system dependencies rather than claiming that pinned
SDK archives alone establish hermetic execution. images/dev.Dockerfile is a
build-validation environment, not a runtime image or deployment prerequisite.
For existing kernel/runtime alternatives, see
[the deferred platform options](#deferred-cross-platform-and-kernel-runtime-options).

### Application and platform boundary rationale

Keep Bazel responsible for the identified application closure, targeting a
qualified runtime platform. Separate version selection, source versus binary
acquisition, artifact packaging and installation/activation; those decisions
need not have the same owner.

| Item | Current boundary and rationale | Strength of the decision |
| --- | --- | --- |
| Build tools, generators, application and ROS/DDS libraries | Declare and pin them in Bazel because their identities affect build outputs and product behavior. | Core reproducibility/dependency requirement. |
| libstdc++ and other application runtime libraries | Ship one root-selected GNU runtime with the application, keeping SDK/Python/graphics consumers on the qualified ABI. | Demonstrated ABI/loading failures justify runtime control. Building from source reuses the existing LLVM provider; a qualified pinned binary could also satisfy the contract. |
| CUDA toolkit and TensorRT userspace libraries | Select SDK inputs with the application and record model/engine compatibility settings. | Application API and derived-artifact dependencies; driver compatibility remains explicit. |
| glibc and its loader | Bazel controls development headers, CRT objects and versioned link stubs. The native runtime OS supplies the implementation; OCI obtains it through the pinned base image. | Qualified current OS baseline and limited scope. A private glibc/runtime comparison has not been performed. |
| Kernel and installed modules | The platform supplies the running kernel, installed Agnocast module and device access. | Execution/loading depends on live OS state. Keeping module construction outside Bazel is provisional, not a tool limitation. |
| NVIDIA driver stack | Qualify the platform's kernel and user-mode driver components against hardware and the selected CUDA profile. | Hardware/kernel/runtime compatibility; distinct from application CUDA libraries. |
| Models, domain assets and non-secret vehicle configuration | Declare snapshots or immutable references in product validation/assembly. | Runtime behavior and deployment identity depend on them. Vehicle ownership does not exclude an input from the graph. |
| Launch/service definitions versus activation | Version definitions and packaging in the product graph; provisioning installs them and the supervisor activates them. | Artifact construction and live-machine operations have different lifecycles. |
| Credentials, vehicle persistence and writable state | Provision secrets and preserve vehicle-owned records/state across software updates. | Rotation, assignment, cache/log mutation and rollback cannot be represented as one immutable software payload. |

The [GNU qualification](JOURNAL.md#unified-gnu-runtime) supports the application
C++ runtime choice. glibc's OS ownership is a scoped deployment choice, not a
claim that it cannot be built or bundled with Bazel. No host GCC/ROS/CUDA SDK
installation should substitute for declared application build inputs. Builder
bootstrap tools and hardware/device-backed execution prerequisites still need
an explicit environment contract. Use the
[documented runtime baseline](development/deployments.md#native-core-distribution); the
compiler's glibc 2.34 floor does not qualify every prebuilt runtime dependency
on an arbitrary glibc 2.34 system.

Retain this boundary while finishing Universe coverage. A confirmed native
portability issue or ownership of the full runtime userspace could justify a
private glibc/loader experiment. A target-owned kernel or repeatable module build
could justify expanding the platform graph. Record the required behavior and
qualification gate before choosing one of the
[future boundary options](#deferred-cross-platform-and-kernel-runtime-options).

### Deployment scope decision

Keep the native bundle as the primary product artifact and OCI as an optional
single-host packaging form of the same application closure. Preserve ROS launch
as the owner of the ROS node graph. The s6 and systemd image variants demonstrate
management of surrounding services, with core launch as one managed service;
they do not require one service unit or container per ROS node.

Runnable application composition, launchers and runtime configuration belong
under bazel/runtime/. Packaging formats, installation layouts, OS image
selection and service definitions belong under bazel/deployments/. Verification
companions stay under bazel/tests/. The only images/ file is dev.Dockerfile for
the optional builder bootstrap environment. A source mount plus a persistent
Bazel cache is the developer workflow; defer a source/cache-filled image until
offline onboarding or another concrete requirement justifies its maintenance.
The [directory convention](development/build-rules.md#source-and-package-layout) is authoritative;
older journal paths describe the layout at the time of those experiments.

Do not pursue multi-container composition, multi-host placement profiles,
mixed-backend configuration generation or a universal deployment abstraction in
this experiment. Those remain possible later options when an actual isolation,
runtime-environment or operational requirement justifies their maintenance cost.
Service dependencies and differing library dependencies alone do not establish
that requirement. This closes the deployment-profile investigation; the explicit
Phase 7.2 supervisor and application-only OSTree demonstrations are complete
for the current CPU/Cyclone core product.

### Declare once, package from the runtime closure

Component-local targets own executables, shared libraries, plugins, Python
modules and ament resources, including launch/configuration files. Product
composition under bazel/ selects entry points and concrete runtime resources
such as vehicle/sensor descriptions, maps and model modules. Package that
selected declared closure; do not require a second handwritten inventory of
every package's files in a product packaging target. Retain component-to-root
independence and the [model resource convention](#model-repository-and-runtime-path-convention).

Investigate collecting existing runfiles/ament/runtime providers transitively.
Compilation dependencies alone are insufficient for dlopen, plugin discovery,
Python imports or dynamically selected package resources. Developers must
explicitly declare these runtime edges; undeclared dynamically constructed
filenames cannot be inferred reliably. Do not scan entire source directories
to conceal missing declarations. Fail packaging on conflicting destination
paths and unresolved declared inputs. Verify provider coverage before choosing
a packaging rule or introducing a new provider.

Start by preserving the working runfiles/index structure, materializing its
files and symlinks into a self-contained bundle. Preserve repository mappings,
executable permissions, shared-library identities and resource lookup. A
bundle-relative launcher must work without absolute build/cache paths or an
inherited ROS/Python/library search environment. Audit the ELF interpreter,
shared libraries (including dynamically loaded libraries) and Python runtime;
document what is bundled versus supplied by the supported OS baseline.

### Deployment assets and software identity

The current demo products include default assets/configuration in their runfiles.
The proposed deployment assembly selects an immutable software artifact plus
identified domain assets, non-secret vehicle configuration and a launch profile.
Different assemblies have different digests while retaining the same verified
software component. Do not mutate the software release to personalize it or
assume cache hits alone establish independent rebuild identity.

Keep runtime-only assets in validation/assembly dependencies. A compile-time or
generated-code dependency legitimately changes the software identity. Preserve
per-repository asset/model indexes, explicit configuration interfaces and
vehicle-owned persistence. The [asset sketch](../../assets/README.md#proposed-indexed-switching-mechanism)
owns the proposed prefix selection, current launcher gaps, activation sequence
and future acceptance checks; it is not implemented deployment support.
For deployment-injected ONNX, use runtime/on-device engine preparation from the
selected inputs according to the [engine policy](development/gpu-models.md#deployment-injected-onnx-models).
An engine built for the default model does not qualify the injected model.

### Native bundle and OCI filesystem layout

The bundle is the primary deployable application artifact. A native installer
or unpack operation chooses its device directory; the launcher resolves paths
relative to the bundle. OCI assembly places the same application closure at a
chosen image prefix, for example /opt/autoware, on a digest-pinned compatible
base containing only required OS dependencies. A minimal base is a goal, not
a claim that the current binaries can run in an empty image.

Use packaging mappings for destination prefixes, preserved relative paths and
necessary explicit renames. Image workdir/entrypoint settings do not copy files
or discover their runtime closure. Phase 7.1 selects rules_pkg 1.3.0 for native
archives; Phase 7.2 selects rules_img 0.3.22, already in the RCR graph, for
digest-pinned base pulls, image assembly and OCI/Docker-load exports. No separate
rules_oci dependency is required. Keep image prefixes, entry points
and device-side bind mounts in product/deployment configuration, outside
component BUILD definitions. Separate immutable application/model resources
from writable state, logs and device-specific configuration; mount persistent
state explicitly and make its compatibility part of release/rollback design.

### Phase 7 packaging validation

1. Inventory existing runtime providers and remaining system/ABI prerequisites.
   Export one native bundle for the original headless core launch, selecting
   sample vehicle/sensors and the declared indexed map asset.
2. Extract/materialize it at a different path. Execute with no source workspace,
   Bazel cache or host ROS installation available and without inherited
   AMENT_PREFIX_PATH, PYTHONPATH, LD_LIBRARY_PATH or LD_PRELOAD. The launcher
   establishes only the bundle's required paths. Run from outside the bundle
   directory as well. No build-tree symlinks may be needed.
3. Reuse the behavior and shutdown assertions of
   [the current headless core test](../../bazel/tests/core_system/test_launch.py),
   declared by //bazel/tests:core_system_headless_launch_test in
   [the root test BUILD](../../bazel/tests/BUILD.bazel). Check nodes, parameters,
   map delivery, robot description, velocity relay, version API, graph endpoints
   and process exit. The existing test is a Bazel-runfiles gate, not evidence
   of a deployed artifact or full driving simulation.
4. Run the same application bundle and behavior gate inside its OCI image with
   only declared mounts/devices and the documented OS baseline. Inspect loaded
   libraries and indexed resources to detect accidental host dependencies.
5. For GPU/Agnocast-enabled products, additionally verify their actual device,
   driver/module and permission prerequisites plus selected behavior. An image
   cannot supply a running host kernel or make incompatible drivers compatible.
   Keep routine middleware Cyclone DDS; Fast DDS still needs explicit approval.

Repeat extraction and behavior checks when runtime packaging changes. Missing
runtime registrations must fail the relevant packaged behavior gate; passing
bazel test or successfully building a tar/image alone does not close this gate.
The AWF simulator milestone below remains a separate Phase 7 behavior goal.

### AWF planning-simulator milestone

A clear Phase 7 milestone is a working planning simulator following AWF's
[official planning-simulation tutorial, version 1.4.0](https://docs.autoware.org/1.4.0/tutorials/ad-hoc-simulation/planning-simulation/),
reviewed 2026-11-19. Use its lane-driving workflow as the initial acceptance
scenario: load the sample map and vehicle/sensor configuration, initialize the
ego pose, choose a goal, obtain a route/trajectory, enter autonomous mode and
observe simulated vehicle motion. Require goal completion within recorded
functional tolerances and clean shutdown as our additional assertions.

Demonstrate the documented RViz interactions on a suitable native or graphical
runtime; add repeatable headless checks through the corresponding ROS interfaces
against the same launch/configuration. Preserve the original
planning_simulator.launch.xml entry point's behavior. Replace installation and
artifact provisioning with our declared Bazel/runtime resources, including the
existing indexed-model convention; do not reintroduce Ansible or HOME paths.
The earlier core headless test is a packaging stepping stone, not this milestone.

Before implementing the scenario, reconcile that versioned tutorial with the
local source snapshots and current AWF documentation. Record the exact tutorial
revision, launch arguments, map/model identities, route/poses and observable
pass criteria. Do not claim support for every tutorial scenario from one
lane-driving result; enumerate additional scenarios separately when scoped.

### QEMU packaging check

Consider a clean QEMU system-emulation guest as the isolated runtime for the
Phase 7 packaging gate. Pin the guest OS/kernel/image and QEMU configuration,
including CPU architecture/features, accelerator, devices, memory and networking.
Supply only the built bundle and declared test inputs, without workspace/cache
mounts or guest-side package installs that repair missing application resources.
Run a native bundle directly in the guest; to check an OCI artifact, use an
explicitly provisioned container runtime inside the guest. An OCI image is not
itself a bootable VM disk. See [QEMU system emulation](https://www.qemu.org/docs/master/system/introduction.html).

Check loading, resource discovery, startup, functional behavior and shutdown.
Real-time factor, latency, throughput, jitter and meeting control deadlines are
not acceptance gates under emulation. Allow bounded test timeouts appropriate
to the guest, use simulation time where the selected simulator supports it,
and record any timing/configuration changes; do not silently suppress functional
failures. The initial CPU/native-ROS gate can use Cyclone DDS with Agnocast
disabled, explicitly without establishing enabled-backend or GPU coverage.

The full AWF simulator demonstration need not run inside QEMU when its selected
closure needs unavailable hardware. Keep that milestone separate from the
applicable guest packaging tests. GPU and kernel-backed paths require separately
provisioned guest devices/drivers or native tests; CPU guest success does not
establish NVIDIA, Agnocast, Thor or real-time compatibility. This is a proposed
validation environment, not a claim of an existing QEMU runner.

### Deferred OTA deployment

Revisit this after the [Universe coverage priority](#later-phases). The proposed
ownership boundary is recorded now; no additional deployment framework is being
implemented in Phase 7.2.

| Layer | Proposed responsibility |
| --- | --- |
| Bazel | Build identified application/model/resource artifacts from pinned inputs; never delegate application compilation or dependency resolution to target provisioning. |
| OS image pipeline | Own the supported base OS and kernel/drivers, and install the product-provided service definitions. bootc is an option for a separately validated bootable OCI OS image; current application images are not bootc OS images. |
| Optional Ansible provisioning | Bootstrap/configure machines and supply machine-specific networking, permissions, identities/secrets and calibration references. Consume already-built releases or invoke the chosen update agent. Keep future provisioning playbooks separate from the existing ansible/ dependency-installer reference. |
| systemd or s6 | Own local service readiness, ordering, failure and shutdown, with ROS launch owning the internal node graph. |
| Update agent | Own authenticated staging, compatibility/health decisions, safe activation and recovery. Ansible can coordinate operations but is not itself the transactional update protocol. |

Keep four independently owned inputs explicit: immutable software release;
versioned domain resources (models/maps/parameters); persistent per-vehicle
identity/calibration; and writable runtime state/logs. A domain change selects a
compatible resource manifest and restarts affected services, while preserving
vehicle records. Image/application rollback must not blindly replace identities
or calibrations. State-schema compatibility and any migrations need an explicit
policy before recovery can be claimed. The later milestone's acceptance gate
is described under the priority above; this is not a new incoming phase.

These are design choices for this experiment. Reference capabilities:
[Ansible playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html)
provide configuration/orchestration, while [bootc](https://bootc.dev/bootc/)
targets bootable host OS updates. Neither is currently a required runtime layer.

An OCI release is delivered by immutable image digest, with authenticated release
metadata identifying application/configuration/model versions, target hardware
and required host ABI/driver/module compatibility. Separately delivered models
must also have exact identities pinned by the release. Select signing and update
tooling when an OTA experiment is authorized. Phase 7.2.4 supplies local
application selection/update tests, not an authenticated OTA agent.

A host-side agent/supervisor, independent of the application container, would
verify the release, download/stage it while retaining the working version,
check storage and compatibility, and activate it at a safe operational boundary
(for a vehicle, parked with operation inhibited). Health checks must establish
required functional readiness before accepting the release; failure restores
the previous image and compatible configuration/state. Design interruption and
power-loss recovery, rollback-compatible persistent data and release status
reporting before claiming OTA support.

Application OCI updates and host OS/kernel/NVIDIA-driver/Agnocast-module updates
are separate coordinated release paths. Images do not update the running host
kernel. A first OTA PoC can use one device, a registry, a supervisor and retained
current/previous releases, demonstrating authenticated staging, activation,
health failure and rollback. Fleet orchestration is later scope.

## Deferred cross-platform and kernel-runtime options

Recorded 2026-11-18 for later design work. These are options, not implemented
rules or additional phase completion requirements. Revisit execution/packaging
choices in Phases 7 and 8; preserve Phase 8's software-compatibility goal without
requiring physical Thor hardware. Introduce each mechanism only when a selected
target or test needs it.

Separate the machine executing build tools, the CPU/OS targeted by their output,
and the environment executing a test. Cross-compiling an application does not
require loading its target kernel driver on the build host. Current wrapper
binaries compile Agnocast support unconditionally; the loaded-module requirement
belongs to ENABLE_AGNOCAST=1 execution, not the shared binary's compilation.

| Option | What enters the build graph | What remains an execution prerequisite |
| --- | --- | --- |
| Existing host Linux | User-space binaries, heap hook, bridge resources and a runtime-check executable. | Compatible loaded host driver, accessible device and required permissions. |
| Private runtime userspace | Selected real glibc/loader, userspace dependencies and root filesystem or native-runtime assembly, built from pinned sources or imported artifacts. | Qualified host kernel/driver/device interfaces; coherent loader selection across subprocesses, host-loaded libraries and required OS resources must be tested. |
| Kernel-matched module artifact | Pinned kernel version/configuration/header inputs and a matching Agnocast or other module artifact. | Provisioning installs and loads it into the matching running kernel; a .ko build does not establish current device availability. |
| Cross-compiled Linux user space | Target CPU/OS platform, cross toolchain, pinned sysroot/ABI inputs and target libraries, including selected JetPack inputs. | A matching execution environment for target behavior tests; building does not prove execution or GPU compatibility. |
| Complete Linux system image | Pinned kernel/configuration, matching modules, application/root filesystem and image assembly. Existing kernel build machinery can be wrapped rather than rewritten. | Booting the generated kernel in a VM or device; driver built-in/autoload configuration must be designed and tested. |
| Small OS/RTOS or bare-metal firmware | Kernel where applicable, drivers, application, startup code, linker script and freestanding cross toolchain, linked into an ELF/flashable image. | Emulator or board runner, device access and board-specific flashing/boot support. This is a separate portability investigation, not an Autoware/ROS/Agnocast support claim. |

These options change different boundaries and need not be adopted together.
A pinned OCI base already fixes its runtime glibc bytes without rebuilding glibc.
A private userspace would additionally require a portable loader/lookup strategy
for the complete process tree; copying libc.so.6 alone is insufficient. A
kernel-matched module can be a separate platform artifact without adopting an
entire OS build. A full system/boot image would also own kernel configuration,
boot setup and platform update coordination. Bare-metal/RTOS investigation stays
separate from current Autoware compatibility claims. None is a new incoming task;
full Universe coverage remains the priority.

Suggested incremental path for the current host-kernel case:

1. Consider a declared runtime bundle/provider consumed by enabled test/launch
   macros, collecting the heap hook, bridge resources and prerequisite checker.
   Make the checker run in the same host/device context immediately before the
   actual test. Check device access and driver/userspace compatibility, with a
   clear failure message; leave module installation/loading to host provisioning.
2. Treat requires-agnocast-kmod as descriptive metadata. A test listed in deps
   or data is not automatically executed first; invoke the checker through the
   test launcher rather than depending on a separate *_test target.
3. Prevent mutable host state from being hidden by a cached success. Consider
   the external test tag (forces execution), alongside appropriate local/device
   execution settings. Keep ordinary compilation cacheable. Confirm behavior
   against the selected Bazel/test-rule implementation before adopting it.
4. When multiple workers exist, consider an execution-platform capability or
   dedicated runtime toolchain/provider to select provisioned Agnocast workers.
   Platform declarations advertise a capability; they do not detect or load a
   module. Retain the runtime check, since a worker can reboot or lose device
   access after provisioning. Verify how the chosen rule schedules its test
   action instead of assuming compilation constraints also govern execution.

For target-owned kernels, a proposed test can depend on the generated bootable
image plus emulator and launch that image to exercise kernel/driver/application
behavior together. Producing a .ko alone does not establish compatibility with,
or loading into, the currently running host kernel. An OCI container shares its
host kernel; packaging a driver in its filesystem does not supply a running
kernel. A VM/system-image test can instead boot the generated kernel. Hardware
runners remain separate from build artifacts, with explicit board reservation,
flash/boot and cleanup steps. Emulation does not establish physical GPU, driver,
performance or real-time behavior.

Before selecting an option, pin the target architecture/ABI and relevant kernel
inputs, identify required privileges/devices, define build versus runtime gates,
and decide how to keep environment-dependent results fresh. Validate one small
boot/driver/application path before expanding scope.

References reviewed during the discussion:

- [Bazel platforms and toolchains](https://bazel.build/reference/be/platforms-and-toolchains)
  model declared execution/target capabilities.
- [Bazel common/test attributes](https://bazel.build/reference/be/common-definitions)
  document execution tags and external test-result behavior.
- [Kleaf](https://android.googlesource.com/kernel/build/+/refs/heads/main-kernel/kleaf/docs/kleaf.md)
  demonstrates Linux/Android kernel builds under Bazel.
- [Pigweed toolchain setup](https://pigweed.dev/toolchain/get_started.html)
  demonstrates Bazel cross-toolchain/platform selection for embedded firmware.

<a id="phase-923-scoped-loans"></a>

## Phase 9.23 — Scoped PointCloud2 loan experiment (complete, 2026-12-10)

Keep this experiment opt-in and preserve the default Cyclone product behavior.
The experimental RMW is a pinned source component; crop/wrapper adaptations
belong to declared test copies under bazel/, not the ordinary component targets.
Use dynamic middleware loading with a Cyclone-only plugin index. Selecting the
RMW through an environment variable is insufficient with the ordinary static
Cyclone build configuration. Do not build unrelated Fast DDS dependencies.

| Subphase | Scope and exit gate | Status |
| --- | --- | --- |
| 9.23.1 | Integrate the pinned RMW and rclcpp loan-lifetime change. Preserve existing RCR fixes, validate the complete functional rclcpp suite with Cyclone, original RMW loader test and loadable lifetime/copy/view/pressure probes with Agnocast. Enumerate manual benchmarks separately. | Complete: [110 functional rclcpp runners and three static controls](JOURNAL.md#phase-923-rclcpp-loans), [four loader cases with explicit/fallback selection](JOURNAL.md#phase-923-rmw-loader), and [all three device-backed ownership cases](JOURNAL.md#phase-923-rmw-agnocast) pass. |
| 9.23.2 | Compose the same three-process crop fixture from declared experiment copies. Pass the 60-frame scoped run and separate cold Cyclone diagnostic observer, with clean shutdown and exact loan/copy counts. | Complete: [cold diagnostic and native/scoped pipeline cases](JOURNAL.md#phase-923-scoped-loans) pass; 60 frames/diagnostics, exact loan/copy checks and clean shutdown. |
| 9.23.3 | Run rotated forward/reverse native, longer-loan and scoped-allocation controls; retain raw frames/resources and compare pooled latency and run-to-run spread. | Complete: [18 groups / 1,080 verified frames](JOURNAL.md#phase-923-scoped-loans), no drops. Scoped pooled median/p95 are 1.183×/1.133× native, meeting 1.20×; paired/directional variation prevents a wrapper-default conclusion. |

Reproduce the Lyrical colcon result on a provisioned x86_64 Agnocast worker
as an opt-in communication experiment. Use the same three-process Universe
crop fixture, scoped shared allocation at both CPU writers, receiver-owned
Buffer views and blocking wait after graph initialization. Pin the experimental
RMW and its rclcpp changes from the colcon branch. Keep native Agnocast and
the longer publisher loan as paired controls. Validate cold Cyclone diagnostic
delivery, 60 verified frames and 60 publisher loans with zero private payload
copies on each scoped edge. Use 1.20× native median and p95 as an engineering
milestone. A single crossing in either direction cannot establish a regression
or readiness. Compare paired runs in rotated order, report their spread and
pooled results, and record child CPU, RSS, drops and extra payload copies.
When an effect is smaller than run-to-run variation, report it as unresolved.

Colcon met both pooled latency targets. Median exceeded the target in one
ordering. This milestone covers build and behavior reproduction on this
pipeline. Selecting a wrapper default requires separate workload evidence.
[Colcon implementation, commands and measurements](https://github.com/paulsohn/autoware/blob/e1699e0e4c7654c01f6dcfa8436851e3d63aa295/experiments/rmw-agnocast/README.md#scope-the-agnocast-allocation-to-point-storage).

## Phase 9.24 — Standalone Agnocast middleware (complete, native x86_64)

Phase closeout used standalone revision `990eb5c197fe40a9912f3cb03f57ef399ef29a9d`
at the native application boundary. The subsequent [single-subscription wait update](JOURNAL.md#2026-12-16--single-subscription-blocking-waits) qualified `19183e39f`. The [runtime and gateway update](JOURNAL.md#2026-12-17--standalone-runtime-and-gateway-contracts) qualified `70becca94`. The [Pilot 4 transport update](JOURNAL.md#2026-12-21--pilot-4-shared-transport) qualified `0524b75ed` on native x86-64 with driver `2.4.1+rmw.2`. ROS nodes use rcl/rclcpp executors over
rmw_agnocast, with local transport supplied by agnocastlib. Upgrade endpoints
together because the shared Buffer layout changed. Keep `--config=cyclonedds` and
`--config=fastdds` as explicit DDS choices alongside the Agnocast default.
The same subtree supplies the 2.4.1 heap hook and kernel module. Bazel builds
the hook, and the host supplies the matching loaded driver and device.
Use the standalone callback_isolated_executor repository for components requiring
callback isolation. The recorded three-LiDAR comparison used its revision
`06713baf54be962afe041b2b256671310489fd32`. For selected topics crossing
middleware domains, use rmw_agnocast_gateway and its discovery messages from
the middleware subtree. Same-host communication uses the RMW directly.

| Step | Acceptance |
| --- | --- |
| 9.24.1 (complete, native x86_64) | Build the matched transport, heap hook, Buffer API and RMW. Pass the original IPC test and all 20 serial middleware scenarios on the real driver. Inspect loader selection and ordinary talker/listener behavior. |
| 9.24.2 (complete, native x86_64) | Migrate direct node/executor and wrapper consumers onto ROS APIs, beginning with a sensing chain. Verify original module suites, payloads and shutdown. |
| 9.24.3 (complete, native x86_64) | Select standalone middleware in product launchers, shell and deployment entrypoints. Qualify hook startup and remove the old wrapper toggle and bridge composition after migrating their consumers. |
| 9.24.4 (complete, native x86_64) | Qualify CLI, services, actions, recording, headless Core, sensing and packaged execution. Compare the new Buffer pipeline with the recorded 9.23 workload. Cross-build and native device checks have separate evidence. |
| 9.24.5 (complete, native x86_64) | After incremental graph discovery, both standalone and Cyclone passed five alternating declared-rate LiDAR trials with 100% input delivery and NDT stamp coverage. See the [replay comparison](JOURNAL.md#phase-9245--compare-middleware-under-the-declared-rate-lidar-replay) for readiness, output ages, rates and resource use. Causal sensor-to-command latency and ARM64 timing remain unmeasured. |

The [application fixture results](JOURNAL.md#phase-9244--handle-shutdown-during-executor-construction)
close the earlier package-test checkpoint: all 13 standalone map, localization,
planning and API fixtures passed uncached, and all nine Cyclone comparison
targets passed. The [source graph retirement](JOURNAL.md#phase-9243--remove-the-retired-agnocast-source-graph)
and [packaged Core checks](JOURNAL.md#phase-9244--native-headless-core-qualification)
cover middleware selection, allocator startup and clean shutdown.

The native sensing gate has exercised managed TF on both RMWs and the
standalone point-cloud suite, including long ROS topic names and repeated
component teardown. For the headless Core gate, budget inotify instances for
the 30 expected nodes, the observer and other processes owned by the host
user. The [native qualification journal](JOURNAL.md#phase-9244--native-headless-core-qualification)
records the capacity probe and successful behavior and shutdown checks against
the extracted native bundle.

The [point-cloud ownership experiment](../../bazel/tests/scoped_pointcloud_loans/results/2026-12-14/matched-native/ownership.md)
met the pooled 1.20× native median and p95 reference twice with an experimental
writer ownership transfer and direct receiver polling. The pinned middleware now
supports the portable publisher API. [Ordinary receivers](../../bazel/tests/scoped_pointcloud_loans/results/2026-12-15/README.md)
reached 1.226× native median in the uncontended crop. Keep direct polling
opt-in. With direct crop and sink readers, the [loaded comparison](../../bazel/tests/scoped_pointcloud_loans/results/2026-12-15/contention/README.md#loaded-standalone-versus-native-agnocast)
passed the pooled 1.20× median and p95 gate. Its native fixture diff is
historical reproduction material.

<a id="proposed-experiment--portable-publisher-loans-for-byte-buffers"></a>

### Portable publisher loans for byte Buffers

Use the standard `rclcpp::Publisher` loan API in the input producer. The
producer borrows a message, fills its ordinary `data` field and publishes
the loan. Keep the crop output on ordinary publication. The
[per-writer comparison](../../bazel/tests/scoped_pointcloud_loans/results/2026-12-14/matched-native/writer-edges.md)
qualifies this choice with experimental ownership hooks. The portable
producer's fallback behavior has a separate [functional check](JOURNAL.md#portable-cloud-producer).

The first implementation in `rmw_agnocast` has the following scope:

1. Support publisher loans for introspected C++ messages with a top-level
   byte Buffer. Select the first such field for shared allocation. Track a
   publisher-local application message separately from its transport `BufferFrame`. Returning a loan releases the local message
   without sending. Existing typed loans and ordinary const publication
   retain their current semantics.
2. Keep the Buffer CPU-writable. In the pinned Lyrical implementation,
   `Buffer::resize()` resizes a CPU vector directly. Installing the
   read-only Agnocast backend cannot redirect this allocation. For a bounded
   first experiment, learn the field size on the first publish, then reserve
   that capacity in the publisher pool on subsequent borrows. Cap speculative
   reservations at 8 MiB total across each writer’s outstanding application
   loans. Larger samples use the copy path. Enter the heap-hook
   allocation scope only around the reserve, so unrelated allocations and
   cross-thread returns remain independent of the borrower's thread.
3. Serialize metadata and transfer the vector only on explicit loaned
   publication and only after proving the current storage belongs to the
   publishing process's pool. When capacity is exceeded, the backend changes,
   or provenance is unavailable, copy into the wire frame. Never move from
   the caller's ordinary const message. Preserve cleanup on cancel, publish
   error and publisher destruction.
4. Exercise cold, steady-size, larger and smaller clouds; empty, replaced
   and non-CPU buffers; two outstanding loans; return without publish; and
   publish or return on another thread. Verify producer-to-frame pointer
   identity on the transfer path, fallback copies on growth, and readable
   data while a subscriber retains an older frame. Run the middleware suite.
   Repeat the native latency comparison with the portable producer and verify
   its identical binary on Cyclone DDS. The [native comparison and portability results](../../bazel/tests/scoped_pointcloud_loans/results/2026-12-14/matched-native/portable-writer.md) record the tested settings.

### Agnocast driver for a pinned OS image

- [x] Phase 11.4 qualified the platform build of
  `agnocast.ko`. Keep the existing Agnocast Makefile and Kbuild source list.
  The platform selects the target kernel release, architecture, configured build
  tree, symbol versions and toolchain. Pass the target release as `KVERSION`
  so a cross-build uses the deployment kernel. Package the module with the OS,
  boot that kernel, load the module and run the transport IPC test through
  `/dev/agnocast`. Developer machines continue to use DKMS after kernel updates.
  The application bundle depends on the driver’s userspace ABI.
  [Native driver build evidence](JOURNAL.md#phase-924--source-the-allocator-and-kernel-driver-from-the-middleware-subtree).

<a id="phase-10-frozen-cache"></a>

## Phase 10 — Frozen baseline cache and upstream-change builds (proposed)

Measure how much a fresh consumer can reuse from a fixed, validated Autoware
baseline when applying real upstream contributions with their required Bazel
support, and how subsequent consumers benefit from newly published results.
This is a separate experiment from source integration, communication performance
and Phase 9.22's independent-build reproducibility. A cache hit demonstrates
reuse, not independent compilation. Do not infer remote-execution performance:
cache misses execute on the recorded builder.

### Experiment contract

- Candidate software baseline: the validated code at abf8bea29, after Phase 9.23.
  Pin the exact seed revision after measurement-harness preparation. Record its full SHA,
  dirty-tree check, source/model/asset revisions, module lockfiles, Bazel/toolchain
  versions, target/execution platforms, effective output-affecting settings,
  download policy and explicit target manifest. Harness/documentation commits
  are recorded separately; if preparation changes build behavior or stamped
  provenance, validate and identify the final baseline before seeding. Freeze before applying the
  upstream cohort. Later revisions must not silently alter this identity.
- Prefer explicit affected-package target sets as the primary workload, using
  existing libraries, plugins, executables/resources and test binaries. Build
  related packages in batches without introducing aggregate targets. Select
  one existing OCI product as a secondary workload if its configured closure
  includes the chosen changes. Fix both manifests before freezing the seed;
  record supported alternatives and exclusions instead of an unrestricted
  recursive target pattern.
- Build coverage is the selected target/configuration manifest, not every
  Autoware package or every optional profile. Include shared dependency outputs
  reached by those targets. Newly introduced dependencies/targets can legitimately
  miss the old cache. Keep ordinary Cyclone as the selected middleware; a new
  Fast DDS check still requires explicit approval.
- A fresh build consumer has an isolated checkout/output base, a fresh Bazel
  server and no prior local action outputs or disk action cache. An unchanged
  repeat in the same output base is a separate local-incremental measurement.
  Fix the repository/tool download policy across comparisons. Primary cache
  measurements may prefetch checksum-verified sources/tools, with fetch time
  reported separately; label them fresh build state, not a fully cold machine.
  Record a separate empty-download-cache first-use run if that total is claimed.
- Hold compiler, SDK, platform, optimization, job/memory limits and output
  materialization policy fixed. Ignore incidental user.bazelrc differences and
  record the explicit experiment settings. Use identical full requested-output
  materialization for matched cases; measure optional reduced downloads separately.

### Cache ownership and initial backend

Propose direct GCS HTTP caching first: it supports Bazel's action-cache (AC) and
content-addressed-storage (CAS) protocol without maintaining a cache server.
Project, region, authenticated identities, storage/transfer budget and access
policy must be selected before provisioning. Estimate the seed and working-copy
size during a small pilot before starting the full upload. Credentials remain
outside git. The existing RCR public cache is read-only and is not our writable
experiment cache; exclude it from timed comparisons unless an explicitly
separate condition is defined.

Use C0 for the frozen baseline and W_r for one working cache per repeated
upstream-change series. Initially populate W_r by copying C0's AC and CAS
objects, then permit new writes only to W_r. This simple initial design duplicates
storage but avoids a custom multi-backend service. Bazel selects one remote-cache
endpoint per invocation; multiple remote_cache settings do not compose a
read-baseline/write-overlay hierarchy. A maintained layered backend is a later
option if measured copy/storage cost justifies it, with its routing qualified
before use. Cache namespaces identify experiments, not one isolated namespace
per source commit within the rolling series.

Freeze C0 operationally: use a named namespace with an inventory of object
names, sizes, checksums and generations, revoke experiment-client write/delete
access, and preserve the referenced AC/CAS objects throughout the study. Verify
its inventory before/after trials. A client upload-disabled flag alone is not
server-side immutability. Protect the baseline from lifecycle eviction during
the experiment. No irreversible retention lock is required for this PoC.

### Ordered tasks and exit gates

| Subphase | Work and acceptance gate | Dependencies |
| --- | --- | --- |
| 10.1 — Contract and small pilot | Pin the baseline/configuration, choose package/product manifests and measurement conditions, qualify GCS authentication/upload/download on a small declared closure, estimate seed time/storage/transfer needs and retain a trial record. Establish what outputs/actions are cacheable and what must execute locally. | GCS project/region, identities and budget. |
| 10.2 — Seed, verify and freeze C0 | Build the unchanged baseline into our cache from fresh build state with remote result reads disabled and local-result uploads enabled. Do not assume an existing local cache hit will be exported. Await completed uploads, then rebuild the same manifest from a separate clean consumer using only C0 read access. Account for every unexpected compile/link miss and enumerate deliberate noncacheable work. Verify outputs, retain the AC/CAS inventory and freeze client access. | 10.1. |
| 10.3 — Prepare upstream cohort | Select a small ordered set of real upstream commits/PRs absent from the baseline: initially a local implementation change, a shared header/library change and an interface/dependency change where available. Pin their immutable revisions and application order. Apply required Bazel support transitively, prefer local sources and validate each affected module's complete suite. Keep upstream source changes separate from Bazel definitions in commits. These preparation builds use scratch caches, never C0 or a timed W_r. Freeze the resulting S1…Sn revision/checkpoint manifest before timed trials. | 10.2. |
| 10.4 — Frozen-cache comparisons | For each selected package checkpoint Si, measure fresh builds with no action cache versus C0 read-only. Repeat read-only trials from new build state; all repetitions see the same frozen cache. Run the secondary product workload only at declared checkpoints, normally the baseline/final revision. Establish correctness and artifact comparisons before interpreting timing. | 10.3. |
| 10.5 — Publish and reuse new results | Initialize a fresh W_r from C0 for each repeated series. Visit S1…Sn in the fixed order, each with fresh local build state, reading/writing W_r. Measure the first producer's build and upload-completion times, then a separate clean consumer of its results. Preserve the cumulative working cache within a series; never reuse an already warmed W_r as another independent series. Verify C0 did not change. | 10.4. |
| 10.6 — Report and development convention | Publish raw per-run records, resource/configuration manifests, timing/action/transfer summaries, selected output identities and correctness results. Report seed/upload/copy/storage costs separately from recurring consumer builds. Document cache setup/use in an existing development topic after it is qualified; retain experiment design/results in PLAN/JOURNAL. | 10.5. |

The seed includes both AC records and all CAS objects needed by the manifest.
A manually copied bazel-out directory is not a remote-cache seed. For 10.2,
first qualify an empty build-state producer against the intended write endpoint;
if public-cache reuse is later allowed while populating C0, explicitly establish
that every referenced object was materialized into C0 before it is frozen.

Record Bazel adaptation effort and diff size separately from build timings;
finishing the source integration is preparation, not a fast-build result.
Choose candidate package areas before seeding, then select contributions within
the fixed workload after freezing C0. Do not modify contributions just to improve
hit rates. An expanded baseline requires a separately named seed; never add
coverage to the original C0 after its freeze. Verify configured reachability of their changed code in each measured
workload. Include necessary new source dependencies/Bazel declarations in the
checkpoint identity. Explain any compatibility adaptation and preserve meaningful
original tests. Required SDK/toolchain upgrades form a separately identified
comparison rather than silently changing the primary cohort's environment.

### Measurements and controls

| Condition | Fresh local build state | Remote action-result access | Question |
| --- | --- | --- | --- |
| Uncached Si | Yes | None; local disk action cache disabled | How much local build work does this exact revision/workload require? |
| Frozen-reference Si | Yes | C0 read-only | How much of the changed revision reuses the original baseline? |
| Rolling producer Si | Yes | W_r read/write, starting from baseline plus earlier cohort checkpoints | What does publishing this next contribution cost? |
| Shared consumer Si | Yes | Read the producer's completed W_r results | What does another clean worker need to execute/download? |

At minimum retain wall time from Bazel invocation to requested outputs ready,
startup/loading/analysis and execution/critical-path evidence, local execution
counts, eligible remote hits/misses, transfer bytes/time, CPU and peak memory,
output sizes/hashes and cache growth. Distinguish noncacheable/internal actions
from failed cache coverage. Record network location, retries and unusual machine
load. Capture BEP, profiles and cache/backend metrics as supported by the pinned
versions; do not infer hit rates from action stdout, which can itself be cached.

Measure complete upload/finalization time separately where it extends beyond
output readiness. Do not start a shared-consumer trial until its producer's
required objects are available. Source/tool acquisition, baseline seeding,
working-cache copying and image export/materialization each have a visible cost;
do not hide them in an unrelated setup total or compare a library output against
a ready OCI image. Keep software build/test-binary time, actual test execution
and image assembly/export as separate reported stages.

Use at least three fresh remote trials per checkpoint where feasible, rotating
condition order and reporting all observations, median and range. Bound the
number of full uncached builds: use matched package-workload controls, and
reserve complete product uncached runs for the baseline/final checkpoints.
Label single expensive observations explicitly; do not present a stable tail
percentile or causal speedup from too few unmatched runs. Where a checkpoint
has no matched uncached control, report its duration without a speedup claim.

For the same Si/configuration, compare cached and uncached requested outputs,
using path/hash/mode/symlink maps where relevant and OCI descriptor identities
for images. Do not require different source revisions to have identical output
hashes. Rerun changed modules' complete required suites with fresh test results;
device/environment-dependent success must not be inferred from another worker's
cached test result. Existing unchanged simulator/deployment evidence can be
reused. Broader behavior requalification is required only when the selected
changes affect it, with costly products still explicitly opt-in.

Completion requires a verified frozen baseline, a qualified replay cohort,
clean-consumer reuse evidence, unchanged baseline inventory and reproducible
per-condition measurements. There is no promised speedup before the pilot.
Document misses and build/analysis/download bottlenecks even if they limit the
benefit. This phase does not deploy a production cache service or broaden ARM,
BEVFormer, remote-execution or communication acceptance.

References checked while planning:
[Bazel remote caching](https://bazel.build/remote/caching),
[cache flags](https://bazel.build/reference/command-line-reference#flag--remote_cache)
and [GCS retention controls](https://docs.cloud.google.com/storage/docs/using-bucket-lock).

## Phase 11: Bootable vehicle OS deployment

After 11.4 passes its headless guest boot and IPC checks, run 11.6 on the
same QEMU platform. Schedule the GPU-backed Universe replay in 11.5 after 11.6.

- **11.1, complete.** Select a pinned x86-64 bootc base with a prebuilt kernel.
  Compile the Pilot 4 module with the matching kernel-devel package. Compose the
  module, bootloader, headless core bundle and systemd service into one guest OS.
- **11.2, complete.** Boot the installed disk under UEFI QEMU/KVM. Confirm the
  running kernel and loaded module, map delivery between processes, service
  shutdown and guest poweroff. See the [kernel and guest experiment](JOURNAL.md#2026-12-22-pair-the-headless-core-with-a-guest-kernel).
- **11.3, complete.** Staged a second image, booted it and rolled back to the
  original. Both boots verified the deployment digest, persistent state and
  Agnocast map delivery. See the [update and rollback experiment](JOURNAL.md#2026-12-22-bootc-update-and-rollback-of-the-headless-core).
- **11.4, complete.** Booted the Yocto qemux86-64 kernel and Bazel headless
  application together. The BSP-built Agnocast module delivered the map to the
  visualizer; the service and guest shut down cleanly. See the
  [Yocto guest experiment](JOURNAL.md#2026-12-22-compose-the-yocto-qemux86-64-headless-image).
- **11.5, in progress.** Qualify the Universe modular replay product on an x86-64
  NVIDIA platform. [Host and passthrough preflight](JOURNAL.md#phase-115--gpu-backed-universe-replay).
  1. **Complete on native x86-64.** The CPU replay passed its load budgets.
     CenterPoint produced timestamp-matched detections on two recorded clouds
     across a cold start and a restart using the same engine cache.
  2. Qualify a QEMU/KVM guest with a dedicated PCI GPU or a physical target.
     The platform owns its kernel, Agnocast module and NVIDIA driver stack.
     Require working CUDA in the booted platform before composing the product.
  3. Compose the Universe bundle onto that platform. Check the installed
     entrypoint, replay outputs, inference, writable engine cache reuse and
     service shutdown. Retain the 11.6 headless product as a separate target.
- **11.6, complete (pilot).** Yocto owns the kernel and Agnocast module. Git LFS
  on the separate `platform-artifacts` branch distributes the verified platform
  archive. The Bazel product pins its commit-qualified URL, SHA-256 and OSTree
  commit. Production can use a versioned object in GCS or another artifact store.
  The [local UEFI qualification](JOURNAL.md#2026-12-23-compose-and-roll-back-headless-ostree-products)
  passed A → B → A on one persistent disk. Publication was checked against the
  qualified archive's bytes. Independent-worker qualification is outside the
  pilot scope. OCI delivery of the Yocto-derived product remains deferred.

## Commit and publication policy

Use signed-off Conventional Commits and validate each task in proportion to its
behavior. Work directly on local branch `bazel` and push validated commits to
`paulsohn/bazel`. Use force-with-lease only when intentionally replacing remote
history and only against an explicitly observed remote SHA.
