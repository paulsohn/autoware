# Package-specific development

[Developer guide](../DEVELOPING.md) · [Adoption plan](../PLAN.md) · [Experiment journal](../JOURNAL.md)

Use the sections relevant to the target you are changing. These are development procedures for targets with Bazel support.

- [Solver dependencies](#solver-dependencies)
- [RViz plugin packages](#rviz-plugin-packages)
- [MPC solver generation](#mpc-solver-generation)
- [Perception utilities](#perception-utilities)
- [Common trajectory checks and distance nodes](#common-trajectory-checks-and-distance-nodes)
- [Trajectory assembly libraries and gate](#trajectory-assembly-libraries-and-gate)
- [Standalone stopping and fallback planners](#standalone-stopping-and-fallback-planners)
- [Collision checkers and control operators](#collision-checkers-and-control-operators)
- [ByteTrack image tracking](#bytetrack-image-tracking)
- [Calibration-status classification](#calibration-status-classification)
- [Traffic-light classification](#traffic-light-classification)
- [Traffic-light fine detection](#traffic-light-fine-detection)
- [Composed traffic-light recognition](#composed-traffic-light-recognition)
- [Apollo LiDAR inference](#apollo-lidar-inference)
- [CenterPoint LiDAR inference](#centerpoint-lidar-inference)
- [FRNet LiDAR segmentation](#frnet-lidar-segmentation)
- [TransFusion LiDAR inference](#transfusion-lidar-inference)
- [PTV3 LiDAR inference](#ptv3-lidar-inference)
- [CUDA ground segmentation](#cuda-ground-segmentation)
- [PointPainting model resources](#pointpainting-model-resources)
- [Clustering message-conversion SDK](#clustering-message-conversion-sdk)
- [Shared perception utility exports](#shared-perception-utility-exports)
- [Image-projection fusion SDKs](#image-projection-fusion-sdks)
- [BEVFusion consumers](#bevfusion-consumers)
- [StreamPETR model resources](#streampetr-model-resources)
- [BEVDet model resources](#bevdet-model-resources)

## Solver dependencies

The current OSQP/QP interfaces use the OSQP 0.6 API. Their osqp_legacy repository
alias selects BCR 0.6.3.bcr.3, while the root multiple_version_override preserves
RCR's OSQP 1.x selection for separate consumers. Keep the package-owned forwarding
headers for the osqp/ include namespace. Do not combine both ABIs in one process
without a separate compatibility design and validation. ProxQP uses the pinned
ProxSuite provider. Run each solver's full module suite after dependency changes;
for smoother runtime changes run both velocity_smoother backend tests under
//bazel/agnocast:with_runtime, with --config=no-agnocast for the RCLCPP target.
The enabled target requires the kernel module/device and built heap hook. See
[the solver/smoother experiment](../JOURNAL.md#2026-11-17-phase-525--osqp-interface)
for input rationale, complete commands and coverage limits.

## RViz plugin packages

Each supported plugin package owns its MODULE/BUILD declarations, original
plugin XML, icons/fonts/meshes and one indexed runtime. Build its implementation
with qt_cc_library and publish its original library filename through
qt_cc_shared_library. Use the selected Qt moc rules, explicit Q_OBJECT headers
and shared ROS/Qt/Ogre providers; preserve original QT_NO_KEYWORDS/visibility
flags. If moc headers share a basename, isolate their compilations in separate
qt_cc_library targets rather than renaming the source headers.

Keep compile providers and shared owners distinct. Collect concrete SDK dynamic
dependencies with collect_transitive_dynamic_deps and pass that aggregate to the
shared library. Consumers of Ogre's legacy UTFString ABI use the SDK-provided
char_traits_patch.h where required. Do not introduce a different character-traits
implementation or duplicate SDK globals across plugin libraries.

Register the original XML with ament_index(plugin_categories = {xml:
"rviz_common"}), the original package.xml, runtime resources and shared library.
Compose @rviz_common//:ament_index, and @rviz_default_plugins//:ament_index when
its SDK is used: the latter brings the indexed image/point-cloud transport
runtime as well. These runtime indexes avoid the unrelated build-tool exports
of SDK ament_package targets. The generic //third_party/rviz2:runtime adapter
publishes the RViz executable; product plugin selection belongs to
//bazel/runtime:planning_simulator_rviz. Components use logical SDK labels.

Add a package/XML pair to bazel/tests/rviz_plugins/BUILD.bazel when registering a
plugin. Its <package>_factories_test parses that original XML and constructs,
destroys and unloads every exported Display/Panel/Tool/ViewController class.
Run it with
--config=runtime --config=no-agnocast --local_test_jobs=1 --test_output=errors.
DISPLAY and XAUTHORITY must identify an accessible X11 session: some original
constructors query X11 directly even with Qt's offscreen platform. Factory
success does not replace the product's real rendering and interaction check.
For packages with an interaction companion, run its <package>_interaction_test
alongside the factory check. It initializes an actual RViz context, exercises the
package's public Qt/ROS workflow and writes a renderer capture into the test's
undeclared outputs.
Those tests use Qt's xcb platform and require the same authenticated display.
ViewController factories must be initialized against a real display context
before destruction; their SDK destructors require that context. Declare the
matching qtsvg:svg provider on Qt rules that decode indexed SVG icons, so the
SDK registers its image/icon plugins. Check an actual resource load rather than
accepting a fallback cursor after indexing succeeds. The shared interaction
driver enforces this before initializing RViz.
Keep heavyweight simulator/product checks scoped to affected product behavior.

## MPC solver generation

Depend on `@acados` for native solver CcInfo. Keep the original model generator
inside the consuming source repository and declare it as a py_binary depending
on `@acados//:template`. Use `acados_codegen` from `@acados//:codegen.bzl` with
that executable and its explicit relative C/header outputs, then compile those
outputs into a package-owned library. Put the generated include root before any
source-tree IDE stubs. Code generation belongs to the build graph; application
startup must not invoke Python compilation or fetch solver dependencies.

For installed-style include paths, project the rule's `headers` and `sources`
output groups with filegroup targets, then pass them to cc_library hdrs/srcs.
Use include_prefix/strip_include_prefix to expose the component's public header
namespace. See the provider README for the concrete pattern.

The [dependency provider](../../../third_party/acados/README.md) documents native
configuration, builder constraints, controlled GNU runtime and its full gate.
Keep code-generation wheels/tools out of the native consumer's runtime closure.

## Perception utilities

Consumers using only mask run-length encoding depend on
@perception_utils//:run_length_encoder_library and its :run_length_encoder
shared provider. The full :perception_utils_library/:perception_utils pair
composes that same codec with remapping and suppression utilities.
The full DSO also exports its object-recognition, interpolation, geometry and
math SDK roots. Its runtime aggregate delegates internal-planning/planning
messages to their canonical shared owners. A detector consuming these same
libraries should use :perception_utils and :runtime_dynamic_deps as dynamic
owners; do not statically embed a second copy or hide ownership errors.
 Select the
needed target rather than making a codec-only consumer own unrelated geometry
and planning dependencies. Run @perception_utils//... after changes: all eight
original cases across three targets must pass.

## Common trajectory checks and distance nodes

Use @autoware_boundary_departure_checker, @autoware_obstacle_proximity_checker
and @autoware_traffic_light_compliance_checker as C++ library providers. Their
:runtime_dynamic_deps targets expose canonical SDK owners to shared consumers.
Run each changed module's complete //... suite.

The goal-distance node requires live map-to-base_link TF and a LaneletRoute on
/planning/mission_planning/route. It waits for its first pose during construction,
publishes lateral/longitudinal/yaw deviations from the goal frame and suppresses
poses older than one second. Run @autoware_goal_distance_calculator//... with
//bazel/tests:goal_distance_test after changes. Keep the test's TF publisher
independent of node startup so construction can complete; refresh timestamps
when checking live inputs. Pure geometry tests do not cover timer input transfer
or freshness behavior.

Path distance consumes the planned LaneletRoute segment IDs, indexed map input
and map-to-base_link TF. Run @autoware_path_distance_calculator//... together with
//bazel/tests:path_distance_test; qualify that transport target on both RCLCPP
and Agnocast-only with the heap hook and compatible kernel device.

## Trajectory assembly libraries and gate

@autoware_trajectory_adapter and @autoware_trajectory_concatenator are reusable
C++ providers with :runtime_dynamic_deps for SDK ownership. The concatenator
owns generated parameters from param/parameter_struct.yaml. Run each changed
module's complete //... suite and its root companion:
//bazel/tests:trajectory_adapter_test or
//bazel/tests:trajectory_concatenator_backend_test. The latter retains every
original wrapper assertion while supplying mode-aware initialization.

@autoware_trajectory_gate owns trajectory_gate_node, its component and indexed
config/launch. Run its complete //... suite with
//bazel/tests:trajectory_gate_transport_test for source changes, unknown-source
invalidation, latched status and input timeout diagnostics. These three root
companions also run with --run_under=//bazel/agnocast:with_heaphook and
--test_env=ENABLE_AGNOCAST=1 after the runtime prerequisites are prepared. Use
--config=no-agnocast for their RCLCPP gate; Fast DDS remains approval-only.

## Standalone stopping and fallback planners

The surround-obstacle checker exports its original component, executable and
generated parameters. Its complete package suite checks stop/hold/release and
object/point-cloud planning factors. Run @autoware_surround_obstacle_checker//...
with Cyclone DDS after changes.

For the in-lane MRM planner, run @autoware_in_lane_mrm_planner//... and
//bazel/tests/autoware_in_lane_mrm_planner:all. Its transport check covers both
indexed node factories, stopping candidates, profile latch/re-latch/release and
auxiliary gear/hazard commands. The rosbag tools companion covers actual
recording and report generation; see the subprocess CLI convention above.

For minimum-rule planning, run @autoware_minimum_rule_based_planner//... and
//bazel/tests/autoware_minimum_rule_based_planner:all. Keep default optimizer
debugging enabled: the live test requires optimizer-topic output, both modifier
factories, candidate identity, obstacle stopping and recovery. Its package index
owns the internally loaded optimizer and core-planning resource dependencies.
Original algorithm tests alone do not exercise the full node pipeline.

Use --config=runtime --config=no-agnocast and Cyclone DDS for those complete
package/companion gates. Qualify either planner's :transport_test again on native
Agnocast with --config=runtime --run_under=//bazel/agnocast:with_heaphook and
--test_env=ENABLE_AGNOCAST=1 after preparing its runtime prerequisites. These
focused gates do not require simulator or deployment exports.

## Collision checkers and control operators

After changes, run the affected package's complete @module//... targets with
--config=runtime --config=no-agnocast and Cyclone DDS, plus its root companion:

| Package | Companion |
| --- | --- |
| autoware_obstacle_collision_checker | //bazel/tests/collision_checkers:obstacle_runtime_test |
| autoware_spheric_collision_detector | //bazel/tests/collision_checkers:spheric_runtime_test |
| autoware_predicted_path_checker | //bazel/tests/collision_checkers:predicted_runtime_test |
| autoware_stop_mode_operator | //bazel/tests/control_operators:stop_runtime_test |
| autoware_control_command_gate | //bazel/tests/control_operators:gate_filter_test and :gate_runtime_test |
| autoware_joy_controller | //bazel/tests/control_operators:joy_runtime_test |

The collision fixtures supply TF during startup because these constructors wait
for a pose. The spheric upstream runner has zero assertions; its live 3D check
is part of the acceptance gate. The predicted-path fixture includes the actual
stop service and retained state feedback. Stop-mode checks cover route eligibility,
continuous stopped duration and feedback expiry.

For command-gate changes, also run its :gate_runtime_test with --config=runtime
--test_env=ENABLE_AGNOCAST=1 after preparing /dev/agnocast. Its fixture applies the
declared heaphook only to the native child; do not add --run_under to this Python
driver. Both executor profiles preserve the node's ROS endpoints. Focused package
checks do not require simulator or deployment exports.

The joystick index includes the pinned RCR driver install provider. Its software
gate uses all four original controller configurations and synthetic Joy inputs;
real joystick device permissions and physical mappings need hardware qualification.

For control-performance changes, run @autoware_control_performance_analysis//...
and //bazel/tests/autoware_control_performance_analysis:runtime_test with Cyclone
DDS. The mixed package has separate core/node C++ providers and generated
:cc/:cc_shared/:py interface providers. Changes to its schemas or collection
selection also run //bazel/interfaces:descriptor_test, :python_interfaces_test
and :control_performance_serialization_test. The software fixture checks known
tracking errors and recovery; vehicle accuracy requires separate measurements.

For steering estimation, run @autoware_steer_offset_estimator//... and
//bazel/tests/autoware_steer_offset_estimator:runtime_test with Cyclone DDS.
Keep steer_offset_param_path and calibration_file_path writable and distinct
from indexed source resources. The fixture uses temporary YAML files for
estimate logs and accumulated off/manual/auto calibration. Its shortened timing
thresholds qualify software behavior; use vehicle-qualified settings on hardware.

## ByteTrack image tracking

Run @autoware_bytetrack//... and //bazel/tests/autoware_bytetrack:all with
--config=runtime --config=no-agnocast and Cyclone DDS after tracker/visualizer
changes. The root core gate checks identity, low-score association, loss,
expiry and classification evidence; its live companion runs both raw and
compressed input through the indexed executables and verifies annotated images
and clean shutdown. The package index includes the compressed transport plugin
needed by the original default use_raw=false. Keep its indexed Kalman YAML in
the declared runtime closure. This tracker consumes CPU detections and does not
require TensorRT/GPU execution.

## Calibration-status classification

Run the complete module and its root companions with working GPU access:

```sh
bazel test --keep_going --config=runtime --config=no-agnocast \
  --local_test_jobs=1 --test_env=RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
  --test_output=errors @autoware_calibration_status_classifier//... \
  //bazel/tests/autoware_calibration_status_classifier:all
```

The gate includes all five original runners and a real manual-service/GPU-preview
check. The GPU fixture supplies declared models and writable copies for legacy
sample lookup/output and rejects skipped native cases. Keep these product/test
choices outside the component. Engines and diagnostic sample images must not
be written into indexed model/source inputs; callers of the current JIT API
use a writable ONNX/cache copy. Preserve distinct min/opt/max bounds when the
core expects a dynamic TensorRT input. This model emits logits: confidence
names do not imply probabilities in [0,1].

The model provider is @autoware_calibration_status_classifier_models. Resolve
its ONNX/parameters through its own ament share directory. Run
//bazel/tests:calibration_model_resources_test after changing weights/index
metadata, and update SHA256SUMS with model edits. Colcon users obtain the augmented
model package, build with --symlink-install and source the install environment.

## Traffic-light classification

Run the complete package and its root companions with Cyclone DDS and GPU access:

```sh
bazel test --keep_going --config=runtime --config=no-agnocast \
  --local_test_jobs=1 --test_env=RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
  --test_output=errors @autoware_traffic_light_classifier//... \
  //bazel/tests/autoware_traffic_light_classifier:all
```

This includes all six original runners, actual CNN/lamp inference, car/pedestrian
node profiles and both original XML launchers on HSV. For direct executable
invocation supply build_only=false and the required model/configuration inputs;
XML supplies them normally. Keep mutable JIT engines in writable caller-owned
ONNX/cache copies. Use :test_resources plus the independent model provider for
GPU core fixtures; the consumer-facing :ament_index owns the full install.
The focused view still needs image_transport plugin metadata because backend
publisher initialization invokes its class loader without a ROS node.

@autoware_traffic_light_classifier_models owns the indexed weights, labels and
recognizer parameters. Run //bazel/tests:traffic_classifier_model_resources_test
and :traffic_classifier_launch_paths_test after changing their resources or
launcher defaults. The shared path helper also serves :yolox_launch_paths_test;
run it when changing that helper or shared launch files. Colcon users build and
source the augmented model package with --symlink-install. The opt-in window-tool gate below qualifies the indexed debug command;
field recognition accuracy requires separate qualification.

### Classifier CPU and window-tool profiles

Traffic-light classification defaults to the GPU-capable, headless profile.
Select the existing color-only implementation with
`--@autoware_traffic_light_classifier//:enable_cuda=false`; both original HSV XML
launchers and the public node remain available. Its applicable original suite
is test_utils, test_traffic_light_classifier, test_color_classifier and
test_traffic_light_classifier_integration, together with the root launch_test.
Do not select the two CNN runners as CPU acceptance or substitute HSV execution
inside a GPU binary for a no-SDK configured dependency check.

OpenCV window tools are opt-in through `--config=opencv-gui`. That profile enables
the declared Qt backend and makes the GPU-capable classifier's debug executable
available. Run its actual graphical companion with an authenticated X11 DISPLAY
and XAUTHORITY; avoid another open window named inference image:

```bash
bazel test --config=runtime --config=no-agnocast --config=opencv-gui \
  //bazel/tests/autoware_traffic_light_classifier:debug_gui_test
```

Root GUI fixtures share declared-library X11 event plumbing through
//third_party/graphics_runtime:x11. Keep application-specific images, assertions
and workflows in their owning companions under bazel/tests/.

Keep routine inference headless. Run graphical checks when the window command,
GUI backend or its interaction changes; reuse unchanged matching results for
other work. A target omitted as incompatible under the default headless profile
has not passed its required graphical gate. `debug_gui_test` qualifies HSV image
cropping, color output and clean exit, while the existing model companions own
CNN/lamp GPU qualification. This profile does not enable full simulator or
OCI/OSTree/export checks.

When testing color-sensitive code, use asymmetric RGB channels and assert the
observed color. Neutral gray can validate transport and identity but cannot catch
RGB/BGR swaps. ClassifierInterface accepts RGB ROI images; normalize at image I/O
boundaries and preserve that convention across backend implementations and debug
rendering.

## Traffic-light fine detection

Run @autoware_traffic_light_fine_detector//... with
//bazel/tests/autoware_traffic_light_fine_detector:all using --config=runtime,
--config=no-agnocast and Cyclone DDS. The complete gate retains six geometry
cases and executes the original XML with real FP16 GPU inference in exact and
approximate synchronization modes. Expected IDs without a matched detection
remain zero-sized ROIs; they must not silently disappear. Recognition accuracy
requires qualified camera data beyond this synthetic flow check.

Declare @autoware_traffic_light_fine_detector_models//:ament_index and resolve
weights/labels through that package. The current JIT API needs a writable ONNX/
engine-cache copy; callers select it with model_path while labels remain indexed
inputs. Run //bazel/tests:fine_detector_model_resources_test and
:fine_detector_launch_paths_test after provider/default changes. Shared traffic
launcher edits also run :traffic_classifier_launch_paths_test and
:yolox_launch_paths_test. The traffic-light launch graph uses each model
repository's index and has no common data_path argument.

## Composed traffic-light recognition

Use @autoware_traffic_light_pipeline for the reusable recognition API and
indexed component/native executable. Its configuration accepts separate model,
label and precision inputs; source packages do not select a product profile.
The original XML resolves each model repository independently through ament.
As with other model-adjacent JIT entrypoints, use writable model copies when
invoking that XML; indexed inputs are immutable.

The root-owned traffic_light_recognition product selects the whole-image YOLOX
model and the car/pedestrian batch-six classifiers with explicit FP16 settings.
Prepare engines before activation, then run the same selected profile:

```sh
bazel run --config=runtime --config=no-agnocast \
  //bazel/runtime:traffic_light_recognition -- \
  --cache-dir /tmp/traffic-light-cache --prepare-only
bazel run --config=runtime --config=no-agnocast \
  //bazel/runtime:traffic_light_recognition -- --cache-dir /tmp/traffic-light-cache
```

Choose a writable cache root dedicated to the target GPU and SDK and permit
only one writer per cache. Within it, the product fingerprints the declared
TensorRT version, parameter file, ROI label remap and all selected ONNX/label
contents. It stages inputs under that profile identity, leaving model indexes
unchanged. GPU/driver compatibility and cache-root selection remain the caller's
responsibility; the fingerprint does not discover or qualify hardware. The
backend retains JIT generation on cache miss. This is a runnable preparation
profile, not an engine-producing Bazel action or an inference-only distribution.
The active process exposes the component's private input/output topics; connect
image, camera info, vector map and TF before expecting recognition output.

Validate all module targets and its root companion with Cyclone DDS:

```sh
bazel test --config=runtime --config=no-agnocast --local_test_jobs=1 \
  --test_env=RMW_IMPLEMENTATION=rmw_cyclonedds_cpp --test_output=errors \
  @autoware_traffic_light_pipeline//... \
  //bazel/tests/autoware_traffic_light_pipeline:all \
  //bazel/tests:pipeline_yolox_launch_paths_test \
  //bazel/tests:pipeline_classifier_launch_paths_test
```

Keep shared traffic-light utilities in
@autoware_traffic_light_utils//:shared when composing classifiers and map
recognition. For a legacy math-constant include, use
@autoware_utils//:math_constants (or @autoware_utils_math//:constants for the
current include). The broad utility facade includes compiled implementations;
adding it solely for a header can give independent component DSOs duplicate
static ownership. Keep the broader diagnostic dependency on the node that uses
it, rather than importing it into the model-classifier core.

CenterPoint bundles are provided by @autoware_lidar_centerpoint_models, under
base/, short_range/, sigma/ and tiny/. Keep each pair of ONNX files together
with its versioned ml_package.param.yaml and class-remapper parameters. The
standalone and enclosing detector launch defaults resolve these directories
through the model index. Run //bazel/tests:centerpoint_model_resources_test
after editing payloads or metadata; it uses the existing ML metadata file as
its resource check, since this repository has no deploy_metadata.yaml. Colcon
--symlink-install installs each declared bundle file as a symlink. Keep generated
engines in caller-owned writable caches.

FRNet's @autoware_lidar_frnet_models index provides OT128/QT128 weights and
sensor-specific ML metadata. The standalone model_path default uses that index;
sensor_model selects matching ONNX and metadata. Run
//bazel/tests:frnet_model_resources_test after editing them. Colcon users build
the augmented package with --symlink-install and source its environment.
Keep generated engines in caller-owned storage; precision/profile/cache policy
belongs to product composition.

TransFusion's @autoware_lidar_transfusion_models index owns its ONNX, ML shape
parameters and class-remapper parameters. Both standalone and enclosing detector
launch defaults resolve that same repository. Run
//bazel/tests:transfusion_model_resources_test after model/metadata changes.
Colcon users build the augmented package with --symlink-install. Stage mutable
engines separately; the model provider does not choose product precision/cache
policy.

## Apollo LiDAR inference

@autoware_lidar_apollo_instance_segmentation owns the original shared component,
indexed command and XML/configuration resources. Declare its :ament_index and
use the original model_16/model_64/model_128 choices; their defaults resolve
through autoware_lidar_apollo_instance_segmentation_models. The indexed command
includes the TensorRT SDK/ABI runtime launcher; do not bypass it when building
engines. Component APIs remain parameterized.

Stage an indexed ONNX into a writable caller-owned cache and pass onnx_file to
that path when using current runtime generation. Never generate an engine next
to immutable indexed weights. Product composition chooses precision and must
keep GPU/SDK/model/config compatibility in its cache identity. The root fixture
selects FP32 and demonstrates cold generation plus unchanged warm engines for
all three models; it is not a production cache manager.

For changes to the module, run all module targets and
//bazel/tests/autoware_lidar_apollo_instance_segmentation:all with
--config=runtime --config=no-agnocast and Cyclone DDS, plus
//bazel/tests:apollo_model_resources_test and //bazel/tests:apollo_launch_paths_test.
The original package has no functional C++ suite; the added CPU cases cover
feature layouts/reset and deterministic postprocessing. GPU cases run each real
XML twice and require immutable inputs, portable model paths, output headers,
empty-input rejection and clean node shutdown. These synthetic profiles qualify
integration, not recognition accuracy or other precisions.

## CenterPoint LiDAR inference

@autoware_lidar_centerpoint owns the original CUDA/native/component libraries,
indexed command and XML/configuration resources. Its :ament_index includes
@autoware_lidar_centerpoint_models//:ament_index. Keep whole bundles together:
model_path selects weights, version/precision/shape parameters and class-remapper
metadata. Use a writable staged copy or explicit caller-owned engine paths;
never generate engines inside immutable indexed resources. Product composition
chooses precision, GPU/SDK/cache identity and temporal/TF configuration.

The full gate is @autoware_lidar_centerpoint//... plus
//bazel/tests/autoware_lidar_centerpoint:all and
//bazel/tests:centerpoint_model_resources_test with --config=runtime
--config=no-agnocast and Cyclone DDS. The package-local rules retain all three
enabled original suites. Three old GPU drivers remain disabled in original CMake
and use stale APIs; they are not passing evidence. The root kernel companion
checks current sweep/voxel/features/scatter/postprocess APIs on a real GPU.
The root runtime companion selects single-frame FP16 for base, short_range,
sigma and tiny, and checks cold/warm engines, immutable inputs, headers and
clean node shutdown. Select other runtime/temporal/container profiles explicitly
when changing those paths; synthetic inputs do not qualify recognition accuracy.

## FRNet LiDAR segmentation

@autoware_lidar_frnet owns the original CUDA/native/component libraries, indexed
command and XML/configuration resources. Declare :ament_index and choose the
matching sensor_model (ot128/qt128) from autoware_lidar_frnet_models. Use complete
model and diagnostic parameters. The indexed command includes the TensorRT
SDK/ABI launcher; stage ONNX inputs in writable caller-owned storage for current
runtime engine generation. Keep precision/profile/cache policy product-owned.

Run every module target plus //bazel/tests/autoware_lidar_frnet:all and
//bazel/tests:frnet_model_resources_test with --config=runtime
--config=no-agnocast and Cyclone DDS. Original CMake has no functional suite;
root companions cover four layouts/conversion policy, parameter errors,
ego projection/cropping, known postprocessing and both actual FP16 sensor models.
The three runtime cases include original-default lookup and cold/warm XML
execution. Subscribe to compatible PointCloud2 outputs with SensorDataQoS.
Require all three channels, immutable indexed weights, unchanged warm engines
and clean node shutdown. Recognition accuracy and other runtime/profile variants
need separate selected evidence.

## TransFusion LiDAR inference

@autoware_lidar_transfusion owns the original CUDA/native/component libraries,
indexed command and XML/configuration resources. Its index carries the model
provider. Keep model_path, ML parameters and class-remapper parameters from the
same bundle; stage writable engine outputs separately. Product composition
chooses precision, profile, cache identity and temporal/TF settings. The command
uses the TensorRT SDK/ABI runtime launcher.

Run all module targets plus //bazel/tests/autoware_lidar_transfusion:all and
//bazel/tests:transfusion_model_resources_test with --config=runtime
--config=no-agnocast and Cyclone DDS. Keep both enabled original suites; three
legacy GPU drivers remain inactive in original CMake and are not passing
evidence. Current root device cases cover sweep, padded shuffle, voxel features
and proposal decoding. Preserve the shuffle's valid-source bound and full
max_size launch extent when modifying it. The runtime fixture uses enough unique
voxels for the model's minimum shape, then checks indexed defaults, cold/warm
FP16 inference, immutable inputs and clean node shutdown. Its timing peer listens
to debug/processing_time/total_ms. Synthetic flow does not qualify recognition
accuracy or other precision/temporal/container profiles.

## PTV3 LiDAR inference

PTV3 model inputs are owned by `@autoware_ptv3_models//:ament_index`
(`src/models/ptv3` for the selected local provider). Resolve its share for
`ptv3_encoder.onnx`, `ptv3_seg3d_head.onnx`, `ptv3_det3d_head.onnx` and their
ML parameter files. Use the repository's minimal ament_cmake support with colcon
`--symlink-install`, then source the install environment. Stage inputs into a
writable product-selected cache before engine preparation; keep indexed inputs
immutable. HOME-only downloads do not provide the required package index.

Native TensorRT commands that load spconv-backed plugins must pass
`runtime_libraries = ["@spconv//:runtime_library"]` to `tensorrt_cc_binary`,
with the plugin target in `data`. This declares native SDK lookup directories;
the GNU runtime is already selected by the helper. Keep preloads within the
native command and run Python ROS peers in their own environment.

`@autoware_ptv3//...` exposes the CUDA/core/component DSOs, native command and
all seven original test runners. Include its `:ament_index` for config/launch,
model and plugin resource closure. Run the complete original suite with the
model-resource test and `//bazel/tests/autoware_ptv3:all` for the native FP16
encoder/dual-head cold/warm profile. Engine cache/profile policy stays with the
root consumer. Other profiles and recognition accuracy require their own gates.

## CUDA ground segmentation

`@autoware_ground_segmentation_cuda//:ament_index` carries the original two DSOs,
component/command, config/launch and RCR's published container package. Use the
module's `//...` targets and `//bazel/tests/autoware_ground_segmentation_cuda:all`
for routine Cyclone DDS validation. The native companion also supports the
explicit enabled-Agnocast/heaphook gate recorded in the journal; check the device
from that execution environment first. Build support remains unconditional.

This component currently consumes ROS/negotiated CUDA-blackboard input. Its
compatible outputs use ROS or Agnocast according to runtime selection. Use a
ROS input publisher and matching output subscriptions when testing that contract;
a wrapper-only Agnocast input publisher does not reach the existing subscriber.
The GPU classifier must return current metadata for empty/class-empty/all-cropped
frames and recompute row_step after compaction. Preserve xyz/intensity/channel
payloads. Synthetic tests qualify software contracts, not terrain accuracy or
throughput. The existing legacy stream warning remains until a separately scoped
stream-API migration.

## PointPainting model resources

Resolve PointPainting weights and ML/remapper parameters through
`@autoware_image_projection_based_fusion_models//:ament_index`. The selected local
provider lives at `src/models/image_projection_based_fusion`. Its minimal
ament_cmake package supports colcon `--symlink-install`; source that environment
before launch. Stage weights in a writable consumer-owned cache for engine
preparation. Keep indexed inputs immutable. HOME downloads alone do not supply
the required package index.

## Clustering message-conversion SDK

Use `@autoware_euclidean_cluster//:utils_library` and `:utils_shared` when a
consumer needs only cluster-message conversion or centroid helpers. Carry
`:utils_dynamic_deps` for the canonical message/PCL owners. The original
clustering SDK and index also carry that shared helper. Each conversion function
has one owner with SONAME `libautoware_euclidean_cluster_utils.so`. Do not depend
on detector/shape-estimation implementations solely to convert messages.

## Shared perception utility exports

When composing perception SDKs that use the `autoware_utils` facade, import the
existing `@perception_utils` shared owner and its `:runtime_dynamic_deps`.
That owner exports object-recognition/interpolation and the compiled geometry,
math, debug, diagnostics, system and visualization utilities. Do not embed a
second copy of these compiled facade dependencies in another DSO in that graph.
Carry canonical ROS message and diagnostic-updater owners with the SDK. Keep
static header providers separate from shared symbol ownership.

BEVFusion uses `@autoware_bevfusion_models//:ament_index` from
`src/models/bevfusion`. It owns the LiDAR-only model, camera/LiDAR model and image
backbone together with both ML parameter sets and class remapping. Use the same
indexed-resource, colcon and writable-cache workflow described above.

## Image-projection fusion SDKs

CPU consumers use `@autoware_image_projection_based_fusion//:fusion_library`
with `:autoware_image_projection_based_fusion` and `:runtime_dynamic_deps` as
shared owners. PointPainting consumers use `:pointpainting_library`,
`:pointpainting_lib` and `:pointpainting_dynamic_deps`. Keep synthetic camera
profiles, precision selection and writable model caches in product/test targets.
The component module exposes the original tests and shipped resources.

The CPU fusion DSO owns the pinned LLVM OpenMP runtime through an always-linked
cc_import exported as a shared-library root. PointPainting imports that owner
and declares the same LLVM provider for compile-time headers. Declaring only
-fopenmp leaves Eigen without omp.h or the detector without omp_* definitions.
Check the ELF definitions when changing this boundary: omp_get_thread_num has
one definition in the CPU DSO and none in the PointPainting DSO.

## BEVFusion consumers

Use `@autoware_bevfusion//:library` with `:autoware_bevfusion_lib` and
`:runtime_dynamic_deps` for the existing shared SDK owners. Run the indexed
`autoware_bevfusion_node` SDK launcher. The voxelization translation unit uses
the direct Point2Voxel SDK provider with the same GNU C++ ABI as its CUDA, CPU
and node consumers. Model variant, concrete
camera calibration, precision, voxel profile and writable cache are consumer
settings. The component package owns its implementation, command/component
records and config/launch resources. Validate both native model modalities with
`//bazel/tests/autoware_bevfusion:runtime_test` after changing that behavior.

## StreamPETR model resources

Resolve the three StreamPETR ONNX stages and shape metadata through
`@autoware_camera_streampetr_models//:ament_index`. The provider lives at
`src/models/camera_streampetr` and supports colcon `--symlink-install`.
Its five-camera, pre-memory and post-memory dimensions are model metadata.
Concrete engine preparation, precision and writable cache policy stay with the
consumer. Keep indexed inputs immutable.

The component launch composes component defaults, model-package metadata and
node overrides in that order. Keep YAML mapping keys unique. A provider's shape
metadata alone does not establish the node's runtime parameter contract; validate
the shipped launch with its actual model revision. To select precision, workspace
or engine output paths, supply model_params overrides through node_param_path.
The component API stays parameterized and the root product chooses that policy.
Run //bazel/tests/autoware_camera_streampetr:gpu_test and :runtime_test for affected
GPU/native behavior. The latter stages inputs into a temporary writable cache;
indexed model files remain read-only.

## BEVDet model resources

Resolve the BEVDet weight and deployment version through
@autoware_tensorrt_bevdet_models//:ament_index from src/models/tensorrt_bevdet.
The source component owns its architecture/preprocessing and node parameters.
The standalone model_path and enclosing bevdet_model_path select this package's
share; override runtime engine/cache locations through the component's parameters.
The model provider supports colcon --symlink-install. Native model and SDK
compatibility require the consumer's complete gate.

BEVDet consumers use @bevdet_vendor//:library for headers/static declarations and
@bevdet_vendor for the shared implementation and four plugin registrars. Keep one
shared owner for the vendor and its registry-selected YAML/JPEG libraries.
The provider preserves the CMake default CPU JPEG path; NVJPEG is a separate
configuration requiring its own SDK provider and behavior gate. Run
//bazel/tests/bevdet_vendor:gpu_test after changing these contracts.

Validate the camera rig against the vendor engine's rank/interval profiles before
inference. The selected SDK limits valid BEV ranks to 200000..370000 and interval
counts to 8000..14000; changing calibration can leave that domain even when image
shapes stay unchanged. Keep synthetic rigs in root companions and product rigs
in the caller's configuration. Do not widen SDK profiles to hide invalid fixtures.

Run //bazel/tests/autoware_tensorrt_bevdet:helpers_test and :runtime_test for affected
component behavior, alongside the unchanged complete vendor suite. The native
test selects FP16 and debug markers in a caller parameter file, waits for all six
calibrations/images, stages a writable engine cache and checks cold/warm reuse.
Indexed model files stay immutable. The current adapter provides calibration
without per-frame odometry updates; its initialized stationary sample does not
qualify moving-vehicle temporal accuracy.
