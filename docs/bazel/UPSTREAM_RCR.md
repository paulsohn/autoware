# Findings for the ROS Central Registry

This document collects demonstrated findings that may help the ROS Central
Registry. Add an entry only when it includes a minimal reproducer or exact target,
the observed result, the confirmed cause, and a proposed upstream action.

For each finding, record:

- RCR module and version;
- Bazel version, platform, and relevant flags;
- minimal command or target that reproduces it;
- symptom, confirmed cause, and local experiment;
- whether current upstream still exhibits it;
- suggested issue, documentation change, test, or patch.

## Findings

### Native Python bootstrap quoting resolved by rules_python 2.5.1

- [x] Associate with merged
  [rules_python PR #4386](https://github.com/bazel-contrib/rules_python/pull/4386).

The native launcher in rules_python 2.4.5 split interpreter/runfiles paths
containing spaces. The original
[relocation experiment](JOURNAL.md#2026-11-23-phase-76--native-python-bootstrap-path-quoting)
uses the packaged interpreter, explicit and automatic runfiles discovery, and
two symlink hops. Its three execution subcases established the need for the
local three-line quoting patch.

Reviewed 2026-11-30: the published
[2.5.1 template](https://github.com/bazel-contrib/rules_python/blob/2.5.1/python/private/stage1_bootstrap_template.sh)
contains all three corrections. Version 2.4.6 still has the unquoted calls.
Select 2.5.1 at root and remove the patch and its dedicated
third_party/rules_python regression package. PR #4386 includes upstream path and
symlink regression coverage. Correct the two local Autoware modules requesting nonexistent
rules_python 0.0.0 to the published 2.4.5 minimum, so no override is required.
This retires the local bootstrap workaround package, not the independent
rosdistro executable-registration patches. On 2026-12-01 the developer reports
the complete 19-runner runtime, ROS, interface and scientific-Python consumer
gate passing locally with runtime and no-agnocast configurations, using Cyclone
DDS.
See the [upgrade and consumer verification](JOURNAL.md#rules-python-251).

### Clang omits required libstdc++ exception-pointer ABI exports

- [x] Associate the compiler defect with [LLVM PR 226572](https://github.com/llvm/llvm-project/pull/226572).
- [ ] Associate an upstream RCR libsupc++ build workaround or seed compiler update.

Verified 2026-11-29 with llvm 0.8.25.rcr.0, Clang 21.1.8, libstdc++ 13.3.0,
Bazel 9.3.2 and Linux x86_64/glibc 2.34. The Python CPU-wheel gate
`@python_ml//:runtime_test` cannot load llvmlite 0.50.0 because
exception_ptr's complete copy constructor C1 is absent at CXXABI_1.3.3;
`nm -D` confirms its C2 variant is present. Its maximum GLIBCXX requirement is
3.4.22, so checking version ceilings alone misses this export defect.

GCC's eh_ptr.cc marks historical inline exception_ptr members used. The pinned
Clang's default constructor aliasing drops their C1/D1 symbols despite that
attribute. A header-free three-member reproducer emits only C2/D2 by default
and all six complete/base variants with `-Xclang -mno-constructor-aliases`.
[Exact commands and current gate](JOURNAL.md#phase-916-exception-ptr-abi).
The compiler PR merged 2026-09-30 as 7d812d2b8aad397ed65a664ca2304500ba311b3f
(status checked via API); the selected compiler still reproduces the defect.
Current hermetic-llvm main has no constructor-alias disabling workaround.

Proposed action: retain used constructor/destructor compatibility exports through
a corrected seed compiler or scope alias disabling to libsupc++ objects. The
[local patch](../../third_party/llvm/patches/gnu_exception_ptr_abi.patch) uses the
latter. All four generic runtime/Python runners pass after rebuilding, including
Numba JIT and the target/build-tool complete-object export checks. This is local
verification, not an upstream acceptance claim. Keep the process-map check so a
host GNU runtime cannot conceal missing exports.


### Clang-built libstdc++ filesystem merges the two string ABIs

- [x] Associate the confirmed compiler defect with [LLVM PR 233862](https://github.com/llvm/llvm-project/pull/233862).
- [ ] Associate an RCR seed-compiler correction or runtime-source workaround.

Verified 2026-11-28 with llvm 0.8.25.rcr.0, Clang 21.1.8, source-built
libstdc++ 13.3.0 and Bazel 9.3.2 on Linux x86_64/glibc 2.34. Local workaround:
[gnu_filesystem_abi.patch](../../third_party/llvm/patches/gnu_filesystem_abi.patch).

`@qtbase//:core_sync_headers` crashes in `syncqt` with SIGSEGV. GDB reaches
`path::_List` copying from `recursive_directory_iterator`. The same executable
also crashes outside the sandbox on a directory containing one tiny header,
but succeeds with the host GNU runtime as a diagnostic comparison. The loaded
library is the declared pinned provider; neither sandbox permissions nor missing
runfiles cause this failure.

The GCC source declares `_Dir` in `std::filesystem::__cxx11`, then defines it
through `struct fs::_Dir`. Clang drops that inline namespace from the qualified
definition. `nm -C` on both `fs_dir.pic.o` and `cow-fs_dir.pic.o` shows identical
weak `_Dir::advance` symbols, despite their incompatible string/path layouts.
The linker can therefore select the wrong implementation inside one libstdc++.
This is not a process loading two different C++ runtimes.

Keep both ABIs and explicitly qualify the class definition through an alias for
`std::filesystem::__cxx11` when `_GLIBCXX_USE_CXX11_ABI` is true, otherwise the
existing `std::filesystem`. Register this source patch for GCC 13.3.0 in the
LLVM extension. Afterward, object inspection shows distinct ABI symbols.
The generic fixture traverses its declared runtime directory using both iterator
types in application and execution configurations; its build-tool invocation
reproduced the crash before the workaround and passes with it.

```sh
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --config=runtime --config=no-agnocast --test_output=errors \
  //third_party/runtime:all
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel build --config=runtime --config=no-agnocast \
  @qtbase//:core_sync_headers
```

Both commands pass with the workaround; the complete five-runner generic
runtime/graphics gate also passes. The selected core, enabled Agnocast and
SDK/GPU/model-consumer gates pass in the
[same runtime experiment](JOURNAL.md#unified-gnu-runtime); full simulator,
deployment and ARM qualification are outside that gate.

Upstream checked 2026-11-28: PR 233862 specifically diagnoses this libstdc++
filesystem collision and corrects Clang's semantic declaration context. It
merged on 2026-11-03 as `06d9b37f6648a56b8a91df7aee027535993c7298`; its compiler
patch includes qualified-definition mangling, namespace lookup and PCH tests.
Our pinned compiler still reproduces the defect. Current hermetic-llvm
[GCC patch registration](https://github.com/hermeticbuild/hermetic-llvm/blob/main/3rd_party/gcc/version.bzl)
has no GCC 13.3.0 entry. Prefer a qualified seed compiler containing the upstream
fix; the source workaround permits retaining the current pins. Do not treat
the compiler PR as evidence that an older seed binary is fixed.

### LLVM GNU runtime routing omits default links and execution tools

- [ ] Associate this correction and its target/execution regression with an upstream RCR change.

Verified 2026-11-28 with llvm 0.8.25.rcr.0, rules_cc 0.2.26.rcr.0,
Bazel 9.3.2, Clang 21.1.8, Linux x86_64/glibc 2.34 and source-built
libstdc++ 13.3.0. Local patch:
[gnu_shared_runtime.patch](../../third_party/llvm/patches/gnu_shared_runtime.patch).
The wider application qualification is tracked in the
[GNU runtime experiment](JOURNAL.md#unified-gnu-runtime).

The pinned module deliberately provides only a dynamic GNU runtime. A default
cc_binary or cc_shared_library nevertheless requests its unsupported
static_runtime_lib target because ordinary dependencies are linked statically.
This is separate from requesting a fully static application. Extend the existing
Linux cc_shared_runtime provider to GNU and keep the GNU C++ archive out of
the legacy runtime input for ordinary links, retaining the explicit
--dynamic_mode=off failure.

A second failure then appears in execution configurations: cc_shared_runtime's
helper unconditionally chooses static_libraries for build tools. GNU's empty
list silently drops the runtime and rules_rust's bootstrap_process_wrapper
fails to link operator new, std::string and exception symbols. Prefer tool
archives only when they exist; otherwise use the shared provider with normal
Bazel runfiles/rpaths. Existing libc++ execution-tool archives remain unchanged.

Rust binaries additionally read the legacy cc_toolchain runtime inputs instead
of this optional toolchain. An empty GNU input leaves the Rust process_wrapper
with undefined _Unwind_Resume/_Unwind_RaiseException/backtrace symbols. Retain
LLVM's static unwinder there, as the release already does for libc++; this
supplies no static GNU C++ library. A panic-catching/backtrace test reproduced
the omission in 6.2 seconds and passes after this addition.

Minimal project regression:

```sh
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --config=runtime --config=no-agnocast --test_output=errors \
  //third_party/runtime:all
```

Its C++ fixture exchanges strings/vectors and exceptions through a DSO with both
ordinary-dependency link modes. A genrule also executes the same program as a
build tool. The program requires one mapped GNU runtime, rejects libc++/libc++abi
and checks file identity against its declared provider. The original release
fails at the unsupported archive. With only application routing corrected, the
execution-tool probe fails on undefined C++ symbols; it reproduced independently
in 3.3 seconds. Both paths pass with the full local patch. Explicit --dynamic_mode=off
still triggers the intended GNU static-runtime diagnostic.

Upstream status checked 2026-11-28: hermeticbuild/hermetic-llvm main's
[runtime BUILD](https://github.com/hermeticbuild/hermetic-llvm/blob/main/runtimes/cxxstdlib/BUILD.bazel)
had file blob cbba18024cc2cd412ae5d9e3b728509a66004bea and a different
runtime layout from this RCR release, including different GNU static support. It is not a matching patch or local validation evidence. The
proposed upstream action is to align GNU support with the release's single-runtime
model and test both target and execution configurations. A shared build tool
must keep its declared runtime resources when it is executed or relocated.


### rclpy statically embeds ROS/DDS globals in its Python extension

Local correction: `a2dcb386`.

- [ ] Associate the shared-dependency correction with an upstream RCR change.

Verified 2026-11-16 on Ubuntu 24.04 x86_64, Bazel 9.3.2, LLVM/libc++ 21.1.8,
Python 3.14.4, Lyrical and Fast DDS. The selected module is
`rclpy@10.0.11-1.rcr.0`, with the published rosbag2 Python runtime in the same
process. No Agnocast allocator preload is used for this Python suite.

Reproducer in this experiment:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --config=fastdds --config=no-agnocast \
  --nocache_test_results --test_output=errors @ros2agnocast//:tests
```

All 95 Python assertions pass, then the interpreter aborts with
`corrupted size vs. prev_size while consolidating` or
`double free or corruption (!prev)`. A GDB shutdown backtrace reaches
`eprosima::fastdds::dds::DomainParticipantQos::~DomainParticipantQos()` inside
`rclpy/_rclpy_pybind11.so`, followed by libc exit handlers. The suite imports
both rclpy and rosbag2_py; test assertions alone miss the process-exit defect.

The overlay's `rclpy_bindings` cc_shared_library omits `dynamic_deps`, despite
its matching compile/shared `DEPENDENCIES` map. ELF inspection confirms the
extension embeds Fast DDS symbols and has no ROS/DDS DT_NEEDED entries.
Other loaded native extensions use shared ROS dependencies, duplicating DDS
global state in one process. Add `dynamic_deps = DEPENDENCIES.keys()` to
`rclpy_bindings`, matching the established RCR shared-library pattern. The
local single_version_override pins that module and applies only this BUILD
change through `third_party/rclpy/rclpy_shared_dependencies.patch`.

After the correction, the complete 95-case suite exits successfully. The
extension has DT_NEEDED entries for librcl.so and librmw_fastrtps_cpp.so and
no longer defines the Fast DDS DomainParticipantQos destructor. Keep the normal
Python shutdown path; suppressing destructors or filtering tests would hide
the linking defect. Broader Phase 4 validation is recorded in JOURNAL.md.

The current published [module metadata](https://bazel.ros.org/modules/rclpy/metadata.json)
lists 10.0.11-1.rcr.0 as the latest version on the verification date. Its
[published overlay](https://bazel.ros.org/modules/rclpy/10.0.11-1.rcr.0/overlay/BUILD.bazel)
still omits the boundary; the downloaded overlay matches source.json integrity
`sha256-PlBGagSfMwv+J/XOTHk84MgFhtKJuZjk0CONtbdIbAI=`.
This verifies the published release, not unpublished upstream work. Suggested
upstream action: fix the overlay and add a Python native-extension coexistence
check that also requires clean interpreter exit. Other OSes, toolchains and
ROS distributions have not been checked for this finding.

### CUDA 13.2 CRT compatibility with the LLVM 21 libc++ toolchain

- [ ] Associate a documentation/example proposal with upstream. This is a
  tested unsupported-configuration workaround, not an RCR/NVIDIA support claim.

Verified 2026-11-18: Bazel 9.3.2, Ubuntu 24.04 x86_64, hermetic LLVM/libc++
21.1.8, upstream rules_cuda 0.4.0, CUDA 13.2.2 redist/CRT 13.2.86 and sm_120.
RCR's available rule fork is 0.3.0.rcr.0; the exercised nvcc/shared-cudart
consumer works with upstream 0.4.0 without carrying that rule fork's patches.
No equivalence for untested static/multi-DSO, clang-CUDA or SBSA paths is claimed.

Reproducer: the local autoware_cuda_utils package's complete original suite,
`bazel test --config=no-agnocast --nocache_test_results --test_output=errors @autoware_cuda_utils//...`.
Without the explicit policy override, CUDA rejects libc++ on x86. With
_ALLOW_UNSUPPORTED_LIBCPP but unmodified CRT, pow refers to removed
std::__promote. Subsequent diagnostics expose isnan's exception specification
and classification definitions conflicting with libc++ using declarations.
The pinned, unmodified vendor archive reproduces these failures; later CUDA
versions and other standard-library versions were not tested.

Local experiment: enable only the existing modern-libc++ math branches on
Linux/libc++ >= 21. The two documented CRT patches are applied to a separately
checksum-pinned http_archive component and substituted with standard Bazel
override_repo; no custom component-patching API or rules_cuda fork is needed.
All 17 original GPU cases pass with zero skips; the native full-core regression
also passes. See the Phase 6.1 journal for pins, exact commands and action audit.

Suggested upstream action: document the root component-override pattern and
current compiler/standard-library support boundaries for RCR LLVM users. Do
not apply these headers broadly or silently enable an unsupported combination;
retain the policy choice and version-specific complete-suite evidence. This
finding is not an Autoware implementation or Lyrical source correction.

#### Eigen device expressions on the same unsupported libc++ profile

- [ ] Associate the documented workaround with upstream review; no matching
  Eigen/RCR fix or new submission was established on 2026-11-27.

With the same CUDA 13.2.2/nvcc and LLVM/libc++ 21.1.8 profile, the selected
Eigen 5.0.1.bcr.1 fails to infer matrix-product/sum callable types through
std::invoke_result. The minimal real-device reproducer is
bazel test --config=no-agnocast //third_party/cuda:eigen_test, before selecting
the local patch. EIGEN_HAS_STD_INVOKE_RESULT=0 also fails through result_of.
The root-selected third_party/eigen/nvcc_libcpp_invoke_result.patch uses
cuda::std::invoke_result only for this compiler/library combination, with an
explicit libcudacxx provider. Both host/device cases pass after the patch,
followed by all original CPU/CUDA preprocessor cases; see the
[reproduction and consumer evidence](JOURNAL.md#phase-914-eigen-cuda).

Suggested action: document this additional compatibility boundary alongside the
CRT workaround, and review an appropriately scoped Eigen/CCCL correction with
those maintainers. This is not evidence that another compiler/profile needs
this patch or that RCR's rule implementation is incorrect. The pinned
[Eigen trait implementation](https://gitlab.com/libeigen/eigen/-/blob/5.0.1/Eigen/src/Core/util/Meta.h)
uses std::invoke_result; no broader current-upstream-fix claim is made.

### Registered Python executables lose their launcher and runfiles

- [ ] Associate with a matching upstream change. Reviewed 2026-11-22: the
  [latest published version](https://bazel.ros.org/modules/rosdistro/metadata.json)
  is lyrical.2026-10-05.rcr.4 and its
  [registration overlay](https://bazel.ros.org/modules/rosdistro/lyrical.2026-10-05.rcr.4/overlay/ament/ament_resource.bzl)
  still iterates every DefaultInfo file and constructs runfiles without input
  runfiles. No unpublished fix or new submission is claimed.
- Input: rosdistro rcr.4, rules_python 2.4.5, Python 3.14.4, Bazel 9.3.2,
  Ubuntu 24.04 x86_64, --config=runtime. Register a py_binary whose main source
  and launcher share a basename under lib/<package>, with strip_prefix="*".
  Executing that indexed path runs the source shebang and fails to import its
  declared dependencies. Explicit renames have the same multiple-output issue.
- Select DefaultInfo.files_to_run.executable for executable targets; keep ordinary
  file lists intact, select renames consistently and merge input default runfiles.
  The local third_party/rosdistro/register_executables.patch makes only this rule
  change. The minimal command is bazel test --config=runtime --config=no-agnocast
  //third_party/rosdistro/test:registration_test. Both executable profiles and
  ordinary data pass, followed by the affected original planning-node/wrapper
  suites and installed script/startup checks. Exact commands/results are in the
  journal. Suggest upstreaming this rule correction with the generic regression.

### Standard ROS CLI runtime discovery needs distribution metadata and package-qualified executables

- [x] [RCR #262](https://github.com/openrobotics/ros-central-registry/pull/262) supplies metadata for ros2launch, ros2node, ros2param, ros2run and ros2service.
- [ ] ros2action, ros2component and ros2lifecycle still need distribution metadata.
- [ ] Associate package-qualified executable aliases with an upstream RCR change.

Inspected and reproduced 2026-11-23 on Ubuntu 24.04 x86_64, Bazel 9.3.2,
LLVM/libc++ 21 and the selected Lyrical registry snapshot. These observations
refer to the pinned releases, not a claim about every subsequent registry release.

The public Python libraries for ros2action, ros2component, ros2lifecycle,
ros2node, ros2param, ros2run and ros2service 0.40.9-1.rcr.0, plus ros2launch
0.29.9-1.rcr.0, omit distribution metadata for entry_points declared in setup.py.
A CLI containing those dependencies rejects node as an unknown command; the
already registered bag/doctor/interface/pkg/topic commands remain visible.
Python importability alone does not establish importlib.metadata discovery.
The original compatibility provider generated metadata with pinned setuptools
from each dependency's setup.py. After adopting the five registry overlays,
`//third_party/ros2cli:entry_points` generates only the three outstanding sets.
See the [release regression](JOURNAL.md#cli-rcr1-retirement).
All eight version/plugin-table comparisons pass, and the consuming CLI loads
all thirteen selected command families. No SDK source/BUILD patch is needed
for that local adapter. Upstream could generate metadata once from authoritative
package inputs and expose it to both Python runfiles and installed-underlay
consumers, avoiding separate hand-maintained entrypoint tables.

Separately, rosdistro lyrical.2026-10-05.rcr.4's ament_index executable mapping
exports bin/<name>, whereas standard ros2pkg/ros2run APIs search
lib/<package>/<name>. The CLI resolves rclcpp_components but lists no executables.
The local [package alias patch](../../third_party/rosdistro/package_executables.patch)
adds the package-qualified path while retaining bin/. Its generic regression
checks file identity, discovery and invocation through those standard APIs.
The actual component container then becomes discoverable; its separate
source-lifetime issue is recorded below.

Reproduction/verification targets:

```sh
bazel test --config=runtime --config=no-agnocast --test_output=errors \
  //third_party/ros2cli:metadata_test //third_party/rosdistro:executable_index_test
```

[Metadata adoption evidence](JOURNAL.md#2026-11-23-phase-76--dependency-owned-ros-cli-extension-metadata);
[index adoption evidence](JOURNAL.md#2026-11-23-phase-76--package-qualified-runtime-executable-indexes).

### Component-container early returns leave ROS shutdown until global destruction

- [ ] Associate the early-shutdown source correction with a ROS 2 rclcpp upstream fix.
- [ ] Associate the benchmark compile-dependency correction with an RCR overlay fix.

Verified 2026-11-23 with rclcpp_components 32.0.3-1.rcr.0, LLVM/libc++ 21 and
Cyclone DDS. Both the build-tree binary and its extracted runtime copy print
usage for --help and then segfault. GDB reaches spdlog::details::registry::drop
through rcl_logging_external_shutdown, rclcpp::Context::shutdown and destruction
of the global default context in exit handlers. The help and invalid-executor
branches return after rclcpp::init without the shutdown used by normal execution.

The local [two-path source correction](../../third_party/rclcpp_components/early_shutdown.patch)
explicitly shuts down before those returns. The native regression verifies
help and both invalid-executor forms return 0/1/1 without a signal. All seven
original component manager/API cases and three benchmark operations also pass.
The complete suite first exposed a missing component_manager_library compile
dependency on benchmark_components; the separate
[overlay correction](../../third_party/rclcpp_components/benchmark_dependency.patch)
supplies its existing header/API without changing benchmark source or operations.

The [rolling source](https://github.com/ros2/rclcpp/blob/rolling/rclcpp_components/src/component_container.cpp)
retrieved on 2026-11-23 retains the two early returns without shutdown. No
matching upstream fix association is recorded; unrelated rolling changes are
outside this correction. The reproducible commands and native backtrace are in
[the source-task journal](JOURNAL.md#2026-11-23-phase-76--component-container-early-exit-logging-lifetime),
with its [suite prerequisite](JOURNAL.md#2026-11-23-phase-76--component-sdk-benchmark-dependency).

### Generated interface indexes omit declared dependency indexes

- [x] [RCR #274](https://github.com/openrobotics/ros-central-registry/pull/274) ships transitive C/C++ interface resources in 0.4.3-3.rcr.7.

Verified 2026-11-23 with rosidl_core_generators 0.4.3-3.rcr.5. A consumer of
nav_msgs:ament_index can locate Odometry.msg but cannot find its referenced
geometry_msgs/Pose or std_msgs/Header resources. The published core_generators
macro forwards generated language dependencies but not their ament indexes.
Python importability and C++ link closure therefore do not establish schema
introspection closure.

The original correction passed the declared dependencies through the macro's
existing _dependency_label mapping into ament_index.deps. The generic regression, whose only data dependency is
nav_msgs:ament_index, resolves all three package manifests and message resources.
The Autoware collection consumer also imports native Trajectory/Pose type support
and resolves their schemas. No registered SDK tests exist in this pinned module;
the consumer suite supplies the acceptance evidence. RCR now forwards the
resource-only ament_index_cc through both :cc and :ament_index. See the
[release regression](JOURNAL.md#rosidl-rcr7-retirement).

```sh
bazel test --config=runtime --config=no-agnocast --test_output=errors \
  //bazel/tests/third_party/rosidl_core_generators:dependency_indexes_test \
  //bazel/interfaces:python_interfaces_test
```

[Reproducible adoption evidence](JOURNAL.md#2026-11-23-phase-76--transitive-interface-resource-indexes).

### Interface ownership filtering misses a leading package path

- [ ] Associate leading-package resource normalization with an upstream RCR change.

Verified 2026-11-23 with rosidl_runtime_py 0.15.2-3.rcr.2 and grid_map's
multi-package source repository. Its index contains grid_map_msgs/msg/GridMap.idl
beside dependency entries such as msg/builtin_interfaces/msg/Time.idl. The SDK's
get_interfaces ownership filter recognizes /<package>/ within a path, but misses
<package>/ at the beginning. It then reports Time under grid_map_msgs, and a
real get_message call attempts to import the nonexistent grid_map_msgs.msg._time.

The [normalization correction](../../third_party/rosidl_runtime_py/leading_package.patch)
handles that leading segment before the existing filter. The generic regression
covers ordinary relative, leading-package and embedded-package forms with
message/service/action resources and a foreign dependency. All nine original SDK
targets pass (51 behavioral cases and four linters, no skips), plus the new
regression. This extends the selected published SDK's existing path adaptation;
no matching upstream association is recorded for that version.

[Reproducible commands and diagnosis](JOURNAL.md#2026-11-23-phase-76--leading-package-interface-resource-paths).

## 2026-11-27: Native ROS imports before Matplotlib can abort fresh font discovery

Follow-up verified 2026-11-29 under the unified GNU runtime: the Smart MPC test
passes native model/controller and ROS cases, then segfaults while initializing
a fresh Matplotlib 3.10.9 font cache. The same simulation case passes alone.
GDB reaches a font-error throw, LLVM libunwind.so.1's _Unwind_Resume and unwind_phase2,
then GNU libgcc's __gcc_personality_v0/parse_lsda_header with an invalid exception
context. This establishes incompatible mixed unwinder bindings, even with one
libstdc++. It is separate from the earlier libc++ wording below.

The declared GNU unwinder bootstrap, called before native imports, makes the
entire seven-case gate pass in one interpreter. A malformed in-memory font
explicitly raises and catches RuntimeError after ROS activity, so the check does
not rely on a prepopulated font cache or the installed font set. The generic CPU
provider's four cases also pass. Keep the old plotting-first result as a scoped
startup workaround, not an SDK fix. [Current bootstrap and reproduction](JOURNAL.md#phase-916-python-unwinder).

### Earlier import-order experiment

The pinned MRM analyzer imports native ROS/rosbag helpers before pyplot. With a
fresh MPLCONFIGDIR its --help process aborts with libc++abi reporting an uncaught
std::runtime_error: "Can not load face (unknown file format; error code 0x2)".
Moving the existing pyplot import before ROS imports lets both fresh-cache help
and actual headless CSV/PNG report generation pass. The separate roundabout tool
already initializes plotting first; its accepted entrypoint remains unchanged.

Reproduce through the
[MRM tools gate](JOURNAL.md#2026-11-27-phase-911--in-lane-mrm-planner): restore the
analyzer's original plotting-after-ROS order, retain the fresh-cache test and run
//bazel/tests/autoware_in_lane_mrm_planner:rosbag_tools_test with runtime,
no-agnocast and Cyclone DDS. The initial analyzer --help subprocess aborts before
recording. Restore plotting-first order and the complete record/analyze scenario
passes, using the same selected SDK/wheels and no host Python packages.

This demonstrates native-library load-order sensitivity. Mixed C++ runtime
bindings are a diagnosis to investigate, not an isolated proof of the exact
exception-runtime defect or a general guarantee that reordering makes every
native combination safe. The local change is a verified startup workaround for
this tool. No RCR submission or SDK-wide ABI fix is claimed.


<a id="boost-python-314"></a>

## 2026-11-30: Boost.Python needs a selected-Python-3.14 NumPy branch

- [ ] Associate the verified module-configuration change with an upstream BCR/RCR change.

Selected boost.python 1.90.0.bcr.1 lists Python 3.10/3.11/3.12 only. With the
RCR-selected CPython 3.14.4, Lanelet2 Python analysis cannot select a compatible
NumPy header wheel. Add 3.14 to the module's interpreter/pip branches and select
a separate hashed NumPy 2.4.6 lock, matching the ROS Python runtime. Preserve the
older interpreter locks and canonical shared Boost.Python owner.

The [configuration patch](../../third_party/boost_python/python314.patch) passes
all 19 original Lanelet2 and six local extension binding cases with Bazel 9.3.2,
Clang 21.1.8/libstdc++ and Linux x86_64. Reproduce with the binding labels in the
[complete command](JOURNAL.md#phase-9182-carla-gate); the analysis fails before the
patch rather than compiling with an alternate host NumPy. This is consumer
verification, not the separate Boost source/CMake harness or other-interpreter
qualification. The selected published module was inspected on 2026-11-30; no
upstream submission or newer-version fix is claimed.

<a id="lanelet2-python-build-provider"></a>

## 2026-11-30: Lanelet2 Python release overlay omits compiled bindings

- [ ] Associate the native binding rules with an upstream RCR change.

lanelet2_python 1.2.1-8.rcr.2 contains seven binding sources and three original
functional drivers, but its selected BUILD overlay exposes packaging only.
A dependent Autoware Python extension needs actual converter headers/native
modules, not only an ament manifest. Extend that overlay with shared bindings
for core, geometry, io, projection, traffic_rules, routing and matching, ordered
package imports and the three original drivers. Reuse canonical C++ Lanelet2
and shared Boost.Python providers. Preserve MRT's per-module
PYTHON_API_MODULE_NAME definition so the DSOs export the expected PyInit names.

The [BUILD patch](../../third_party/lanelet2_python/python_bindings.patch) changes
no algorithms or original assertions. All 19 original binding cases and six
local Autoware extension cases pass under selected Python 3.14.4/NumPy 2.4.6,
Bazel 9.3.2 and Linux x86_64. The [journal](JOURNAL.md#phase-9182-lanelet-python)
records the rule pattern, failed import diagnosis and complete gate. The
published overlay was inspected on 2026-11-30; no current-main fix or upstream
submission is asserted.

<a id="cv-bridge-dtype-value"></a>

## 2026-11-30: cv_bridge generated adapter compares dtype identity

- [x] RCR ships value comparison in cv_bridge 4.1.0-3.rcr.3 ([PR #261](https://github.com/openrobotics/ros-central-registry/pull/261)).
- [x] Associate the separate NumPy-2 API correction with
  [vision_opencv PR #573](https://github.com/ros-perception/vision_opencv/pull/573)
  and its merged [Lyrical backport #614](https://github.com/ros-perception/vision_opencv/pull/614).

With cv_bridge 4.1.0-3.rcr.2 and NumPy 2.4.6, decoding a valid camera ROS Image
aborts with Unsupported numpy array dtype. The RCR-generated pybind11 adapter
uses dtype.is(), comparing object identity; the original Python decoder can
create an equivalent native-byteorder dtype object. Use dtype.equal() in the
existing scalar dispatch. RCR now supplies that change in its generated adapter.

Explicitly select all four existing SDK runners: its three Python labels carry
manual tags, so a wildcard gate misses them. Their full execution also exposes
removed ndarray.newbyteorder/tostring APIs. The
[NumPy compatibility patch](../../third_party/cv_bridge/numpy2_compat.patch)
matches PR #573's production dtype-view conversion and unchanged byte-length
assertions using tobytes(). That upstream PR does not own the registry-generated
pybind11 adapter. All ten original C++ and seven original Python cases pass,
alongside real six-camera JPEG/ROS-Image decoding. No required case is skipped
or rewritten. See the [exact selection and diagnosis](JOURNAL.md#phase-9182-cv-bridge).
Qualification uses Bazel 9.3.2, Clang 21.1.8/libstdc++, Python 3.14.4 and Linux
x86_64. The [release regression](JOURNAL.md#cv-bridge-rcr3-retirement) covers the published overlay.

## 2026-12-04: ROS launch starts shutdown grace before interrupt delivery

- [ ] Associate the shutdown-grace correction with a ROS 2 launch upstream fix.
- [ ] Associate the isolated Future-test loop fixture with upstream Python 3.14 support.

The launch 3.9.8-1.rcr.0 runtime starts escalation timers before dispatching its
queued SIGINT event. A large replay's pointcloud container receives only 138 ms
before the five-second timeout warning, then is killed by SIGTERM. A standalone
public-event subprocess regression reproduces premature termination without
Autoware, ROS nodes or sensor data. The proposed
[shutdown patch](../../third_party/launch/shutdown_grace.patch) starts the timer
after signal delivery and preserves direct SignalProcess semantics. Keep this
finding associated with ROS launch source, rather than treating it as a registry
build-rule defect.

The complete original package suite additionally exposes two tests that create
asyncio.Future without an explicit loop. The
[test fixture patch](../../third_party/launch/python314_test_loop.patch) supplies
and closes one loop per test, retaining the original checks on Python 3.14.10.
The checked [rolling source](https://github.com/ros2/launch/blob/879edbd825d0095400134b82390b0f28b5d76f62/launch/launch/actions/execute_local.py)
and [Future tests](https://github.com/ros2/launch/blob/879edbd825d0095400134b82390b0f28b5d76f62/launch/test/launch/utilities/test_visit_all_entities_and_collect_futures.py)
still contain these patterns as of 2026-12-04. No matching fix or submission is
claimed. See the [reproduction and validation](JOURNAL.md#phase-9214-launch-shutdown).
The complete original gate passes all 284 cases across 74 targets, including
five lint gates, with no skips. All three added process cases pass on Linux
x86_64/Python 3.14.10. The affected sensing, perception and full replay behavior
gates pass afterward with clean process exits. Declared-rate qualification
remains a separate product gate.


<a id="nvcc-rdc-source-path-identity"></a>

## 2026-12-05: NVCC RDC registration names depend on canonical source paths

- [ ] Associate a compiler/toolchain reproducibility issue and supported correction upstream.

Observed with rules_cuda 0.4.0, CUDA redist 13.2.2/nvcc V13.2.86,
Clang 21.1.8/libstdc++ 13.3.0, Bazel 9.3.2 and Linux x86_64/sm_120.
The selected product's @autoware_probabilistic_occupancy_grid_map//:kernels uses
rdc=True for cross-translation-unit device functions. Its common DSO differs
between the accepted build and an independent build from identical materialized
sources at another checkout path. All other native archive entries match;
three entries reference the one differing library. Independent host/container
qualification on 2026-12-06 confirms that exactly those three entries differ
across 34,043 native entries. Both packaged native products pass the complete
sensor-to-control replay with 68 clean processes each. OCI identities and OSTree
commits inherit the difference; passing runtime behavior does not satisfy exact
artifact identity.

The leading eight hex digits in each __cudaRegisterLinkedBinary identifier
are exactly the CRC32 of that translation unit's resolved physical source path.
All five source/prefix pairs match. aquery confirms the stock
nvcc_fixed_random_seed feature already supplies per-output seeds to compile
and device-link actions. A byte-identical one-kernel source compiled under two
physical roots with the same logical paths and numeric seed also produces
different object hashes and registration names. Object-temp-directory mode,
host prefix mapping and stdin input do not remove the difference in the tested
command/environment; all eight compilations succeed. Stdin adds process-id
variation to the temporary source name.

The [journal reproducer](JOURNAL.md#phase-9223-build-reproducibility) records the
queried target/environment, minimal transformation and exact artifact hashes.
NVIDIA documents [fixed random seeds](https://docs.nvidia.com/cuda/archive/13.2.0/cuda-compiler-driver-nvcc/index.html#frandom-seed-frandom-seed)
and [object-directory temporaries](https://docs.nvidia.com/cuda/archive/13.2.0/cuda-compiler-driver-nvcc/index.html#objdir-as-tempdir-objtemp);
the observed canonical-source-path component is separate from their tested
controls. No newer compiler fix is qualified and no vendor binary or Autoware
algorithm is patched.

Local correction candidate, 2026-12-06: add an opt-in
nvcc_logical_source_path feature to rules_cuda's non-MSVC toolchain. For RDC
CudaCompile actions only, combine --objdir-as-tempdir with
-Xcudafe --orig_src_path_name=<logical source_file>. Retain the per-output random
seed and normal device link. The source-path option reaches both cudafe++ and
cicc through the NVCC driver, removing the canonical-path contribution;
object-directory temporaries also remove tmpxft process IDs from host debug
information. These are producer inputs; no produced binary is normalized.

The two-root fixture uses two separate kernel.cu files and a cross-file device
function call, with PIC and non-PIC compilation and device linking. The raw
four compile objects and two link objects match with both controls; all six
negative-control objects differ. Distinct source identities remain distinct,
and the real GPU behavior test passes. The selected toolchain/utility and
CUDA Eigen/RDC gate passes all 37 runners; the affected occupancy-grid gate
also passes all eight runners under Cyclone DDS/no-agnocast. See the
[correction experiment](JOURNAL.md#phase-9223-nvcc-correction) and the
[repeatable compiler check](development/gpu-models.md#nvcc-rdc-reproducibility).
The corrected independent build histories also produce byte-identical native
and OSTree archives, matching OCI descriptor graphs/exports and matching OSTree
commits/checkouts. Both new native bundles pass their complete 68-process replay.
Each builder executes all five corrected CUDA compilations and the device link;
unchanged actions reuse only that builder's own prior cold-build outputs. See
the [final product result](JOURNAL.md#phase-9223-build-reproducibility).

This is a pinned-toolchain workaround, not a vendor-supported source-mapping
API. The frontend option is absent from the public NVCC option reference, and
NVIDIA documents that [compiler internals may change between releases](https://docs.nvidia.com/cuda/archive/13.2.0/cuda-compiler-driver-nvcc/index.html#nvcc-phases).
Qualification is CUDA redist 13.2.2/nvcc V13.2.86 and the recorded Clang/GNU
runtime. The 2026-12-08 x86-to-AArch64/sm_110 replay also has six equal logical
objects and six differing negative controls, with distinct same-basename source
identities. Cross-built Eigen/RDC executables link as ARM ELFs with sm_110 GPU
code; all three native GPU cases pass. This extends compilation/device-link and
relocation coverage, not ARM GPU execution. See the
[cross qualification](JOURNAL.md#phase-841-cuda-cross). Keep the feature disabled
by default upstream; requalify compiler upgrades and do not infer MSVC or Windows
coverage.

The contribution owner is [bazel-contrib/rules_cuda](https://github.com/bazel-contrib/rules_cuda),
which is distributed through BCR. First discuss the minimal reproducer and the
internal-option maintenance risk there, and seek a public NVIDIA correction.
A proposed rules_cuda change should retain opt-in behavior, tested version
boundaries, unchanged non-RDC/device-link actions and source uniqueness across
same-basename, generated and external-repository inputs. Add GPU-free independent
compile/link identity checks with negative controls, plus a separate GPU runtime
check; fit the upstream Bazel/platform test matrix. Generated-source,
cross-repository collision and broader platform/version cases remain upstream
qualification work, not claims made by the current fixtures and real external
package consumer. Prefer a source-project release followed by BCR publication;
BCR presubmit validates distribution metadata and selected
build/test targets, not NVIDIA support for an internal flag. See the
[BCR contribution guide](https://github.com/bazelbuild/bazel-central-registry/blob/main/docs/README.md).

The utility gate separately exposes three cc_import_versioned_sos test failures
when the selected toolchain supplies shared libstdc++/libunwind. Their assertions
count implicit runtime libraries as if the import macro supplied them. Restrict
the checks to target-owned linker inputs, retaining every expected imported name
and the missing-library case; all three original fixtures then pass. Propose
that test-portability correction separately from the NVCC code-generation
feature. The local patches are separate files. No upstream issue or PR has been
submitted for either change.

<a id="foonathan-cross-layout"></a>

## 2026-12-08: BCR foonathan_memory executes target layout probes during the build

- [ ] Associated upstream fix/PR: none identified; no submission made. The latest
  BCR 0.7.3.bcr.2 still has this genrule on 2026-12-08.

The [BCR build overlay](https://github.com/bazelbuild/bazel-central-registry/tree/main/modules/foonathan_memory/0.7.3.bcr.2)
compiles foonathan_memory_node_size_debugger for the target, lists it in genrule
srcs and executes it to generate container_node_sizes_impl.hpp. An ARM target on
an x86 worker fails with Exec format error. Switching it to execution configuration
would substitute builder STL layouts for target layouts and is not a general fix.

Upstream already supplies [compile-only measurements](https://github.com/foonathan/memory/blob/v0.7-3/cmake/get_container_node_sizes.cmake).
The local dependency patch adapts those unchanged probe sources through a target
C++ toolchain action and a native diagnostic-processing driver. The complete
original suite passes on native x86-64 and inside an AArch64 VM: 40 cases and
164923 assertions per CPU, no skips. All twelve generated container layouts match
the original runtime debugger on each target. See the
[experiment and scope](JOURNAL.md#phase-83-foonathan-layout).

Propose the build-overlay correction with target/exec separation, declared target
headers/flags and native plus cross validation. Keep test exposure and the
doctest include-provider adapter reviewable; do not infer support for other
compilers/STLs from the current Clang 21.1.8/libstdc++ 13.3.0 results. This finding
belongs to BCR rather than an Autoware source or ROS middleware change.

<a id="foxglove-target-platform"></a>

## 2026-12-08: Foxglove SDK acquisition follows the builder instead of the target

- [ ] Associated upstream fix/PR: none identified; no submission made. The current
  [RCR overlay](https://github.com/openrobotics/ros-central-registry/blob/main/modules/rosdistro/lyrical.2026-10-05.rcr.4/overlay/cc/foxglove_sdk.bzl)
  still reads repository_ctx.os.arch on 2026-12-08.

The pinned rosdistro lyrical.2026-10-05.rcr.4 overlay wraps Foxglove SDK 0.28.0.
Its archive table includes both Linux CPU variants, but its repository rule
chooses by builder CPU. Cross-linking @rosdistro//cc:foxglove_sdk on x86 for
AArch64 therefore rejects x86 members of the prebuilt Rust/C static library.
This is an input-selection defect, not an SDK ABI/source upgrade requirement.

The local correction declares explicit archive repositories and preserves the
public static/cpp_wrapper aliases through OS/CPU target constraints. Existing
version/hash pins, wrapper sources, platform link options and non-remote-access
profile remain unchanged; unsupported targets fail explicitly. Acquisition stays
lazy. The [module experiment](JOURNAL.md#phase-83-foxglove-target) records wrapper
linking, member-machine inspection and the shared C++/Rust recording check on
native x86-64 and inside an ARM VM. Full core and macOS qualification are separate.

Propose the generic selection correction and the focused recording regression
together. Keep execution tools independently selected; do not replace one
builder-derived architecture with a root product label inside the dependency.
