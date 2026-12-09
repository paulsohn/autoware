# CUDA, TensorRT and model resources

[Developer guide](../DEVELOPING.md) · [Adoption plan](../PLAN.md) · [Experiment journal](../JOURNAL.md)

Use the sections relevant to the target you are changing. These are development procedures for targets with Bazel support.

- [CUDA targets and tests](#cuda-targets-and-tests)
- [TensorRT SDK and native tests](#tensorrt-sdk-and-native-tests)
- [Sparse SDK and TensorRT plugins](#sparse-sdk-and-tensorrt-plugins)
- [Model resources](#model-resources)
- [TensorRT classifier](#tensorrt-classifier)
- [YOLOX inference](#yolox-inference)
- [Negotiated and CUDA blackboard transport](#negotiated-and-cuda-blackboard-transport)

## CUDA targets and tests

The product root owns version selection from third_party/: it includes the
pinned CUDA configuration in third_party/cuda/cuda.MODULE.bazel, while .bazelrc
selects the product GPU architecture and compiler. Consumer modules declare rules_cuda and
use its toolchain extension's `cuda` repository; they must not auto-detect a host
CUDA installation or depend on metarepository labels. The current toolkit is
CUDA 13.2.2 with rules_cuda 0.4.0 and the patches selected at root, nvcc
and hermetic Clang 21.1.8
with libstdc++ 13.3.0. The default product GPU target is sm_120. Use the stock
CUDA CRT and Eigen 5.0.1.bcr.1 headers; the selected GNU configuration does not
need a libc++ policy override or the earlier CRT/invocation-trait patches.
For supported generic CUDA targets, combine --config=linux-aarch64 with
--config=jetpack-7.2.1 to select ARM/SBSA inputs and sm_110. CPU selection,
GPU architecture and emulator execution remain separate; neither config runs
an emulator or proves ARM GPU behavior. See the [cross-build scope](../PLAN.md#phase-84--gpu-cross-build-sequence).

CUDA consumers of Eigen must declare @cuda//:libcudacxx as well as their
Eigen/runtime providers. Run //third_party/cuda:eigen_test on a real GPU to
check host and device matrix/vector expressions when changing these inputs.
Header parsing alone does not establish compatibility.

CUDA preprocessing consumers of CPU concatenation templates should use
@autoware_pointcloud_preprocessor//:concatenate_headers, plus the existing
:concatenate_core_shared/:core_dynamic_deps owners. Filter nodes can use
:filter_base_headers and :diagnostics_headers with the filter-base runtime
owners. Keep narrower providers paired with their shared SDK dependencies;
using the CPU umbrella headers/runtime aggregate imports unrelated filters and
plugin initializers into a CUDA-only consumer.

For the existing CUDA-utils header target, depend on `@autoware_cuda_utils`.
Its direct CUDA runtime/CCCL providers replace the CMake-only dependency-meta
shim for the current non-LTO configuration. If LTO is introduced, inspect the
actual compile/link actions and rerun the complete affected suite before
assuming the original shim's -fno-lto effect is still satisfied.

Compile CUDA test sources with cuda_library and retain static-initializer test
registration with alwayslink. Keep the original test main in a cc_test and
link gtest without a second main. Run the complete module gate with
`bazel test --config=no-agnocast --nocache_test_results --test_output=errors @autoware_cuda_utils//...`.
The GPU test runs locally with device access (no-remote/no-sandbox/requires-gpu).
The host provides the compatible NVIDIA driver/device, not a build toolkit.
Check its XML for all 17 cases and zero skips/errors/failures; a missing-device
skip or zero registered cases is not a completed module gate.

### NVCC RDC reproducibility

RDC targets that require relocation-stable objects request
features = ["nvcc_logical_source_path"]. The root selects the rules_cuda patch
from third_party/rules_cuda; the feature is opt-in and only affects RDC
CudaCompile actions in the non-MSVC NVCC toolchain. Keep the setting on the
affected target rather than changing every C++ configuration with a global
--features option.

The qualified CUDA 13.2.2/nvcc V13.2.86 workaround combines
--objdir-as-tempdir with -Xcudafe --orig_src_path_name=<logical source_file>.
The first keeps temporary names stable; the second removes canonical checkout
paths from registration identifiers. Keep the existing per-output random seed
and distinct logical source paths. No generated binary is rewritten, and RDC
and device linking remain enabled.

The frontend option is internal, not a vendor-supported API. Requalify on any
compiler/toolchain upgrade, including distinct same-basename sources and
cross-translation-unit device calls. Linux x86_64/sm_120 execution and
x86-to-AArch64/sm_110 compile/device-link relocation are qualified. Do not infer
Windows/MSVC or ARM GPU execution coverage. Run the complete affected consumer suite
and //third_party/cuda:eigen_test plus :rdc_test on the real GPU.

For the GPU-free relocation check, capture the fixture's declared actions and
replay them under new physical roots. Starlark defines the actions; the Python
checker exercises those compiler commands and inspects the untouched outputs.
It requires an existing fixture build and a symbol reader such as the selected
LLVM toolchain's llvm-nm (pass --nm), or nm on PATH. For cross actions, run the
checker natively and preserve the target inputs before switching configurations.
Bazel's active execroot can prune ARM-only external links during a native build.
A temporary input view may link external to the materialized output-base external
repositories, bazel-out to the actual outputs, and the queried source paths to
their checkout. Keep the captured action arguments unchanged; see the
[qualified cross replay](../JOURNAL.md#phase-841-cuda-cross). Its output directory must
not exist. Run no concurrent Bazel invocation that changes the execution tree.

```sh
bazel build --config=runtime --config=no-agnocast //third_party/cuda:rdc_test_kernels
cuda_execroot="$(bazel info execution_root)"
bazel aquery --config=runtime --config=no-agnocast \
  --output=jsonproto --include_artifacts=false \
  'mnemonic("Cuda.*", //third_party/cuda:rdc_test_kernels)' > /tmp/cuda-rdc-actions.json
bazel run --config=runtime --config=no-agnocast //third_party/cuda:check_relocation -- \
  --actions=/tmp/cuda-rdc-actions.json --execroot="$cuda_execroot" \
  --output=/tmp/cuda-rdc-relocation
```

Require four compile objects and two device-link objects to differ in the
negative control and to match with the feature enabled, with distinct
registration identities for the two same-named sources. This is a compiler
regression check; product archive/OCI/OSTree identity remains a separate gate.
See the [qualification](../JOURNAL.md#phase-9223-nvcc-correction).

### CUDA point-cloud preprocessing

Build all five indexed commands, both public DSOs and original suites through
@autoware_cuda_pointcloud_preprocessor//.... The module indexes the CPU
preprocessor's YAML resources used by its original XML launchers. Use complete
vehicle/sensor parameters; the demo preprocessor YAML needs an explicit
crop_box.negative array matching the crop-box arrays. Keep concrete vehicle
policy in product configuration.

For a preprocessing change, run the complete original suite and
//bazel/tests/autoware_cuda_pointcloud_preprocessor:all with --config=runtime
--config=no-agnocast and Cyclone DDS. The five XML profiles check filtering,
parameter updates, headers and child-process shutdown; a launch parent's zero
exit code alone does not prove clean node exit. Run the transport_test target
with ENABLE_AGNOCAST=1 and --run_under=//bazel/agnocast:with_heaphook when changing
its wrapper/CUDA transport path. Prepare /dev/agnocast first. Its wrapper-aware
PointCloud2 peer matches the existing compatible Agnocast output; a native-only
CUDA-blackboard subscriber is not an Agnocast message peer.

## TensorRT SDK and native tests

Consumers declare `@tensorrt` for the selected headers/shared libraries and the
CUDA runtime explicitly. `third_party/tensorrt/pins.bzl` catalogs releases first,
then each release's supported target artifacts. Select a release independently
of the target CPU with `--@tensorrt//:version=<version>`:

| Release | Supported target CPU | Pinned package version |
| --- | --- | --- |
| 10.16.1.11 | x86_64 | 10.16.1.11-1+cuda13.2 |
| 10.16.2.10 | aarch64 | 10.16.2.10-1+cuda13.2 |

Root policy selects 10.16.1.11 by default. `--config=jetpack-7.2.1` selects
10.16.2.10 and sm_110; combine it with `--config=linux-aarch64` for that target.
A CPU profile alone never changes the TensorRT release. Unsupported release/CPU
pairs and unknown releases fail analysis; no SDK version fallback is applied.
Product engine-profile metadata follows the same release selection. Components
use the public @tensorrt//:tensorrt and runtime/helper APIs; do not select an
architecture-specific SDK repository or pass architecture options in component
BUILD files. Root selects the release/platform; the provider resolves the
artifact. Source version checks use the selected SDK headers' `NV_TENSORRT_*`
macros, rather than a separately maintained Bazel compile definition.

To support another architecture for a cataloged release, add its checksum-pinned
artifact entry and expose its repository in the TensorRT module's `use_repo`.
Use an explicit CPU suffix in artifact repository names, including x86_64.
Repository creation and SDK selection derive from the catalog; no new CPU-to-version
mapping is needed. Qualify the affected complete provider/consumer suites before
advertising support. Package availability alone is not qualification. ARM support
currently covers API/build/link inputs; GPU behavior is qualified natively.
Vendor headers are system includes, leaving package warnings intact. See
[SDK evidence](../JOURNAL.md#phase-842-tensorrt-provider) and the
[version-catalog experiment](../JOURNAL.md#tensorrt-version-catalog).
Keep CMake-only finder logic out of Bazel when direct headers/libraries/version
providers satisfy the actual consumer.

For native GTest targets that build engines, load `tensorrt_cc_test` from
`@tensorrt//:defs.bzl`. The helper supports source,
dependency/dynamic-dependency, data, local-definition and extra-tag inputs; its native
binary uses the SDK-owned runtime launcher. Declare model fixtures with data and
rootpath definitions. The launcher resolves runtime anchors through runfiles,
adds the SDK/GNU directories for bare-name builder dlopen, preloads the selected
GNU libstdc++ so vendor RTTI and internal exceptions bind the GNU C++ ABI, and
preserves native GTest XML/exit status. Native applications and vendor libraries
use the same root-selected GNU provider. Never link builder-resource libraries directly; their
SONAMEs intentionally prohibit that use. The helper's runtime data includes
pinned GNU runtimes and the builder resources, not incidental host SDK installs. A
caller-owned fixture executable can be supplied through run_under; it receives
the native command after SDK runtime setup. Keep application fixture preparation
under bazel/tests/, and set timeout="long" for genuine multi-minute model builds.
The wrapper must preserve native exit/XML results and keep engine-cache outputs
in writable temporary storage.

Declare an indexed plugin DSO in its owner's ament_index(libraries=...), even
when register_ament_files also exposes it under share/. The library declaration
collects transitive shared runtime inputs; a data-file registration alone does
not. Assert that the requested plugin loads, since successful model execution
can miss a plugin-load error when that graph does not require it.

Pass env to tensorrt_cc_test when a native fixture needs declared environment
values. The SDK runner preserves them while prepending its selected runtime
library directories. Keep fixture-specific resource assumptions with the caller.

Use $(rlocationpath ...) or $(rlocationpaths ...) for arguments consumed by
Python Runfiles.Rlocation; external $(rootpath ...) values may begin with ../
and are not normalized runfiles keys. Native rootpath arguments still suit
callers that consume ordinary filesystem paths relative to the runfiles root.

Keep allocator and vendor preloads confined to their intended native process.
Run ROS probes as separate declared Python binaries without inherited LD_PRELOAD,
while retaining SDK setup for native children. This keeps native process setup
from implicitly changing every Python extension's loading environment.

Use tensorrt_cc_binary from the same defs.bzl for a standalone native preparation
tool needing that SDK/ABI runtime environment. It forwards command-line arguments
and exit status without assuming GTest XML is present. Declare model/provider
resources in the product's data; dependency helpers must not select Autoware models.

Run `bazel test --config=no-agnocast --nocache_test_results --test_output=errors @autoware_tensorrt_common//...` on a provisioned GPU host.
Check XML for all 13 cases with no skips. The separate CUDA-utils regression
remains all 17 cases. Root SDK selection, GPU code generation and driver
prerequisites follow the preceding CUDA convention. Ordinary applications need
the equivalent declared runtime/resource loading contract; a successful link
alone does not prove engine-building runtime closure.

For shape geometry consumers, depend on
`@autoware_shape_estimation//:shape_estimator_library` and link
`:shape_estimator_runtime_dynamic_deps`. This provider excludes the TensorRT
implementation and node. The node's `--@autoware_shape_estimation//:enable_cuda=false`
flag selects its CPU-only capability and plain native command. The default GPU
command uses the declared SDK launcher through the package's binary factory;
the public target and indexed basename stay the same. Explicitly published
TensorRT targets remain available, so a recursive module build still includes
those separate leaves. Model paths, precision and batch selection remain
caller/product parameters.

Include //bazel/tests:shape_estimation_gpu_command_test with the GPU module's
complete original/geometry/learned gate. For CPU, select its index, command,
original runner, geometry peer and :shape_estimation_cpu_command_test explicitly
with enable_cuda=false. Learned one-shot preparation uses
model_params.use_ml_shape_estimator=true and model_params.build_only=true;
keep its adjacent engine in a private writable model copy. The command tests
qualify cold/warm preparation and live CPU startup/shutdown. Numeric fixture
models establish protocol behavior, not trained-model accuracy.

SIMPL also exposes --@autoware_simpl_prediction//:enable_cuda=false. This selects
its CMake-compatible helper-only library and complete original suite; it does
not provide a CPU prediction node. GPU sources/headers, SDK implementations,
node records/executables and model resources are absent from that configured
public closure. The default true profile retains the actual TensorRT node and
its indexed model provider. Select capabilities explicitly rather than probing
host SDK installation; inspect the public library/index/test closure when
asserting a no-SDK profile. A Bzlmod declaration is not itself a linked runtime
implementation. [Acceptance evidence](../JOURNAL.md#phase-9202-simpl-cpu).

### Common-library engine cache

Pass an explicit engine_path to TrtCommonConfig when ONNX resources are indexed
or read-only. Provision a separate writable parent directory first. The common
library writes the engine and layer JSON there; it does not create that parent.
Keep model inputs and derived cache files in separate locations.

Select different cache paths for different ONNX/weights revisions, TensorRT/GPU
profiles, precision, optimization shapes, plugins and calibration settings/inputs.
The current loader checks its SDK header and declared IO/shape profiles; it does
not compare model contents or every builder option. Reusing a path for a changed,
same-shaped model can silently reuse the old engine. Product configuration owns
that identity; the common library does not choose a content-addressed cache
automatically. Concrete product profiles may provide that selection.

By default TrtCommon retains build-on-miss behavior: a short version header
triggers rebuilding, while a matching header with an invalid serialized body is
rejected. To prohibit generation, set the final TrtCommonConfig argument
allow_engine_build=false and supply an engine_path. This mode restores the plan
without initializing builder/network/parser or reading ONNX; getBuilderConfig()
and getNetwork() return nullptr. setup() checks declared IO/profiles against the
restored engine and never rebuilds on mismatch. Missing, truncated or incompatible
engines fail explicitly. Model/GPU/SDK/profile identity is still caller-owned.
Use one writer per cache key: these checks do not make publication atomic or
coordinate parallel builders. Validate changes with the full original common suite plus the added
runtime-cache gate on a real GPU:

```sh
bazel test --config=runtime --config=no-agnocast --local_test_jobs=1 \
  --nocache_test_results --test_output=errors \
  @autoware_tensorrt_common//... //bazel/tests:tensorrt_runtime_cache_test
```

For Diffusion Planner, pass model.engine_cache_directory to select a writable
cache separately from model.base_model_directory. Both TensorRT model forms
forward it to the common loader; the node creates the cache directory and reloads
models when that parameter changes. An empty value preserves legacy model-adjacent
outputs. The indexed standalone launch supplies a development cache argument;
product profiles must choose the model/GPU/SDK/profile-specific cache identity
and must not infer compatibility from a matching filename alone.

### Diffusion optional ONNX Runtime backends

Build the optional library capability explicitly with
--@autoware_diffusion_planner//:enable_onnxruntime=true; select ort_cpu, ort_cuda or
ort_tensorrt through model.backend in product configuration. The default compiled
capability is false and the runtime backend default remains native tensorrt.
ort_cpu selects an execution provider within the controlled SDK; it is not a
CUDA/TensorRT-free build of this component. Precision/model/cache policy remains
product-owned. See the [SDK consumer contract](../../../third_party/onnxruntime/README.md).

Changes to this capability must cover selected implementation, definition,
SDK/runtime inputs, public executable and installed component index together.
Use onnxruntime_cc_binary for the public command, native_runner for native test
companions, and runtime_files in ament_index.lib_data for external component
loading. Do not rely on py_binary.args or the standalone executable's preload to
prepare another process. Keep CUDA stub paths out of runtime loader directories.

Run the complete enabled consumer gate sequentially; routine resource limits
remain in user.bazelrc:

```sh
bazel test --config=runtime --config=no-agnocast --local_test_jobs=1 \
  --@autoware_diffusion_planner//:enable_onnxruntime=true --test_output=errors \
  @onnxruntime//... @autoware_diffusion_planner//... \
  //bazel/tests/autoware_diffusion_planner/... \
  //bazel/tests:diffusion_planner_launch_paths_test \
  //bazel/tests:diffusion_planner_model_resources_test
```

Also run the required default-false original/runtime/entrypoint/resource gate
when changing feature selection or launchers. Intentionally incompatible optional
companions do not replace their separately required enabled-profile acceptance.
A module declaration in Bzlmod alone does not mean its SDK implementation is
selected by a target; inspect configured inputs when claiming it is absent.

build_only verifies loading/initialization for the chosen backend, whose engine
work may be lazy. Require real-model stage profiling plus the full planner
behavior suite to qualify inference. Keep numerical profile diagnostics distinct
from accuracy claims, and retain native-engine-count checks only where that
backend promises those files. See [experiment evidence](../JOURNAL.md#phase-9202-diffusion-ort).

### Engine compilation policy

Keep Universe components parameterized: they own preparation/inference APIs,
model-specific preprocessing/calibration mechanics and supported-option checks.
Product composition under bazel/ or autoware_launch and above owns concrete
model/precision/calibration/optimization choices, compatibility requirements and
engine/cache identity. Component CLI/YAML defaults are development conveniences,
not a qualified product profile. Pass the selected compilation settings explicitly
in product-owned preparation invocations; local device index and writable cache
location remain invocation/runtime inputs. SDK/toolchain mechanics stay in
third_party/, with version selection at the root.

The existing yolox_prepare target is a model-indexed runnable tool, not a pinned
product profile or an engine-producing build action. Do not infer product
qualification from its component defaults. Engine preparation may run on the
target device before activation; it need not be an action in the Bazel build.
Current generation/prepared-only APIs retain their documented behavior below.
Deployment-injected ONNX inputs follow the
[on-device preparation policy](#deployment-injected-onnx-models).

### Deployment-injected ONNX models

When a deployment supplies an ONNX model after software construction, use
runtime/on-device engine generation from that selected model and its external
weights. Do not reuse a bundled/default-model engine, or treat the injected
model as a retroactive input to an earlier Bazel engine action. This is the
policy for the injected-model profile; a fixed-model engine-producing action
would need its own declared inputs and qualification.

Product composition selects the model/profile and a writable cache outside
read-only indexed assets. Prepare before activation where a preparation command
is available, then pass its exact output to prepared-only inference. Existing
YOLOX inference defaults remain prepared-only; runtime preparation does not mean
turning build-on-miss back on in that node. Other consumers can use their existing
qualified runtime generation path before being declared ready. Validate the
consumer's IO, preprocessing and supported precision/SDK contract as well;
injection does not qualify an otherwise unsupported model/profile.

Bind cache identity to the selected ONNX/external-weight digests, TensorRT and
plugin versions, GPU profile, precision, shapes, calibration inputs and builder
settings. Reuse a runtime-generated cached engine only for that exact qualified
identity.
The [common loader](#common-library-engine-cache) does not automatically verify
model contents or every builder option, so unchanged filenames or IO shapes are
insufficient. Product configuration must select a new cache identity or regenerate
when those inputs change. Missing inputs and preparation failures fail readiness.
The existing prepare tool is built by Bazel; the engine it produces at runtime
is not thereby an engine-producing Bazel action.

See the [asset-switching proposal](../../../assets/README.md#injected-model-and-engine-preparation)
for deployment assembly ownership. No generic switching backend or automatic
engine/cache identity service is implied by this convention.

### YOLOX model inputs and engine caches

Set the YOLOX engine_path node parameter (or the same argument in its three
single-node launch files) to a provisioned, profile-qualified cache filename.
An empty value preserves legacy model-adjacent output and is unsuitable for
immutable model resources. Resolve model/label/color-map inputs through their
own model package's ament index. For example, a composed node can use:

```xml
<param name="model_path" value="$(find-pkg-share autoware_tensorrt_yolox_models)/yolox_s_car_ped_tl_detector_960_960_batch_1.onnx"/>
<param name="engine_path" value="$(var yolox_engine_path)" type="str"/>
```

Apply the common-library cache identity rules above. Engine and layer JSON use
that cache stem. Generated calibration tables use its algorithm-specific
EntropyV2-/MinMax-/Legacy-calibration.table suffix; generated Legacy histograms
use histogram.table. Readers prefer the generated cache, then the supplied table
beside the ONNX. Writers only use the output path. Provided tables stay immutable
in their model repository; a matching filename does not guarantee SDK compatibility.

Prepare the engine on the target GPU before starting inference. The source-owned
prepare_engine CLI shares the detector's model/profile/calibration setup without
initializing a ROS node or executor. The root yolox_prepare product adds the indexed
model provider. Create a writable output directory and use a qualified cache key:

```sh
mkdir -p /tmp/yolox-engine-cache
bazel run --config=runtime --config=no-agnocast //bazel/runtime:yolox_prepare -- \
  --model-package autoware_tensorrt_yolox_models \
  --model yolox_s_car_ped_tl_detector_960_960_batch_1.onnx \
  --engine /tmp/yolox-engine-cache/traffic-light-trt10.16-sm120-fp16.engine \
  --precision fp16 --builder-optimization-level 3
```

Use --help for precision, calibration and builder-level flags. --model accepts
an explicit path without --model-package; with a package it is relative to that
package's share directory. The CLI reuses an existing compatible engine, so select
a new output key when inputs/settings change. It requires a supported GPU/driver,
not merely a CUDA compiler; it is a bazel run tool, not an engine-producing action.

TrtYoloXNode and its three single-node launchers default to
allow_engine_build=false. Supply the same engine_path, matching labels/remaps and
normal inference parameters. ONNX and calibration inputs are not read in this
mode; model_path can be empty in a composed node with an explicit engine_path.
A missing/incompatible plan fails startup without attempting compilation. Prepared
engines can be read-only; raw output class count must match the configured labels.
For development, explicitly set allow_engine_build=true to retain build-on-miss.
Legacy build_only=true still permits generation and shuts down the ROS context;
it remains compatible but the standalone CLI is the normal preparation interface.
Direct TrtYoloXDetector C++ callers retain allow_engine_build=true by default for
compatibility and must set false for prepared-only use.

The shared libraries still link the parser/build code and the declared SDK data
still includes builder resources. Functional ONNX-free loading does not establish
an inference-only binary/package closure; retain these SDK resources until a
separate packaging task demonstrates that they can be removed.

The validated profiles are traffic-light FP16, published segmentation INT8 with
clip_value=6, and fresh segmentation MinMax calibration as a functional smoke
check. Single-image calibration is not production accuracy qualification. Fresh
traffic-light INT8 calibration fails at the default builder optimization level 3
on the pinned 10.16/Blackwell profile. Its explicit error regression must be
reviewed when SDK/model/GPU inputs change. An opt-in workaround is validated:
set builder_optimization_level=0 with precision=int8, calibration_algorithm=MinMax
and clip_value=0. Supply a calibration image list for initial generation, or a
compatible supplied/generated table. The detector and TrtYoloXNode accept levels
0..5, default 3. With the three provided single-node launchers, pass the
builder_optimization_level launch argument explicitly; it overrides the YAML value.
The optional setting is also declared in the package's parameter schemas.

Choose a different engine cache key for each optimization level. Level 0 disables
dynamic kernel generation and may worsen inference performance; it is a workaround
for the qualified profile, not a new default or production performance claim.
To revisit the failure/setting independently of Autoware implementation code,
explicitly run //bazel/tests:yolox_sdk_compiler_test. This manual diagnostic saves
engines, calibration tables and detailed level-0 tensor formats under its test
outputs. It is not a routine wildcard test or an inference-performance benchmark.
Run the full original module/consumer suites and added cache gate from the
[YOLOX journal](../JOURNAL.md#2026-11-23-phase-652--yolox-engine-paths-and-calibration-inputoutput-separation).

## Sparse SDK and TensorRT plugins

The pinned spconv 2.3.8/cumm 0.5.3 SDK exposes GNU C++ containers. Depend on
@spconv directly from ordinary cc_library/cc_shared_library/cc_test targets.
The root selects libstdc++ 13.3.0; the raw SDK target rejects unqualified
standard-library configurations during analysis. The SDK and application share
TensorView objects and exceptions directly, including Point2Voxel. No private
platform transition or C adapter is needed. Retain the qualified TensorView
Clang lambda patch: it addresses compiler parsing independently of the standard
library. Run @spconv//... when changing this boundary.

Native consumers load @autoware_tensorrt_plugins//:plugins as runtime data through
dlopen, as TrtCommon does. Check the TensorRT versioned interfaces and retain
plugin registration/lifetime tests. Do not call the registry's loadLibrary API
on this self-registering plugin DLL.

For a native TensorRT test requiring this plugin, declare the DLL in data.
The tensorrt_cc_test helper selects the same source-built GNU runtime used by
the rest of the application. It does not search a host GCC installation. Run
the complete package and added interop gates sequentially on a supported GPU:

```sh
bazel test --config=no-agnocast --nocache_test_results --test_output=errors @spconv//... @autoware_tensorrt_plugins//...
bazel test --config=no-agnocast --nocache_test_results --test_output=errors //bazel/tests:tensorrt_plugins_test
```

The original suite has eighteen cases; the added suite has two, covering all
eleven creator names and an actual serialized Argsort engine. These do not
establish numerical coverage for every sparse plugin or ARM compatibility.

## Model resources

Keep local model repository paths stable under src/models/ without version-only
directories. Pin the selected version through the repository revision and
metadata; resolve runtime inputs through its package share. A checkout at
src/models/vad can select v0.1 without adding v0.1 to source or indexed paths.

src/models/tensorrt_yolox owns module/package autoware_tensorrt_yolox_models.
Its :models filegroup exposes weights/metadata and :ament_index registers their
original filenames in its own share directory. Runtime consumers declare that
index and resolve it through ament_index or $(find-pkg-share autoware_tensorrt_yolox_models); do not construct source-checkout or HOME paths.
Test consumers copy ONNX files to writable temporary storage for engine caches.

Install Git LFS before checkout and materialize its objects before building.
The parent repository uses its own normal remote LFS storage, retaining the
upstream nested .gitattributes. Model edits require updated SHA256SUMS and
associated metadata; push LFS objects together with the Git changes. Do not
redirect the whole repository to the upstream Hugging Face LFS endpoint, which
cannot receive this project's edited weights. MODEL_PROVENANCE.md inside the
model repository records its immutable import revision.

Run //bazel/tests:yolox_model_resources_test to check all five payload hashes and
a relocated standalone index. Colcon users build the model package with
--symlink-install and source its install/setup.bash; the model files remain
symlinks. Upstream HF refs alone lack the added package/build metadata.
The repositories/ and ansible/ reference downloads are not runtime resource providers.
Other model repositories are adopted at their actual consumer boundaries.

Apollo's three HDL-64/VLP-16/VLS-128 weights live in the indexed package
@autoware_lidar_apollo_instance_segmentation_models. Its standalone launcher
selects the original model/base-name choices through that package, with no
common data_path/HOME fallback. Run //bazel/tests:apollo_model_resources_test
for materialization/hash and isolated-index checks. As with other model
repositories, colcon users build the augmented package and source its index;
engine caches belong in writable caller-owned storage.

The five affected YOLOX launcher files use the indexed package exclusively;
run //bazel/tests:yolox_launch_paths_test after changing their defaults or
runtime dependencies. It resolves actual launch substitutions and checks the
two launcher manifests. Remaining model families retain their migration work;
this test does not launch the full perception stack.

The YabLoc repository at src/models/yabloc_pose_initializer similarly owns
module/package autoware_yabloc_pose_initializer_models. Its indexed
saved_model/model_float32.onnx is the pose initializer's CPU OpenCV DNN input;
:models retains both original formats and metadata. Run
//bazel/tests:yabloc_model_resources_test for hashes and relocation. The retained
TensorFlow file is not the selected runtime format. The initializer's ament
index depends on the model index; its launch default uses that package's share
path. Run //bazel/tests:yabloc_pose_initializer_test and
//bazel/tests:yabloc_launch_paths_test after changing its inference/service or
resource defaults. The shared models/test_launch_paths.py serves both YabLoc and
YOLOX launch-path targets, including nested model directories.

## TensorRT classifier

Use @autoware_tensorrt_classifier//:autoware_tensorrt_classifier_library for C++
headers/link inputs and :autoware_tensorrt_classifier for dynamic_deps; its index
contains the classifier and GPU preprocessing libraries. CPU preprocessing uses
the pinned LLVM OpenMP archive. Supply model paths as declared runtime inputs,
with writable engine-cache copies for tests.

Run //bazel/tests:tensorrt_classifier_test with --config=no-agnocast on a supported
GPU. All five cases must pass; the fixture generator beside the test reproduces
the tiny checked-in ONNX model. doInference currently always selects CPU
preprocessing, including with cuda=true; direct CUDA preprocessing is a separate
entry point with RGB/default-normalization behavior. The test checks both
contracts independently, not parity or INT8 accuracy.

## YOLOX inference

Use @autoware_tensorrt_yolox//:autoware_tensorrt_yolox_library and its matching
shared provider; node_library/node_component own the ROS component. The package
index registers both original executables/components, configuration, launch
files and the original test image. Declare the debug-message :cc_shared provider
when using its debug publishers: static generated code alone does not supply
ROS's dlopen typesupport closure. Tests linking image_transport also need its
indexed plugin resources, composed by the YOLOX package index.

Run the whole original suite on a supported GPU with materialized model data:

```sh
bazel test --config=runtime --config=no-agnocast --local_test_jobs=1 --test_output=errors @autoware_tensorrt_yolox//... //bazel/tests:yolox_detector_test //bazel/tests:yolox_node_test
bazel test --config=runtime --config=no-agnocast --test_output=errors //bazel/tests:yolox_fixture_adapter_test
```

Expect ten label cases, three detector cases and one ROS-node case with zero
skips. The root fixture adapter copies declared ONNX/metadata resources into
temporary storage and sets the original suites' model-directory override. The
separate adapter test ensures skipped/empty native results fail the gate. The
real-model tests use FP16; they do not establish INT8 calibration accuracy.

Both installed commands own their declared TensorRT/GNU startup through the SDK
launcher. Use their public targets or indexed names; generated native targets
are build helpers. Keep command identity and component registration aligned
when changing a launcher. A test-only SDK wrapper around an in-process node
does not qualify the installed program.

Include //bazel/tests:yolox_node_command_test and
:yolox_single_image_save_test in the module gate after command changes, retaining
:yolox_runtime_cache_test and the explicit :yolox_sdk_compiler_test. The node
command checks cold/warm preparation. The single-image command's headless mode
requires save_image=true; its legacy adjacent engine needs a writable private
model copy, preserving indexed inputs.

For its default window mode, repeat the affected module gate with
--config=opencv-gui and add //bazel/tests:yolox_single_image_gui_test, using an
authenticated X11 display. This check omits save_image, sends q to the real
window and checks image output and clean exit. Keep routine inference headless
and reuse unchanged matching graphical results.

## Negotiated and CUDA blackboard transport

The negotiated library and examples use native rclcpp and need no GPU. Run all
library cases with @negotiated//... and all original example launch/standalone
contracts with //bazel/tests:negotiated_examples_tests, using --config=no-agnocast
and serialized tests. The example module owns its executable/ament records;
added behavior adapters remain under bazel/tests/negotiated_examples/.

CUDA blackboard requires an actual compatible GPU/driver for its GPU cases.
It compiles Agnocast support unconditionally; the compatible publisher and async
worker select their backend at runtime. Its original demo components remain
native rclcpp components. Preserve the single shared blackboard library so
components in the same process see the same GPU buffer registry.

Run the complete module and added payload/component checks sequentially:

```sh
bazel test --config=no-agnocast --local_test_jobs=1 --nocache_test_results \
  --test_output=errors @cuda_blackboard//:unit_tests \
  //bazel/tests:cuda_blackboard_payload_test //bazel/tests:cuda_blackboard_component_test
bazel test --local_test_jobs=1 --nocache_test_results --test_output=errors \
  --run_under=//bazel/agnocast:with_heaphook --test_env=AGNOCAST_BRIDGE_MODE=off \
  @cuda_blackboard//:agnocast_tests //bazel/tests:cuda_blackboard_payload_test
```

The worker-announcement unit case explicitly sets ENABLE_AGNOCAST=1. Enabled
transport needs the loaded compatible module/device and heap hook; these direct
transport tests disable the bridge, so they do not establish bridge behavior.
Do not apply the heap-hook runner to targets without its declared runtime data.
Check XML for all eight original cases, three enabled repeats, three added
payload cases per backend and two component cases, without skips. The component
test invokes the original image launch and validates exact pixels, frame and
stamp. The payload test checks image/cloud device round trips and a separate
process receiving the async publisher's image through the selected backend.
