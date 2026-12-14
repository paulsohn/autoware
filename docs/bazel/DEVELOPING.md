# Developing Autoware with Bazel

Start here for daily work on packages that already support Bazel. Read a topic
reference only when your task needs it. Adoption sequencing belongs in
[PLAN.md](PLAN.md); experiment decisions and results belong in
[JOURNAL.md](JOURNAL.md).

## Prerequisites

Use Ubuntu 24.04 x86_64 and Bazelisk as `bazel`; `.bazelversion` pins Bazel.
Bazel supplies declared ROS, compiler and library dependencies. Start from a
shell without a sourced host ROS installation; do not install target
dependencies with apt, pip, rosdep or Ansible. Drivers and kernel devices remain
runtime prerequisites. ARM qualification status is in [PLAN.md](PLAN.md#phase-81-target-contract).

Keep machine-specific limits in ignored `user.bazelrc`:

```text
build --jobs=6
build --local_resources=cpu=6
```

Choose suitable limits and run heavy builds sequentially. A container is
optional; see the [development image](development/build-rules.md#development-image).

## Daily build, test, and run loop

Run from the repository root. Replace these labels with your component's
existing targets:

```sh
bazel build --config=cyclonedds @your_package//:library
bazel test --config=cyclonedds --test_output=errors @your_package//...
bazel run --config=cyclonedds @your_package//:node -- --ros-args
```

If your caller environment contains ROS or Python setup, use a clean shell or
prefix a command with:

```sh
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" bazel ...
```

Use logical module labels such as `@autoware_vehicle_msgs//...`, rather than
physical `//src/...` paths. Root `//...` does not discover local external modules;
select their labels explicitly. See [IDE target selection](development/build-rules.md#recursive-discovery-and-ide-targets).

Build the narrowest useful target while iterating. Prepare related packages
together and list their existing labels in shared invocations. Before committing,
pass each affected module's complete suite and relevant behavior checks. Keep
commits separate per module/package. A successful build establishes compilation
and linking, not working node behavior.

## Configurations

| Selection | Use |
| --- | --- |
| Default | Standalone rmw_agnocast for native products. See [runtime prerequisites](development/testing.md#agnocast-runtime-tests). |
| `--config=cyclonedds` | Select Cyclone DDS for ordinary ROS development. |
| `--config=runtime` | Use the bundled-Python bootstrap for native distributions and their checks. |
| `--config=linux-x86_64` | Select the explicit x86 CPU/ABI platform, independently of the host-derived default. |
| `--config=linux-aarch64` | Cross-build the qualified CPU targets; retain ordinary ARM binaries and separate native/cross output paths. |
| `--config=qemu` | Opt the selected [cross companion tests](../../bazel/tests/cross/README.md) into emulation; combine with `linux-x86_64` or `linux-aarch64`. Execution tools follow the worker platform. |
| `--config=expensive` | Opt in to costly system tests and distribution assembly; disabled by default. Select only the affected gate. |
| `--config=opencv-gui` | Enable OpenCV's declared Qt window backend when the target needs it. |
| `--config=fastdds` | Tier 2 compatibility checks at major milestones, only after explicit user approval. |

See the [execution matrix](../../bazel/tests/cross/README.md#execution-matrix-on-an-x86-worker)
for native versus emulated execution of ordinary and wrapped targets.

Agnocast execution requires the matching loaded kernel module, accessible
`/dev/agnocast` and the declared heap-hook launcher. Use the
[Agnocast test procedure](development/testing.md#agnocast-runtime-tests);
do not preload the Python test driver.

Reuse passing evidence for unchanged code/configuration. Simulator driving,
OCI exports and communication matrices are not routine checks for every edit.
When a required gate is affected, run it: a disabled or skipped test is not a
pass. See [expensive-target selection](development/testing.md#expensive-targets).

## Editing packages

Keep ownership clear:

| Location | Responsibility |
| --- | --- |
| `src/` | Component sources, package-local MODULE/BUILD rules and original upstream tests. |
| `third_party/` | Reusable dependencies, SDK providers, generic helpers and dependency patches. |
| `assets/` | Deployment-selectable resource providers and indexes. |
| `bazel/runtime/` | Runnable product composition, launchers and runtime configuration. |
| `bazel/deployments/` | Native, OCI and OSTree assembly and service definitions. |
| `bazel/tests/` | New Autoware integration tests, adapters and fixtures. |

Components use logical dependency labels and do not depend back on root product
labels. Root MODULE.bazel selects versions and local overrides. Prefer the
local source snapshot; add missing Bazel support instead of substituting an
older registry package. Keep each root local dependency adjacent to its override:

```starlark
bazel_dep(name = "autoware_vehicle_msgs")
local_path_override(
    module_name = "autoware_vehicle_msgs",
    path = "src/core/autoware_msgs/autoware_vehicle_msgs",
)
```

Follow the [declaration order and version rules](development/build-rules.md#dependency-declarations).
Use Starlark for build metadata/action declarations and declared execution tools
for content processing. Keep model and asset resources indexed by their owning
package; avoid HOME or absolute checkout paths. Preserve existing source and
original tests unless a demonstrated compatibility blocker or implementation
bug requires a separately validated fix. Keep declaration/argument ordering and
formatting unchanged outside the affected block.

For a message change, update its package's interface declarations/dependencies
and test generated consumers. The root `all_interfaces` collection follows
registered providers; it does not discover undeclared files. Follow
[interface declarations](development/build-rules.md#interface-declarations)
and the [package editing example](development/build-rules.md#editing-interface-packages).

## Verification and commits

- Build affected targets and run the module's complete existing suite plus
  relevant integration tests. Enumerate required `manual` tests explicitly;
  wildcard selection omits them.
- Use `--nocache_test_results` when fresh execution is required. External live
  fixtures have their own reservation, provenance and execution contracts.
- Probe devices, drivers and permissions from the test's actual environment.
  Missing prerequisites, skipped required cases and deferred failures leave
  the gate incomplete.
- For executable changes, check observable output and clean shutdown. Wait for
  the required operation to finish rather than adding a fixed sleep.
- Run targeted formatting/static checks only. Do not run pre-commit for this
  experiment. Documentation-only changes need link/diff checks, not runtime reruns.
- Use signed-off Conventional Commits. Keep compatibility fixes separate from
  Bazel rules; exclude caches, output trees, convenience symlinks and user.bazelrc.

See [validation details](development/testing.md#validation-and-commits) and
[original test adapters](development/testing.md#original-test-source-layout).

## Run and inspect a product

Choose the workflow you need:

| Task | Instructions |
| --- | --- |
| Launch RViz planning simulator; set pose, goal and Auto | [Planning simulator](development/simulation.md#universe-planning-simulator) |
| Source `install.bash` and use `ros2` CLI | [Native debugging environment](development/deployments.md#sourceable-native-debugging-environment) |
| Run the selected sensor-to-control recording | [Composed LiDAR replay](development/simulation.md#composed-lidar-replay) |
| Run native, OCI or OSTree products | [Deployment procedures](development/deployments.md) |
| Test against an external CARLA server | [External fixture contract](development/simulation.md#external-simulator-fixtures) |

Products carry their declared runtime closure. The selected replay uses CUDA
occupancy mapping even with CPU detection; it still requires a GPU/driver.
Use the product-specific prerequisites, not an assumption based on its name.

## Topic references

| Working on | Reference |
| --- | --- |
| BUILD/MODULE rules, interfaces, dependencies, nodes, Python, toolchains | [Build rules](development/build-rules.md) |
| Test selection, middleware, Agnocast, expensive gates, original suites | [Testing](development/testing.md) |
| Runtime indexes, debugging bundles, packaging, services, reproducibility | [Deployments](development/deployments.md) |
| CUDA, TensorRT, engine preparation/cache policy, models | [GPU and models](development/gpu-models.md) |
| Individual planners, inference nodes, fusion, RViz and solver integrations | [Package notes](development/packages.md) |
| Planning simulator, CARLA, LiDAR replay and load checks | [Simulation](development/simulation.md) |

Each reference has a contents list. Keep reusable conventions there; link to
PLAN/JOURNAL for adoption history and experiment evidence instead of duplicating it.
