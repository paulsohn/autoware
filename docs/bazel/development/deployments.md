# Runtime products and deployments

[Developer guide](../DEVELOPING.md) · [Adoption plan](../PLAN.md) · [Experiment journal](../JOURNAL.md)

Use the sections relevant to the target you are changing. These are development procedures for targets with Bazel support.

- [Native simulator distribution](#native-simulator-distribution)
- [Native modular replay distribution](#native-modular-replay-distribution)
- [Modular replay OCI and OSTree distributions](#modular-replay-oci-and-ostree-distributions)
- [Independent distribution build checks](#independent-distribution-build-checks)
- [Sourceable native debugging environment](#sourceable-native-debugging-environment)
- [OCI simulator distribution](#oci-simulator-distribution)
- [Tutorial vehicle and map resources](#tutorial-vehicle-and-map-resources)
- [Headless core composition](#headless-core-composition)
- [Native core distribution](#native-core-distribution)
- [OCI core distribution](#oci-core-distribution)
- [AArch64 default product artifacts](#aarch64-default-product-artifacts)

## Native simulator distribution

Build //bazel/deployments:planning_simulator_bundle with --config=expensive
--config=runtime --config=cyclonedds. Extract its tar.gz at the desired installation prefix and
execute run_simulator from any working directory. It selects its own bundled
interpreter, libraries and indexed resources; no source checkout, Bazel command,
ROS setup script, Python installation or HOME model directory is a runtime input.
The supported native OS/ABI baseline still applies. The launcher defaults to the
headless original simulator; its subsequent arguments are original launch args.

The test-only //bazel/tests:planning_simulator_bundle_tests archive stays
separate. Use //bazel/tests:planning_simulator_bundle_structure_test and
//bazel/tests:planning_simulator_native_runtime_test for distribution changes.
They check closed archive links, extraction at another prefix, complete startup,
real lane driving and clean shutdown. The shared archive checker also retains
//bazel/tests:core_bundle_structure_test. These products package their declared
runfiles, not an inventory of files discovered on the builder's filesystem.

Independent-process test launchers must supply the product's explicit environment
at the exec boundary. In particular, do not forward a generated test PYTHONPATH
and rely on a child shell to unset it: a long relocated search path can prevent
that shell from starting. The product launcher then owns its own discovery paths.
The common Cyclone configuration is expanded into executable application/verifier
scripts from bazel/runtime/cyclonedds.bzl; update that source when the topology
requires another tested discovery profile.

## Native modular replay distribution

Build the selected LiDAR/CPU Universe product as an executable native tree:

```sh
bazel build --config=expensive --config=runtime --config=cyclonedds \
  //bazel/deployments:modular_replay_bundle
mkdir -p /tmp/autoware-modular
tar -xzf bazel-bin/bazel/deployments/modular_replay_bundle.tar.gz \
  -C /tmp/autoware-modular
/tmp/autoware-modular/run_modular
```

run_modular selects the bundled interpreter, libraries, launch XML, indexed
54SUE replay map and sample vehicle/sensor kit from its own installation prefix.
Its arguments are the modular launch arguments; no launch-file path or map_path
injection is needed. Use the [composed replay input contract](simulation.md#composed-lidar-replay)
for the external recording, one-time initialization and routing. Merely starting
the product without those inputs does not establish functional acceptance.
The native OS/ABI and selected Cyclone socket prerequisites still apply.
CPU detection selection does not make the complete product CUDA-free: the
pointcloud occupancy-grid node allocates GPU buffers unconditionally. This
product also requires a compatible NVIDIA driver and GPU at runtime.

The recording and complete verification peer live in the separate test-only
//bazel/tests/universe_distribution:replay_checks archive. This lets the product
run independently of its tests and source checkout. Validate the relocated
software and all original functional replay assertions with:

```sh
bazel test --config=expensive --config=runtime --config=cyclonedds \
  --nocache_test_results --test_output=errors \
  //bazel/tests/universe_distribution:native_test
```

The gate extracts to a path containing spaces, checks closed links, runs from
an unrelated directory with an empty caller environment and requires the
complete sensor-to-control trace plus clean process shutdown. It is a selected
LiDAR/CPU product, not a distribution of every alternative Universe algorithm.

## Modular replay OCI and OSTree distributions

The native bundle is the common executable tree for both deployment forms.
Its regular files use canonical 0644/0755 permissions selected by executable
status. Do not preserve incidental owner/group read-write modes from source
archives: those permissions are not tracked by Bazel's file-content action keys.
Apply the same canonical permission contract to the core bundle.
Public assets must also export readable data at their provider boundary; see
[public resource permissions](../../../assets/README.md#public-resource-permissions).

Build/load the OCI image and use its software-owned entrypoint:

```sh
bazel run --config=expensive --config=runtime --config=cyclonedds \
  //bazel/deployments:modular_replay_load
docker run --rm --network=host --read-only --device=nvidia.com/gpu=all \
  --tmpfs /tmp:rw,exec,nosuid,nodev autoware-modular-replay:bazel
```

For offline transport, build //bazel/deployments:modular_replay_oci. The image
uses the pinned Ubuntu runtime, uid/gid 1000 and /opt/autoware/run_modular with
SIGINT shutdown. Provision the selected Cyclone socket settings on the runtime
host. The image also needs the host driver and device through NVIDIA CDI;
verify the runtime with the same --device=nvidia.com/gpu=all selection, for
example by running nvidia-smi through the image's overridden entrypoint.
The installed [NVIDIA Container Toolkit CDI support](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/cdi-support.html)
supplies driver libraries and device nodes; do not install another CUDA toolkit
or copy the driver into the software image. The software tree contains no
recording, simulator server or source/cache mount; supply the
[replay inputs](simulation.md#composed-lidar-replay) separately.

Build //bazel/deployments/ostree:modular_replay_repository for the application-only
OSTree repository archive and its receipt. The two demonstration refs,
modular-replay/a and modular-replay/b, differ only in release metadata. They are
not bootable OS updates. Use the existing pinned OSTree tool provider for import,
verification and checkout; activate a checkout through one atomic active symlink.

Run the affected gates sequentially with runtime, cyclonedds and expensive:

```sh
bazel test --config=expensive --config=runtime --config=cyclonedds \
  --nocache_test_results --test_output=errors \
  //bazel/tests/universe_distribution:payload_test
bazel test --config=expensive --config=runtime --config=cyclonedds \
  --nocache_test_results --test_output=errors \
  //bazel/tests/universe_distribution:oci_test
bazel test --config=expensive --config=runtime --config=cyclonedds \
  --nocache_test_results --test_output=errors \
  //bazel/tests/universe_distribution:ostree_test
```

The OCI gate checks payload identity, isolated full replay as the declared
non-root user, normal-entrypoint startup and clean SIGINT stop. The OSTree gate
checks integrity/corruption rejection, native payload identity, provenance and
full replay after A, B and rollback A activation. If the shared assembler changes,
include //bazel/tests:core_ostree_runtime_test for its unchanged core defaults.
These are opt-in deployment gates; ordinary component changes reuse unchanged
passing evidence under the [expensive-target convention](testing.md#expensive-targets).

## Independent distribution build checks

Build comparison uses two materialized source snapshots at different physical
paths, with the same product revision, lockfile, architecture, compiler/SDK pins
and effective rc settings. Preserve real LFS model payloads. Record the actual
builder image digest; images/dev.Dockerfile alone does not freeze its apt bootstrap.
Exclude implicit system/home/user rc inputs and use the same explicit resource
settings. Keep one output base per environment, initially empty. Disable remote
and disk action caches and remote execution; disable repo_contents_cache reuse.
Checksum-verified repository download archives may be shared. A continuation may
reuse its own output base, with all invocations retained; compiled outputs must
not cross between the two environments.

Use BEP action/runner summaries and Bazel profiles to establish that compilation
actually ran. Full JSON spawn traces can be large; preserve compressed,
checksum-verified evidence rather than letting diagnostics exhaust assembly
space. Respect SDK percentage reserves as well as an absolute free-space guard:
OSTree defaults to retaining 3% of the repository filesystem. Budget additional
room for unpacking, objects and checkouts. Preserve accepted artifact receipts
and required runtime companions before pruning build caches.

Keep long-running qualification state under persistent ignored scratch storage,
including source snapshots, output bases, runtime companions, actual artifacts
and input/configuration receipts. Temporary storage is for disposable action or
test staging. Save stage checkpoints atomically and publish the complete artifact
set before recording a build as retained. Use one controller per experiment;
after interruption, verify retained artifact hashes before reusing a completed
stage. Logs alone do not recover an absent software artifact.

Compare full native archive bytes and per-entry metadata/content with
//bazel/tests/universe_distribution:compare_archives. For OCI, verify referenced
blob sizes/digests and compare the descriptor graph; export tar ordering is not
image identity. Compare OSTree receipts, commits and actual checkout trees.
Keep functional replay outcomes separate from byte identity. Save mismatches
without rewriting binaries or dropping entries, then run the relevant packaged
behavior gate for each independently built product. A passing runtime does not
turn differing artifacts into byte-identical ones. The
[current experiment](../JOURNAL.md#phase-9223-build-reproducibility) records its
qualified inputs and the [NVCC RDC limitation](../UPSTREAM_RCR.md#nvcc-rdc-source-path-identity).

## Sourceable native debugging environment

Build a debugging distribution from the planning_simulator entrypoint's
declared runtime closure, the existing all_interfaces selection and the selected
RCR ROS CLI extensions:

```sh
bazel build --config=expensive --config=runtime --config=cyclonedds \
  //bazel/deployments:planning_simulator_debug_bundle
mkdir -p /tmp/autoware-debug
tar -xzf bazel-bin/bazel/deployments/planning_simulator_debug_bundle.tar.gz \
  -C /tmp/autoware-debug
source /tmp/autoware-debug/install.bash
ros2 pkg prefix autoware_launch
ros2 pkg executables rclcpp_components
ros2 interface show autoware_planning_msgs/msg/Trajectory
python3 -c 'from autoware_planning_msgs.msg import Trajectory; print(Trajectory())'
```

For the modular replay product, use
//bazel/deployments:modular_replay_debug_bundle instead. Extract it and source its
install.bash in the same way; the CLI uses the modular product's declared closure
and indexed replay map. Validate that environment with
//bazel/tests/runtime_debug:modular_bundle_test, using the same runtime,
cyclonedds and expensive configurations. Both distributions include the
root-selected interface bindings and CLI extensions; their component sets remain
owned by their respective products.

setup.bash and its install.bash alias activate this distribution's bin directory,
ament prefix, native libraries, ROS Lyrical and CPU/Cyclone DDS profile with
Agnocast disabled. Activation replaces inherited ROS/Python discovery paths;
use a separate shell for another ROS installation. ROS_DOMAIN_ID, display
settings and an explicitly selected CYCLONEDDS_URI remain caller-owned. Match
ROS_DOMAIN_ID and discovery/network settings to the processes being inspected.
Use ros2 node/topic/service/param commands normally. The python3 wrapper selects
the same bundled interpreter and Python dependency environment as the CLI.
Runfiles variables remain private to each wrapper's subprocess so sourcing the
environment does not impose this tree on unrelated Bazel executables.

The product's indexes supply registered binaries, components, shared libraries,
interfaces, configuration, map/vehicle assets and RViz resources. Python
providers are collected from that product. The same top-level interface
selection used by compiled consumers supplies its Python/index projection;
compiled message libraries alone do not expose Python bindings or schema indexes.
Include the CLI group among the runtime_python roots too: its data edges can
carry Python providers that ordinary py_library deps do not forward. CLI
extensions add their own runtime dependencies. Undeclared
source packages and compiler/header/CMake SDK exports are outside this runtime
distribution. Add missing runtime exports to their owning package/index and
update the product's dependencies when its supported functionality changes.

Tools that spawn ros2 commands need the declared CLI and its extensions on
PATH as well as their Python imports. Supply them through the selected product's
sourceable environment; include the tool's package index in that product too.
For the in-lane MRM recorder/analyzer, expose the original commands as indexed
executables and retain the reusable rosbag_common Python provider. The gate
//bazel/tests/autoware_in_lane_mrm_planner:rosbag_tools_test supplies a pinned
ros2cli/ros2bag entrypoint, records actual DDS samples and checks generated CSV/PNG
reports. Use that behavior check after changes to the command line, dependencies
or plotting startup. --help or imports alone do not qualify recording/analysis.
The analyzer uses the [scientific-Python GNU bootstrap](build-rules.md#scientific-python-and-gnu-unwinding)
through gnu_py_binary; keep its original source and indexed command identity.
The recorder does not import Matplotlib and remains an ordinary Python binary.

The pinned RCR also provides ament_package and ament_underlay from
`@rosdistro//ament:defs.bzl`. They describe conventional installed package trees
and generate setup scripts/environment hooks. Use them when exporting that
package-install contract. The underlay aspect collects AmentPackageInfo through
deps; it does not consume an arbitrary entrypoint's data/runfile closure.
Our components currently export ament_index runtime providers, and some registry
ament_package declarations include build/lint/test dependencies. This debug
distribution therefore reuses the existing runtime indexes and RCR CLI Python
libraries, with a small shared activation template rather than substituting a
different package-install closure. The core run and run_simulator launchers source generated
instances of the same template before executing their fixed launch profiles.

Run the focused gates when changing this environment or its packaged closure:

```sh
bazel test --config=runtime --config=cyclonedds \
  //third_party/runtime:runtime_python_test \
  //bazel/tests/runtime_debug:launchers_test
bazel test --config=expensive --config=runtime --config=cyclonedds \
  --test_output=errors //bazel/tests/runtime_debug:bundle_test
```

The bundle gate extracts to a path containing spaces, checks preservation of
the entrypoint's declared index/resource paths, activates from a clean shell,
imports every interface in the declared all_interfaces selection and exercises
the CLI against a small live
peer. It does not start the full simulator or export an OCI image; select those
costly gates only when their behavior is affected.

## OCI simulator distribution

The simulator image puts the native application bundle at /opt/autoware over
the root-selected Ubuntu 24.04 base. Its headless entrypoint is run_simulator,
running as UID/GID 1000 with SIGINT for orderly shutdown. Build the OCI layout
or load the same manifest into the local Docker daemon:

```sh
bazel build --config=expensive --config=runtime --config=cyclonedds \
  //bazel/deployments:planning_simulator_oci //bazel/deployments:planning_simulator_docker_archive
bazel run --config=expensive --config=runtime --config=cyclonedds //bazel/deployments:planning_simulator_load
docker run --rm --name autoware-planning-simulator --pull=never \
  --network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,exec,nosuid,nodev \
  docker.io/library/autoware-planning-simulator:bazel
```

Stop it from another terminal with
docker stop --time 30 autoware-planning-simulator. The indexed map, model
descriptions, parameters, interpreter and libraries are application inputs;
no workspace/cache mounts, installed ROS/Python or dependency-install step is
needed. The local tag is a convenience, not an immutable release identifier.
Use the generated image manifest digest for release identity. The supported
runtime remains Linux x86_64/Ubuntu 24.04, CPU/Cyclone DDS with Agnocast off.
GUI display/device forwarding is not part of this image's acceptance gate;
use the native RViz instructions above for graphical lane driving.

For image changes, run the uncached local Docker gate:

```sh
bazel test --config=expensive --config=runtime --config=cyclonedds --local_test_jobs=1 \
  --test_output=errors //bazel/tests:planning_simulator_oci_runtime_test
```

It uses the separate verification companion, checks all three original
startup/driving/shutdown cases in an isolated read-only image, and then checks
startup and SIGINT shutdown through the normal image entrypoint. Keep the
verifier outside the application image. Run the native archive/closure gates
above as well when changing the shared application payload.

## Tutorial vehicle and map resources

The tutorial's sample_vehicle_description and sample_sensor_kit_description are
separate local providers from the core autoware_sample_* descriptions. Declare
`@sample_vehicle_description//:ament_index` and
`@sample_sensor_kit_description//:ament_index` in the caller's data/deps and pass
vehicle_model=sample_vehicle and sensor_model=sample_sensor_kit. The sensor
index includes its velodyne_description dependency; Xacro, YAML, mesh and image
resources stay with their original source packages.

Select the git-tracked module at assets/map through the root local override.
Its MODULE.bazel owns the pinned archive and BUILD overlay; consume its public
`@autoware_map_asset//:ament_index` target. Resolve map resources from the
`autoware_map_asset` share directory
using ament_index/FindPackageShare or `$(find-pkg-share ...)`. Its original map
and projector files are installed together; do not inject workspace or HOME
paths. Fetching is a build operation, and runtime lookup uses indexed resources.
The map input and per-file provenance are maintained in
[the provider README](../../../assets/map/README.md). Map/description resource tests
do not establish full planning-simulator or autonomous-driving support.

## Headless core composition

The core entrypoint resolves its declared `autoware_map_asset` resource package
through ament_index. Run it without a `map_path` argument; the root selects the
asset module/revision. Components that use an asset declare both module and
runtime package/index dependencies, so their exported runtime closure includes it.

The original autoware_core launch accepts `launch_rviz=false`; it defaults to
true for existing GUI callers. `@autoware_core//:ament_index` supplies the
headless runtime/resource closure. Include concrete vehicle and sensor indexes
in the caller's data and pass their model names explicitly; GUI bundles must
also provide an RViz runtime index. Map bundles contain lanelet2_map.osm,
map_projector_info.yaml and pointcloud_map.pcd (plus metadata for multi-file maps).
Validate aggregate startup, configuration, map/model publications, velocity relay,
API service and clean shutdown with
`bazel test --config=cyclonedds //bazel/tests:core_system_headless_launch_test`.
This gate does not assert a full driving scenario.

## Native core distribution

The isolated runtime gate supports Docker Engine directly. Select a working
context and make the pinned base image available in that daemon's image store;
switching contexts does not transfer cached images. Docker Desktop is optional.
After adding Docker group membership, start a new login session or use
`sg docker -c 'docker version'` so the command receives the updated groups. See
[Docker's Linux post-installation instructions](https://docs.docker.com/engine/install/linux-postinstall/).
Keep context, credential-helper and service preferences in local host settings.

Build the application and its separate verification companion with the bundled
Python bootstrap configuration:

```sh
bazel build --config=expensive --config=runtime --config=standalone-rmw \
  //bazel/deployments:core_bundle //bazel/tests:core_bundle_tests
bazel test --config=expensive --config=runtime --config=standalone-rmw --local_test_jobs=1 \
  --test_output=errors //bazel/tests:core_bundle_structure_test
```

The application archive contains the headless original core launch, sample
vehicle/sensor providers and the selected autoware_map_asset. Its
executable-adjacent runfiles preserve the declared
ament indexes, libraries, Python and resource closure. Add component runtime
edges to the owning component's index/data; select concrete product resources
in bazel/runtime/BUILD.bazel. Do not add a second package-by-package file list.
Conflicting archive destinations fail. Build distributions with --config=runtime;
ordinary Python bootstraps otherwise require python3 before reaching their
declared interpreter.

Application archive rules under bazel/deployments/ consume product targets from
bazel/runtime/ with strip_prefix="/bazel/runtime". Verification archives under
bazel/tests/ use strip_prefix="/bazel/tests". Keep installed entrypoints and
adjacent runfiles independent of the archive rule's package location; moving a
BUILD target must not silently move files inside the deployment artifact.

The core run and simulator run_simulator launchers source generated instances
of bazel/runtime/setup.bash.in. Ship core_setup.bash or simulator_setup.bash
beside its launcher, respectively. The template activates that entrypoint's
ament/library prefix and clears inherited Python/runfiles discovery state;
the launcher sets its private RUNFILES_DIR and fixed product arguments before
exec. Keep these profiles separate from a developer's sourced shell. Check
both argument lists, profile settings and exit forwarding with
`//bazel/tests/runtime_debug:launchers_test`, and the affected native archives
with their bundle_structure_test targets. Reuse unchanged application behavior
evidence; this does not automatically require simulator driving or OCI export.

Register Python executable targets through register_ament_files, preserving the
launcher rather than flattening all DefaultInfo files to an executable name.
Registration must forward the executable's default runfiles as well as its
installed symlink. Validate the indexed entrypoint with a real subprocess;
build-tree execution can hide a broken launcher or missing imports/data.
For an original suffixless Python script, rules_python still requires a .py main.
Use a declared copy_file output alias (allow_symlink=True) as py_binary's source/
main, then register the executable under its original installed name. Keep the
original source filename and implementation unchanged.


Keep generated standalone mains' runtime providers in their helper package's
index too. A dependency used by a main can be absent from its component library's
closure; a working build-tree RPATH or an installed host library can hide that
omission. The wrapper index exports its shared logging provider for this reason.

The root native_runtime target composes real GLVND dispatch libraries and their
X11 load dependencies with the existing pinned GNU C++/GCC runtimes and the
registry's source-built zlib. Its libz.so.1 alias serves native Python extensions.
The [graphics provider](../../../third_party/graphics_runtime/README.md) locks binary
payloads by SHA-256; Bazel extracts them without a host package manager. Registry
GL stubs are link inputs and cannot substitute for runtime implementations.
The supported runtime baseline is Ubuntu 24.04 x86_64, rather than a claim that
the compiler's lower glibc floor covers every runtime input. A graphics vendor
backend/display stack is outside this headless product's support.

Extract at any directory and invoke its run executable from another working
directory without map arguments. The launch resolves the bundled map through
its ament index. The launcher establishes its own runtime paths
and selects the middleware chosen at build time. The standalone RMW bundle
includes its heap hook and needs a host with the matching loaded Agnocast
driver and accessible `/dev/agnocast`. Allow enough per-user inotify instances
for simultaneous graph queries by the product nodes and verification peer.
See the [native capacity check](../JOURNAL.md#phase-9244--native-headless-core-qualification-in-progress). Select `--config=cyclonedds` when
building both archives for the DDS variant.
Supply writable HOME/ROS_LOG_DIR state separately from the read-only application.
This headless product runs on CPU.

Extract core_bundle_tests.tar.gz separately to run runtime/verify with the
application's absolute run path as its first argument. Set TEST_TMPDIR to an
existing writable state directory. The companion owns its peer/fixture runtime;
the product resolves its own independent index. The same two core test cases
check behavior and shutdown, including nested child exits, loaded library paths
and surviving processes when testing an external bundle. Keep this companion
out of the deployed application. See the
[Phase 7.1 journal](../JOURNAL.md#2026-11-20-phase-71--native-headless-core-distribution)
for the recorded relocation/isolation commands and supported OS baseline.

## OCI core distribution

The image reuses the native application archive verbatim beneath /opt/autoware.
Keep its prefix, OS selection, user and entrypoint in bazel/deployments/,
outside component BUILD files. The root selects rules_img and the pinned Ubuntu
base through bazel/deployments/deployments.MODULE.bazel. Assembly downloads
declared blobs with Bazel and requires no Docker daemon; image execution requires
a compatible Linux host kernel and container engine. Runtime qualification is
Ubuntu 24.04 x86_64, CPU/Cyclone DDS, with Agnocast disabled. For cross-built
artifacts, see [AArch64 default product artifacts](#aarch64-default-product-artifacts).

```sh
bazel build --config=expensive --config=runtime --config=cyclonedds \
  //bazel/deployments:core_oci //bazel/deployments:core_docker_archive
bazel run --config=expensive --config=runtime --config=cyclonedds //bazel/deployments:core_load
bazel test --config=expensive --config=runtime --config=cyclonedds --local_test_jobs=1 \
  --test_output=errors //bazel/tests:core_image_structure_test \
  //bazel/tests:core_image_payload_test //bazel/tests:core_image_runtime_test
```

The OCI layout archive is bazel-bin/bazel/deployments/core_oci_layout.tar;
the Docker-load archive is bazel-bin/bazel/deployments/core_load_docker.tar.
The core_load target loads the same image as docker.io/library/autoware-core:bazel
into the selected local daemon. That tag is a local convenience; use the
generated bazel/deployments/core_digest manifest digest as the immutable release
identity, with a registry reference when publishing. No registry upload occurs
in these commands.

The structure and payload tests need no daemon. The runtime test loads its own
archive and is an uncached local test: Docker access is a prerequisite, not a
dependency skip. It runs both original headless cases using the external
verification companion, then checks the normal entrypoint and docker stop.
No application bind mount, source/cache mount, installed ROS or OS Python is
needed. Re-run all three tests when image packaging changes.

For manual execution, run the image directly; its declared map asset is bundled:

```sh
docker run --rm --name autoware-core --pull=never --network=none --read-only \
  --cap-drop=ALL --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,exec,nosuid,nodev \
  docker.io/library/autoware-core:bazel
```

The image defaults to user 1000:1000, workdir / and HOME=/tmp. Its SIGINT stop
signal lets docker stop --time 30 autoware-core terminate ROS launch and its
children cleanly. Writable /tmp is ephemeral; persistent logs/state and
device-specific configuration need explicit deployment mounts. This image does
not establish GUI, GPU, enabled Agnocast or OTA support. ARM artifact assembly
has a separate qualification boundary described below.

### AArch64 default product artifacts

Use the same core_bundle, core_oci and ostree:core_repository targets under
//bazel/deployments, or their modular_replay counterparts. Add
--config=linux-aarch64 --config=jetpack-7.2.1 to the existing
runtime/cyclonedds/expensive build configuration. Build these costly artifacts
sequentially. Explicit linux-x86_64 retains the native product selection.

The target platform selects application binaries and the matching child of the
pinned Ubuntu multiarch base. Image and OSTree assembly tools execute on the
builder platform; their architecture does not determine the payload architecture.
The OSTree archive contains an application repository, not a bootable OS image.
Keep the verification companion separate from the shipped software tree.

Native archives, exported OCI application layers and both OSTree checkouts must
agree on file bytes, canonical regular-file modes and link targets; checkout
release.json is additional provenance metadata. Check actual ELF headers and
OCI platform/base metadata as well as successful build exits. See the
[ARM packaging evidence and execution limits](../JOURNAL.md#phase-85-arm-packaging).
Artifact qualification does not establish ARM GPU/device execution or native
timing behavior. The s6/systemd core variants and planning-simulator image retain
their x86 constraints pending separate qualification.

### s6 core image

The core_s6 image adds a supervised demo prerequisite and core launch to the
same native payload. s6-rc starts the core only after the prerequisite writes
its readiness notification. Unexpected prerequisite failure stops the product
with nonzero status; recover by explicitly restarting the product. Ordinary
shutdown stops the core and its nodes before the prerequisite.

```sh
bazel run --config=expensive --config=runtime --config=cyclonedds //bazel/deployments:core_s6_load
bazel test --config=expensive --config=runtime --config=cyclonedds --local_test_jobs=1 \
  --test_output=errors //bazel/tests:core_s6_structure_test \
  //bazel/tests:core_s6_runtime_test
docker run --rm --pull=never --network=none --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges --tmpfs /tmp:rw,exec,nosuid,nodev \
  --tmpfs /run:rw,exec,uid=1000,gid=1000,mode=0755 \
  docker.io/library/autoware-core:s6
```

This variant runs its whole supervision tree as 1000:1000. The writable /run
mount belongs to that UID; S6_READ_ONLY_ROOT=1 keeps service definitions in the
image and mutable supervisor state in /run. Core output is recorded at
/run/autoware/core.log; lifecycle events are in /run/autoware/events. They are
ephemeral unless the operator explicitly supplies persistent storage. Map
selection is the root's declared asset module, shared with the native bundle.
AUTOWARE_READY_GATE is a demonstration/testing gate: when supplied,
the prerequisite waits for that file before announcing readiness.

Keep product service edges and failure policies under bazel/deployments/.
Preserve each added executable's runfiles, including toolchain-injected native
runtimes; copying only its ELF can omit required DSOs. The root verification adapter
checks the actual supervised core PID, reuses both original core cases and
asks the supervisor to stop the group. It does not start another core graph.
See [the s6 adoption gate](../JOURNAL.md#2026-11-21-phase-722--s6-core-service-supervision)
for reproducible experiments and supported scope.

### systemd core image

core_systemd uses native systemd units for the same prerequisite/core product.
The prerequisite's Type=notify gates core startup; BindsTo/Requires stops core
on prerequisite loss. Unexpected service exit is fatal, including exit zero.
The units allow one start per manager instance: Restart=always plus an infinite
start-limit interval and burst one rejects the replacement start, then
OnFailure terminates the product. Recovery means restarting the container,
which supplies a fresh manager/start budget. Explicit group shutdown does not
request restart. The target uses Wants rather than Requires so target teardown
does not cancel the service's failure policy. PartOf propagates requested
product stops to both services.

```sh
bazel run --config=expensive --config=runtime --config=cyclonedds //bazel/deployments:core_systemd_load
bazel test --config=expensive --config=runtime --config=cyclonedds --local_test_jobs=1 \
  --test_output=errors //bazel/tests:core_systemd_structure_test \
  //bazel/tests:core_systemd_runtime_test
docker run --rm --pull=never --network=none --read-only --cgroupns=private -t \
  --cap-add=SYS_ADMIN --security-opt=apparmor=unconfined \
  --security-opt=no-new-privileges --tmpfs /tmp:rw,exec,nosuid,nodev \
  --tmpfs /run:rw,exec \
  docker.io/library/autoware-core:systemd
```

The supported engine uses cgroup v2 with the systemd cgroup driver. PID 1 runs
as root; both application services use UID/GID 1000. Before starting systemd,
the entrypoint requires the private namespace root (0::/) and bind-remounts its
cgroup view writable. SYS_ADMIN alone is insufficient with docker-default
AppArmor; this container's profile is unconfined. These permissions are broader
than the s6 variant and must be accepted by the runtime operator. There is no
host-cgroup bind mount or use of the host's systemd package. The image is a
container supervision demonstration, not a bootable host OS.

Core output and readiness gating use the same paths/environment as the s6
variant; both resolve the bundled indexed map. Docker's SIGRTMIN+3 stop signal
requests orderly manager shutdown. When stopping services without exiting PID 1,
wait for all jobs:
`systemctl stop autoware.target autoware-core.service autoware-prerequisite.service`.
Stopping the target alone can return before its members finish. See the
[complete gate](../JOURNAL.md#2026-11-21-phase-723--systemd-core-service-supervision).

### OSTree application distribution

//bazel/deployments/ostree:core_repository produces core_ostree.tar.gz (an archive-mode
OSTree repository plus releases.json) and core_ostree.json (the same manifest).
It reuses the complete native core bundle. The two demo releases have identical
application binaries and distinct synthetic release/domain metadata; they test
selection/update mechanics. The manifest records their immutable commit IDs,
the input bundle SHA-256 and SDK SHA-256. Commit metadata repeats the bundle
identity. The fixed timestamp and normalized archive headers avoid wall-clock
inputs. This is application delivery on the supported OS; systemd, its units
and the prerequisite stay in that OS/harness and are outside the update tree.

```sh
bazel build --config=expensive --config=runtime --config=cyclonedds \
  //bazel/deployments/ostree:core_repository
bazel test --config=expensive --config=runtime --config=cyclonedds --local_test_jobs=1 \
  --nocache_test_results --test_output=errors //bazel/tests:core_ostree_runtime_test
```

The gate uses the validated core_systemd image as a disposable fixed-OS harness,
mounting each independently selected checkout read-only over /opt/autoware. Both
original core cases and the complete managed failure/recovery/shutdown gate run
for A, B and rollback A. The SDK's own libc/ELF loader runs OSTree; a loader audit
rejects DSOs outside that SDK. No host OSTree installation is needed.

The local client also uses archive mode: it retains logical symlink metadata
without requiring filesystem xattrs. Force-copy checkout materializes a separate
application tree; regular-file permissions are canonicalized at commit time.
Native bundle bytes, link targets and executable status are checked directly.

For manual inspection, create a deployment directory, extract the distribution
there and use the declared CLI (absolute repository paths are needed because
Bazel runs tools from its execution environment):

```sh
deploy_root=$(mktemp -d)
tar -xf bazel-bin/bazel/deployments/ostree/core_ostree.tar.gz -C "$deploy_root"
ostree=(bazel run --config=runtime //third_party/ostree:ostree --)
"${ostree[@]}" --repo="$deploy_root/repo" fsck
"${ostree[@]}" --repo="$deploy_root/local" init --mode=archive
"${ostree[@]}" --repo="$deploy_root/local" pull-local --untrusted \
  "$deploy_root/repo" core/a core/b
a=$("${ostree[@]}" --repo="$deploy_root/local" rev-parse core/a)
mkdir "$deploy_root/deployments"
"${ostree[@]}" --repo="$deploy_root/local" checkout --user-mode --force-copy \
  "$a" "$deploy_root/deployments/$a"
ln -s "deployments/$a" "$deploy_root/active"
```

Stage a new checkout completely and verify its identity/integrity before
activation. Stop the whole product, atomically replace active with a symlink to
the prepared checkout, then start a fresh product instance. Resolve the selected
checkout for the image's /opt/autoware mount before startup. Do not change active
under a running product that might load further resources through that path.
Rollback selects a retained compatible checkout and follows the same stop/start
sequence. The gate kills an actual force-copy preparation after observing files;
the previous selection remains unchanged and passes its complete gate afterward.
This does not establish crash-safe whole-OS deployment or bootloader rollback.

Keep writable vehicle identity/calibration outside deployments and never overlay
it with revision content. The fixture preserves synthetic records across A→B→A;
release-owned domain metadata changes with the selected tree. Compatibility here
means unchanged binary/state schemas and unchanged service definitions. Real
schema migration, credentials, remote authentication/signing, fleet rollout and
full domain-resource switching are deferred. No automatic OS or host service
installation is performed. See the
[adoption gate](../JOURNAL.md#2026-11-21-phase-724--ostree-application-tree-distribution).
