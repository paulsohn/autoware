# Build rules and dependency conventions

[Developer guide](../DEVELOPING.md) · [Adoption plan](../PLAN.md) · [Experiment journal](../JOURNAL.md)

Use the sections relevant to the target you are changing. These are development procedures for targets with Bazel support.

- [Interface declarations and bridge plugins](#interface-declarations-and-bridge-plugins)
- [Build-support languages](#build-support-languages)
- [Source and package layout](#source-and-package-layout)
- [Dependency conventions](#dependency-conventions)
- [Editing interface packages](#editing-interface-packages)
- [Editing C++ utility packages](#editing-c-utility-packages)
- [Generated parameter libraries](#generated-parameter-libraries)
- [Native ROS component nodes](#native-ros-component-nodes)
- [Switchable standalone nodes](#switchable-standalone-nodes)
- [Embedded Python and plotting tests](#embedded-python-and-plotting-tests)
- [Editing Python and launch packages](#editing-python-and-launch-packages)
- [Development image](#development-image)
- [Dependency patches](#dependency-patches)
- [Native plugin libraries](#native-plugin-libraries)
- [Native subprocess utilities](#native-subprocess-utilities)
- [Launch resource composition](#launch-resource-composition)
- [Python providers in runtime compositions](#python-providers-in-runtime-compositions)
- [Target and execution platforms](#target-and-execution-platforms)
- [C++ runtime policy](#c-runtime-policy)
- [Python entrypoints and indexed resources](#python-entrypoints-and-indexed-resources)

## Interface declarations and bridge plugins

BUILD declarations define the interfaces supported by Bazel. Register an
interface and its dependencies explicitly when a consumer needs it. Undeclared
source files remain outside the build graph. An all-interface collection is
the declared dependency closure of its selected product roots.

Interface identities use package/kind/Name, where kind is msg, srv or action
from the source extension. Nested source categories such as msg/object_recognition/
do not add a ROS namespace; consumers use the generated package/msg headers.

Maintain the top-level selection in `bazel/interfaces/BUILD.bazel`. Each
`ros_interface_package(cc, shared, roots = ...)` entry pairs the package's
explicit C++ and shared-provider targets once. Its default selection is the
whole `cc` interface closure; supply `roots` to select individual interfaces.
An explicit roots list remains a fixed subset when other interfaces are added
to the package. Expand that list or select the whole provider when the product
starts consuming more of the package.
For example:

```starlark
ros_interface_package(
    "@your_interfaces//:cc",
    "@your_interfaces//:cc_shared",
    roots = ["@your_interfaces//msg:YourMessage"],
)
```

`ros_interface_set(packages = [...])` combines those entries. Its optional
`roots` override can select application targets; collection follows their
declared `deps`, not actual C++ type usage. The corresponding package providers
must still be declared explicitly. No labels are guessed from interface names.

`//bazel/interfaces:all_interfaces` exposes the metadata closure, merged
`CcInfo`, shared-library provider and runtime files. A compiled consumer can
use that target in both `deps` and `dynamic_deps`; a metadata-only consumer can
read `RosInterfaceSetInfo`. Agnocast declares only `interface_set` on its plugin
macro and supplies its own Agnocast/RCLCPP dependencies internally. Package
registration belongs only in the central selection, not the plugin BUILD file.
The collection has no Agnocast dependency. The plugin rule iterates the interface
provider during analysis and uses native `expand_template` actions to produce
typed C++ factories under that target's output directory, then compiles and
links `libagnocast_bridge_plugins.so` in the same graph. It reuses the upstream
C++ templates and helpers without invoking the ROS verb, a Python renderer,
or a generated CMake package. On Lyrical, each service also gets a pub/sub
plugin for its synthesized `<Service>_Event` message, using the service header.
It accepts message and service interfaces; action bridges are unsupported.
Interface discovery does not use `AMENT_PREFIX_PATH`.

Python/introspection consumers use `//bazel/interfaces:all_interfaces_python`.
The same package entries supply generated Python bindings and resource indexes;
there is no second package list. Ordinary `:cc` providers default to sibling
`:py` and `:ament_index` targets. Supply `python` and `index` explicitly for
nonstandard providers, as for grid_map. These are package-wide providers even
when metadata roots select fewer types. Declared interface dependencies forward
their indexes transitively, so nested message definitions remain discoverable.
This optional projection does not add Python dependencies to C++ consumers.

Test the plugin library with the kernel module available:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --strategy=TestRunner=local \
  --run_under=//bazel/agnocast:with_runtime --nocache_test_results \
  //bazel/agnocast:bridge_plugins_test
```

After approval, add `--config=fastdds` for a major-milestone compatibility gate.
The test uses the production BridgeLoader to select the declared
shared library and checks payloads in
both directions for standard/local messages, a service, and its event message.
Publisher peers run in separate processes because bridge subscriptions ignore local
publications. Add returned bridge callback groups to the mixed executor
explicitly; the factories create them with automatic registration disabled.
Run the complete template naming checks with
`bazel test //bazel/agnocast:template_tests`.
Run `bazel test @agnocastlib//... --local_test_jobs=1` without a global
preload. The five mocked unit groups and mocked executor integration stay
unpreloaded; kernel integration groups use their own component-owned heap-hook
launchers, and allocator integration supplies its mock before the hook.
Inspect explicit upstream skips in the test XML instead of treating a green
target as coverage for unsupported behavior.

The root runtime index composes the plugin library, heap hook, discovery agent,
configurator and component resources. Keep these payloads in test/application
`data`, not a `--run_under` tool's data, to preserve target RMW selection.
`with_runtime` sets resource and library paths before final-process startup;
Python launch tests use `launch_suite.py` to apply preload only after Python's
bootstrap. Use explicit nonempty `export_name` values on root ament indexes.
Component modules register executable aliases under `lib/<package>` using
`register_ament_files`, so launch and automatic agent startup find them.

Run all seven functional launch targets, the communication matrices and service
arrangements with the same runtime wrapper and `--local_test_jobs=1`. The
matrix targets are `//bazel/agnocast:matrix_1to1` (128 QoS/order/transport
configurations) and `//bazel/agnocast:matrix_2to2` (three modes × eight process
layouts); `//bazel/agnocast:launch_services` covers nine arrangements. Matrix
logs, immutable configuration copies and per-case JUnit reports are retained
under each target's `test.outputs` directory. They do not edit source YAML or
invoke the upstream colcon shell runners.

Keep Python extension metadata consistent with setup.py/setup.cfg. Build and
run `//bazel/agnocast:ros2` for the product's CLI/runtime closure; package-level
`@ros2agnocast//:ros2` supplies the extensions without the product resource
assembly.

## Build-support languages

Use Starlark for providers, dependency traversal, configuration, and action
declarations. Generate metadata already known during analysis with
`ctx.actions.write`. Use `ctx.actions.expand_template` for substitutions and
`ctx.actions.symlink` for declared file links. Prefer established packaging rules
over custom assembly scripts.

Prefer standard rules and maintained upstream helpers for tests too. Add a local
test macro or launcher only for a demonstrated gap that those rules do not cover;
reuse an existing thin launcher where practical, preserve the ordinary compiled
target and original assertions, and document the exception. Avoid adding custom
test-rule families merely to supply environment settings.
Keep application libraries such as Matplotlib in dependency and configuration
declarations. A language/runtime boundary such as C++ embedding Python can
justify a generic adapter; an application library does not justify its own
test-rule family.
Minimize changes under third_party/ and prefer the pinned BCR/RCR definitions.
Keep necessary fixes narrowly scoped and suitable for upstream porting, preserving
the dependency's public API whenever possible. Source components should consume
standard dependency interfaces rather than become tied to a local fork's helper
API. Preserve consumer-facing imports, APIs and target contracts; acquisition
and source-versus-wheel selection are provider implementation choices. Do not
replace a qualified acquisition path solely to adopt pip or pip_ros when neither
consumer behavior nor build coverage improves.
Put product/test runtime composition under bazel/; a useful upstream API
proposal need not become an application dependency before upstream accepts it.

Check provider metadata with a Starlark analysis test. Keep executable tests for
generated-file contents, imports, serialization, resource lookup, and runtime
behavior. For example, `//bazel/interfaces:descriptor_test` checks declared
package/type identities through `RosInterfaceSetInfo`. It does not inventory
unregistered source files or replace the interface consumer tests.

Use declared execution tools for file parsing, hashing, archive transformations,
SDK APIs, and code generation that runs a compiler or library. Select build tools
with `cfg = "exec"` where a rule declares an executable attribute. Ordinary rule
analysis cannot read file contents or execute programs. Moving Python into a
Starlark string or replacing it with shell does not remove an execution tool.

Repository rules can use Bazel's native download and extraction APIs for pinned
external inputs. Preserve the distinction between fetching inputs and building
target outputs. Verify that extraction preserves the file and archive metadata
needed by consumers.
The [Debian payload provider](../../../third_party/deb_payloads/README.md) uses
`repository_ctx.extract(type = "zst")` to retain raw tar bytes for assembly.
Using `type = "tar.zst"` would unpack the tar and change that contract.

The interface collector, Agnocast factory expansion, runtime Python manifest,
and launcher template expansion already use these native Starlark actions.
Their runtime consumers remain executable programs.

## Source and package layout

Source snapshots under `src/` are ordinary tracked files imported as squashed
git subtrees. Edit them in place. Do not run `vcs import` or `vcs pull` into
`src/`.

Keep:

- workspace-wide Bazel support under `bazel/`;
- package-owned `MODULE.bazel` and BUILD files beside package source;
- original upstream tests in their existing package directories;
- newly added component tests, adapters and fixtures under `bazel/tests/<package>/`;
- regression tests for a local dependency patch or rule definition may stay with it in `third_party/<module>/`;
- use `bazel/tests/third_party/<module>/` for consumer contract tests of BCR/RCR rules used as published.
  A typical example is a regression test retained after the registry ships a fix and the local patch is retired;
- root-level integration test targets and verification archives under `bazel/tests/`;
- runnable product composition, launchers and runtime configuration under `bazel/runtime/`;
- native bundles, OCI/OSTree assembly, install layouts and service definitions under `bazel/deployments/`;
- only the optional builder bootstrap recipe, `dev.Dockerfile`, under `images/`;
- integration strategy and evidence under `docs/bazel/`.

Deployment targets consume the product's declared runtime closure; maintain
one selection of application resources. Runtime products and source components
must not depend on deployment formats or test targets. Tests may consume both
products and deployment artifacts, with their verification companions marked
testonly. Reusable SDK/build support stays with its third-party owner.

Interface collection and product plugin assembly belong under `bazel/`.
Assemble interface sets with `//bazel/interfaces:interfaces.bzl`; bridges,
loggers, and other root-module consumers can share the same provider. A
separate autoware_bazel source repository is deferred until a concrete need
justifies it. Components export their own inputs and never depend back on
metarepository paths. The workspace owns release selection and local
overrides; resolve rule-owned labels in their defining module.

Do not extend `repositories/`, `docker/`, or `ansible/` for Bazel work; they are
reference implementations for the existing build and deployment.

## Dependency conventions

### Repository dependency layers

| Location | Owns | May depend on |
| --- | --- | --- |
| bazel/ | Product composition, interface collections and standalone integration tests | src/ component modules, assets/ resource providers and third_party/ providers |
| src/ | Component-specific source/build definitions and original upstream tests | Other component modules, public asset modules and reusable third-party providers |
| assets/ | Deployment-selectable resource inputs, metadata and resource indexes | Generic registry/build providers; no application or product targets |
| third_party/ | Independent SDK/dependency definitions, generic runtime/test helpers and dependency patches | Registry/toolchain dependencies and other reusable providers |

With arrows meaning "supplies inputs to", the layers are
(BCR/RCR + third_party/) -> src/ -> bazel/, plus assets/ -> src/ and bazel/.
Asset modules/resource packages use the `_asset` suffix. A component may declare
a logical asset-module dependency and consume its public index; keep physical
asset paths/revision selection in root overrides, with no component-to-root labels.
See the [asset convention and deployment sketch](../../../assets/README.md).

The root owns version selection from third_party/, registry releases and local
overrides. Consumers use logical module targets, not paths into their parent's
bazel/ directory. Root selects the CUDA fragment from
third_party/cuda/cuda.MODULE.bazel and the local TensorRT module from
third_party/tensorrt; .bazelrc keeps product/compiler/architecture selection.
Reusable pins and compatibility support live with the dependency they describe;
this does not transfer product selection to components or SDK consumers.
TensorRT is a standalone module; CUDA remains a root-included configuration
fragment with reusable build/patch support, without an artificial facade module.
Generic SDK test launchers belong with the SDK; Autoware-specific integration
adapters and fixtures remain under bazel/tests/.

### Recursive discovery and IDE targets

The root .bazelignore excludes src/, assets/ and standalone third-party module
directories from the main repository's recursive package discovery. Those
directories are consumed through local_path_override and their logical module
labels. Keep this list updated when adding a standalone module outside the
already excluded src/ and assets/ trees; keep metarepository-owned third-party
helpers available under their normal //third_party/... labels.

Do not load the same standalone BUILD through its physical parent-repository
path. For example, use @spconv//:spconv or @spconv//..., rather than
//third_party/spconv:spconv. The latter applies the root repository mapping to
module-owned .bzl loads, so dependencies declared only by spconv can appear
missing. Adding private SDK dependencies to the root does not correct that
repository boundary.

For IDE integration, select the runnable/library targets being developed and
their dependency closure, or explicitly include the relevant @module//...
roots. Root //... discovers metarepository packages; it does not enumerate
external modules, including local overrides. Excluding a physical directory
from root discovery leaves its module targets available. These are Bazel label
conventions; configure the IDE's target selection accordingly.
See Bazel's [target patterns](https://bazel.build/run/build#specifying-build-targets)
and [.bazelignore](https://bazel.build/run/bazelrc#bazelignore) documentation.

### Dependency declarations

Group root MODULE.bazel declarations by ownership: BCR/RCR and Conda inputs,
third_party providers, core sources, Universe sources, launcher sources, then
root Bazel product configuration. Keep asset, model and sensor resource
providers between third_party and core sources. Put SDK includes with
third_party and product includes with bazel at the end. Within each group,
place prerequisites before consumers where possible. This layout does not
change Bazel's dependency resolution. Each local
`bazel_dep` omits its version and is immediately followed by its matching
`local_path_override`:

```starlark
bazel_dep(name = "autoware_vehicle_msgs")
local_path_override(
    module_name = "autoware_vehicle_msgs",
    path = "src/core/autoware_msgs/autoware_vehicle_msgs",
)
```

The override selects the local module for every dependent, including those
requesting published versions. Bazel bypasses registry metadata and source
lookup for that module. An invalid local path fails without registry fallback.
Every independent consumer root must supply its own overrides. Bazel ignores
overrides declared by dependency modules and does not discover local checkouts.
See [Bazel's non-registry overrides](https://bazel.build/external/module#non-registry-overrides)
and [the documented versionless pair](https://bazel.build/external/migration#introduce-local-repositories).

Place other module overrides immediately below their matching `bazel_dep`,
with any rationale comment attached to the override. This includes registry
version and patch overrides. Keep overrides for transitive-only modules in a
separate labeled block. Do not add a direct dependency just to place an
override. Repository overrides through `override_repo` stay with their module
extension configuration.

`bazel/deployments/deployments.MODULE.bazel` is an included root-module fragment,
not a standalone module. It declares the pinned `@ubuntu_runtime` repository
used by OCI image targets. Keep its include at the end of the root manifest.
Moving the include does not change that repository's digest or the image rules.

Use the local source snapshot for every supported package present under src/.
Use the ROS Central Registry for dependencies absent from the source checkout.
A local Autoware package owns a package-local Bazel module. The root module
selects the local snapshot with `local_path_override`; version metadata lives in
the package-local module.
Package-local ROS dependency requirements may use `0.0.0` when a root local
override supplies the source or that placeholder actually exists in the registry.
The root selects concrete external releases and local source overrides.
For build-rule dependencies such as rules_python, declare a published minimum
version in component modules. A higher root bazel_dep does not bypass discovery
of nonexistent child versions. Correct locally owned declarations rather than
adding a single_version_override solely to hide an invalid version request.

For an external registry package that resolves to 0.0.0 without BUILD rules,
inspect registry metadata and published overlays before introducing a provider.
Pin a usable published release at root while keeping component requirements at
0.0.0; validate that dependency's original suites and its affected consumers.
The source-only placeholder is not evidence that every registry release lacks
support.

Removing a local override requires an explicitly requested source-selection
comparison and a compatible registry version. It is not part of the normal
developer loop. Add missing Bazel definitions when adopting a required local
package; absence of those definitions is not a reason to use registry sources.

When changing a registry/provider version, inspect its transitive build-rule
requirements as well as its source version. Avoid incidental upgrades of shared
rule/toolchain baselines; validate the accepted dependency and affected consumers.
Header-only providers must declare transitively included template files such as
.tcc/.ipp, alongside .h/.hpp files; export the complete upstream include tree
where appropriate.

For a C++ consumer using generated ROS libraries, pair compile and runtime
dependencies:

- depend on the generated package's `:cc` target;
- add its `:cc_shared` target to `collect_transitive_dynamic_deps`.

This preserves the RCR shared-library layout required at runtime.

NDT's kernel, node and C++ test consumers use the same SSE4.2 options on x86_64
because Eigen/SIMD settings affect their shared data layout. Keep those options
consistent when adding a direct C++ consumer. The OpenMP runtime is a Bazel-built
LLVM archive, imported by the package-local `:openmp_runtime` target; do not add
host `-lomp` search paths. Its kernel compiles with `-fopenmp`.

## Editing interface packages

To add a message or service to a supported package:

1. Add the `.msg` or `.srv` source and a matching `ros_message` or `ros_service`
   declaration in its interface directory's BUILD.bazel. Declare every
   referenced interface target in that rule's `deps`.
2. Add that target (for example, `//msg:NewMessage`) to the package-root
   `default_generators(deps = [...])` list. This registers it in the generated
   aggregate `:cc` target. Preserve existing entries.
3. For a newly referenced external package, update package.xml, MODULE.bazel,
   and `default_generators.dependencies` as appropriate.
4. Build the package's generated targets and affected consumers. If its `:cc`
   target is already a collector root, the new interface appears in
   `//bazel/interfaces:all_interfaces` through that dependency path. Build
   `//bazel/agnocast:plugins` to instantiate the expanded plugin set.

For example:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel build @your_package//... //bazel/interfaces:all_interfaces \
  //bazel/agnocast:plugins
```

Mixed packages containing nodes and interfaces work the same way. When the
collector root is a node or library, the new interface must be reachable
through that target's `deps`. If a package is not reachable from any root,
add or update its central `ros_interface_package` entry, including the selected
roots and explicit compile/shared providers. The plugin consumer needs no
matching list update.
For a mixed package, select the generated providers directly, for example:

```starlark
ros_interface_package(
    "@autoware_planning_validator//:cc",
    "@autoware_planning_validator//:cc_shared",
)
```

The package's node/plugin library remains a separate target. Its generated
interfaces, owned package index and implementation may share one Bazel module;
collecting the generated provider does not require linking the node into the
bridge. Register service-only providers too, such as the AD API version service.
The descriptor test checks canonical identities and selected supported types;
it does not check source-directory completeness or discover undeclared files.

Keep collection roots independent of the plugin library to avoid a cycle.
An interface source that is not registered remains outside the Bazel build.

When changing a `.msg` or `.srv` file, keep three dependency declarations
consistent:

1. retain manifest-level package dependencies in the package-local
   `MODULE.bazel`;
2. list every directly referenced interface target in the individual
   `ros_message` or `ros_service` rule;
3. list every package referenced by generated types in
   `default_generators.dependencies`.

Do not add a manifest-only dependency to generator inputs when no current
interface references it.

For a registered interface provider, keep a product-owned serialization check
under `bazel/tests/<package>/BUILD.bazel`:

```starlark
load("//bazel/tests/ros_interfaces:defs.bzl", "interface_serialization_test")

interface_serialization_test(package = "your_package")
```

Run `bazel test --config=runtime --config=no-agnocast
//bazel/tests/your_package:all` alongside affected native consumers. The helper
round-trips the generated public message types and service Request/Response/Event
types through native CDR support. Preserve package-specific payload tests too;
default-value round trips do not establish nondefault payload or service behavior.
This check does not inspect undeclared source files or enforce registration.

Build the complete generator surface, not only a C++ consumer:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel build @autoware_package_name//...
```

Then run a consumer that constructs or transports the changed type. At an
approved major milestone, repeat the bounded build and consumer test with
`--config=fastdds`.

## Editing C++ utility packages

Build and test a locally selected package through its external-repository
label, which exercises the same module boundary used by its consumers:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --nocache_test_results @autoware_utils_math//...
```

Package-owned tests must declare their test framework as a normal direct module
dependency. Bzlmod ignores `dev_dependency` declarations in a module when that
module is consumed from the root workspace, including through a
`local_path_override`.

For C++ tests that do not supply their own main, depend on
`@googletest//:gtest_main`. Use `@googletest//:gtest` when the existing test
sources already define main.

A `cc_library` declares the RCR compile target, such as
`@rclcpp//:rclcpp_library`, in `deps`. Put the corresponding shared-library
target, such as `@rclcpp//:rclcpp`, in the `collect_transitive_dynamic_deps`
closure of each final `cc_binary` or `cc_test`. The library rule itself does not
accept `dynamic_deps`.

Apply the same pairing to generated services and directly used C libraries.
For example, compile logging utilities with `@logging_demo//:cc` and
`@rcutils//:rcutils_library`, then include `:cc_shared` and `:rcutils` in the
final executable's dynamic dependency closure. Declare dependencies referenced
by a public header directly even when another library also brings them into the
transitive graph.

Use a ROS dependency version of `0.0.0` in a package-local module only when the
root graph also selects a concrete release. A standalone `0.0.0` RCR module can
be a source-only compatibility stub with no BUILD overlay. If analysis reports
that the external repository has no BUILD package, inspect the resolved module
and pin the matching concrete RCR release at the root rather than inventing
labels for the stub.

When a header-only library sits above a local compiled library, its final
executables must still collect the shared ROS closure needed by that compiled
library. Static `cc_library` propagation supplies compile and link inputs, but
does not replace the RCR `cc_shared_library` runtime providers.

For Boost headers already mapped by the pinned rosdistro, use its narrow target
rather than adding the BCR umbrella module. For example, UUID consumers use
`@rosdistro//cc:boost.uuid`.

Package resources accessed through ament_index_cpp or ament_index_python need
an `ament_index` target from `@rosdistro//ament:defs.bzl`, with `package_xml`
and the required resources in `data`. Add that index to the consuming test or
binary's runtime `data`; it supports package-share lookup from runfiles without
sourcing a host ROS installation. For example, run the vehicle calculator with
its default indexed YAML:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel run @autoware_vehicle_info_utils//:min_turning_radius_calculator
```

Geography consumers can use `@autoware_geography_utils//:runtime_dynamic_deps`
for its shared-library closure and `:geoid_grid` as a declared data file. Set
GEOGRAPHICLIB_GEOID_PATH to the grid's runfiles directory in the consuming
process when EGM2008 is selected. Do not rely on an apt-installed geoid dataset.
The geography suite runs both grid-present and deliberately grid-absent cases;
the GNSS suites run against the real grid without skipping height conversion:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --nocache_test_results @autoware_geography_utils//...
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --config=no-agnocast --nocache_test_results @autoware_gnss_poser//...
```

Ordinary RCLCPP component behavior tests need no Agnocast preload or bridge.
For root Python consumers of generated messages, set LD_LIBRARY_PATH=lib on
the py_test so transitive C introspection libraries resolve from the declared
runfiles prefix at process startup. Keep component resources and shared
libraries in data through its ament_index. For example:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --nocache_test_results --strategy=TestRunner=local \
  //bazel/tests:crop_box_filter_test
```

Tests using the compiled helpers or parser from autoware_test_utils declare
`@autoware_test_utils` in deps and `@autoware_test_utils//:runtime_dynamic_deps`
in dynamic_deps. Add its `:ament_index` to data for config, parser fixtures and
map URI resolution; do not use checkout-relative resource paths. Its optional
visualization header is not currently exported by these compiled-helper targets.
Use a test fixture to own ROS init/shutdown when the source has no custom main,
so context cleanup also runs after failed assertions.

## Generated parameter libraries

For an already-supported package using generate_parameter_library, load its
macro from `@generate_parameter_library//:defs.bzl`, pass the original parameter
schema as yaml_file, and depend on the generated target from the component.
The macro emits include/<package>/<target>.hpp using a Bazel execution tool.
Keep parameter defaults, validation and runtime configuration in the original
schema/config files; do not check in a manually generated replacement header.
Consumers using its runtime helpers include the generator package's rsl and
rclcpp_lifecycle shared providers in their dynamic dependency closure.

## Native ROS component nodes

For a component deriving directly from rclcpp::Node, use
`rclcpp_components_register_node` from `@rclcpp_components//:defs.bzl`. Supply
its shared component and plugin, and set `node_name` to generate the executable.
Register `<name>_record` in the package's ament_index and install the executable
through register_ament_files. Keep package-specific shared-library names so
libraries from multiple components can coexist in a runtime prefix.

Python integration peers need their C message type-support libraries available
to dlopen as well as their generated Python modules. Declare the package
ament_index in the consuming Python program's data and its integration test
data. Check that their runfiles expose the exercised shared
libraries. Set the test's `LD_LIBRARY_PATH` to `lib`; `--run_env` settings
alone do not configure a native py_test environment. Native ROS-only nodes do
not interpret ENABLE_AGNOCAST as a backend switch.

When a launch starts an RCR component container, declare its executable-bearing
runtime provider. For the selected RCR, @rclcpp_components//:ament_package
supplies component_container_mt and its libexec layout; :ament_index contains
only test component metadata. A package exporting such a launch should compose
the runtime provider in its resource closure, so consumers need no host ROS.

## Switchable standalone nodes

Tests of wrapper endpoints must dispatch callbacks with the selected backend's
executor. Agnocast dispatches in spin(), not inherited RCLCPP spin_some(). For
bounded tests, spin asynchronously, cancel and join before inspecting received
data or destroying endpoints, and synchronize callback-written state.


For a wrapper-derived node using AgnocastOnlyCallbackIsolatedExecutor and a
SingleThreadedExecutor fallback, load `autoware_agnocast_node` from
`@autoware_agnocast_wrapper//:defs.bzl`. Supply the shared component, plugin class,
package name and executable name. The ROS fallback defaults to SingleThreadedExecutor;
set `ros2_executor = "MultiThreadedExecutor"` when the component needs callbacks
in separate groups to progress during a blocking service operation. Match the
component's existing executor contract. Add its `<name>_components` and `<name>_plugin`
records to the package's ament_index; register the executable under lib/<package>
with register_ament_files. For a component deriving from rclcpp::Node, set
`agnocast_only = False` to select CallbackIsolatedAgnocastExecutor and its
get_node_base_interface contract; do not cast it to wrapper::Node. Other
executor pairs need explicit support before use. Set
`agnocast_executor = "single_threaded"` for AgnocastOnlySingleThreadedExecutor
(or SingleThreadedAgnocastExecutor with `agnocast_only = False`); the default
remains `"callback_isolated"`.

For a component requiring an SDK-aware native launcher, pass its binary factory
as `binary_rule`, for example `binary_rule = tensorrt_cc_binary`. The factory
must accept `name`, `srcs`, `data`, `deps` and `dynamic_deps`. The wrapper still
owns the generated main, executor selection and plugin records. Declare the SDK
in the component module; keep it out of the generic wrapper module.

A constructor may shut down its context after one-shot preparation. Generated
mains check wrapper::ok() before creating an executor and retain node-before-loader
destruction. Factory lookup and construction exceptions still return failure.
Run //bazel/tests/autoware_agnocast_wrapper:constructor_shutdown_test after
changing this lifecycle, together with the wrapper's complete original suites.

Keep added behavior sources and fixtures under bazel/tests/<package>/. Root
targets select product runtime dependencies; package BUILD files expose original
upstream suites without introducing component-to-root labels.
Run ordinary RCLCPP fixture suites with --config=no-agnocast. Standalone
behavior targets explicitly select and verify their native child's backend:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --nocache_test_results --test_output=errors \
  --local_test_jobs=1 --strategy=TestRunner=local \
  --run_under=//bazel/agnocast:with_runtime \
  //bazel/tests:vehicle_velocity_converter_agnocast_test
```

The enabled child needs /dev/agnocast, the declared heap hook and root bridge
runtime; the Python peer stays unpreloaded. The matching `_rclcpp_test` target
selects the RCLCPP backend. Check unittest logs for case totals; the acceleration
targets each run two cases while Bazel's fallback XML records one invocation.

## Embedded Python and plotting tests

Build native embedding code against `@rules_python//python/cc:current_py_cc_headers`
and `:current_py_cc_libs`. Use `@autoware_pyplot` for the C++ plotting API and
`@autoware_test_utils//:visualization` for its optional plotting helpers.
Run the original suites with the root runtime launcher:

```bash
bazel test --local_test_jobs=1 --nocache_test_results --test_output=errors \
  --run_under=//bazel/tests:with_python \
  @autoware_pyplot//... @autoware_trajectory//... @autoware_route_handler//...
```

The launcher supplies Bazel's Python and wheel paths, the root-selected GNU runtime,
headless Agg rendering and a writable font cache. Use normal Python extension
symbol lookup so wheel exceptions share the native process's runtime bindings.
For ARM suites, use the [VM guest launcher](../../../bazel/tests/cross/vm/README.md#guest-runtime-launchers)
instead of executing an ARM Python launcher on the native worker.
Do not force RTLD_DEEPBIND here: mixing a wheel's GCC unwinder with the native
LLVM exception-context accessors caused a plotting crash; see the
[loader experiment](../JOURNAL.md#gnu-python-loader). Figures are retained in each
test's undeclared outputs; GTest writes the normal XML
report. Keep PLOT enabled and trajectory's ENABLE_TEST_PLOT=1 setting. The original
route-handler suite includes one upstream-disabled case, reported separately.

For the learning-based vehicle connector, InterconnectedModel owns its Python
interpreter. Create the model before using Python APIs, and do not wrap it in a
second scoped_interpreter. Python-owned submodels must be released before
interpreter shutdown. Run its root integration fixture with the same launcher:

```sh
bazel test --config=runtime --config=no-agnocast --nocache_test_results \
  --run_under=//bazel/tests:with_python \
  //bazel/tests/autoware_learning_based_vehicle_model:embedding_test
```

## Editing Python and launch packages

Declare the Python library's complete source set and direct runtime imports in
its package-local BUILD file. Reuse RCR Python targets and its pinned pip hub;
do not install dependencies with host pip. Keep generated ROS Python interfaces
as namespace packages: the workspace disables implicit initializer creation
across the graph, because an empty transitive __init__.py can hide generated
message imports.

Keep CLI/launch extension metadata in the runfiles dependency closure and
consistent with setup.py or setup.cfg. Adding a Python class alone does not
register a command or frontend extension. The Agnocast CLI builds its metadata
from setup.py; the wrapper carries its frontend registration as explicit BUILD
data and supplies setup.cfg to its install metadata.

Run each package's complete Python suite, for example
`bazel test @ros2agnocast//:tests` or
`bazel test @autoware_agnocast_wrapper//:launch_tests`. Check the pytest summary
in test.log for case totals; the current RCR pytest launcher leaves Bazel a
single fallback XML case for the invocation. Package resource metadata does
not replace a Python provider dependency such as `@agnocast_cie_config_msgs//:py`.
For recording/schema consumers, also include each selected package's
`:ament_index` in runtime data. Local `rosidl_ament_package` declarations depend
on their own generator's `:ament_index` to retain generated IDL and resource
markers. Python imports alone do not provide message definitions to rosbag.

Use `bazel run //bazel/agnocast:ros2 -- agnocast version` for the composed CLI.
Verify discovery, echo and recorded schema/payload with:

```bash
bazel test --strategy=TestRunner=local \
  --run_under=//bazel/agnocast:with_runtime \
  --nocache_test_results --test_output=errors //bazel/agnocast:cli_runtime_test
```


Python launch drivers must start without the allocator preload. Apply it after
interpreter startup to the launched native processes, as the root launch
adapter does. Preserve the host PID namespace for kernel-backed launches and
run configurator/socket tests sequentially so they do not compete for their
well-known Unix-domain socket.

## Development image

The optional base image provides bootstrap tools for running Bazel builds.
Source, Bazel-managed dependencies and application outputs are supplied or
created when the container runs. Keep deployment-image rules under
bazel/deployments/; images/dev.Dockerfile is the only file under images/.
Do not maintain an image containing a prebuilt workspace or populated Bazel
cache. A source mount and persistent cache volume support normal incremental
development; an offline/prepared image needs a separate concrete requirement.

Build the development image when its definition changes:

```bash
docker build -f images/dev.Dockerfile -t autoware-bazel-dev:bootstrap .
```

The Dockerfile pins its Ubuntu base and Bazelisk version, but its bootstrap apt
packages come from live repositories. Record the built image digest when an
exact bootstrap environment must be preserved. Target dependencies remain
selected by Bazel; this image does not replace their pins or host kernel/device
prerequisites.

Use a named cache volume and mount the source read-only for build validation.
Use a writable source mount when editing inside the container. Disable
convenience symlinks for a read-only workspace:

```bash
docker volume create autoware-bazel-bootstrap-cache
docker run --rm \
  -v autoware-bazel-bootstrap-cache:/home/ubuntu/.cache \
  -v "$PWD:/workspace:ro" \
  autoware-bazel-dev:bootstrap \
  bazel test --experimental_convenience_symlinks=ignore \
  --nocache_test_results //path/to/package:target_test
```

Fast DDS compatibility checks require explicit approval before adding
`--config=fastdds` to the Bazel command.

## Dependency patches

Keep dependency patches with their owner under `third_party/<dependency>/`
(optionally in a `patches/` subdirectory) and apply them through a pinned module
or repository override. Before the diff in each patch file, document the affected
module/version and target, observed failure, why the change fixes it, its scope,
verification commands/results or their journal reference, and upstream status
or tracking reference. Update this preface when the patch or its validation
changes. Verify that Bazel can still apply the documented patch.

## Native plugin libraries

Keep the original plugin XML and its exported base-package category. Build a
cc_shared_library with shared_lib_name matching the XML library path, then
register it through ament_index(libraries=[...], plugin_categories={"plugins.xml":
"base_package"}). The map key is the XML label; the value is the package passed
to pluginlib::ClassLoader. Consumers declare the plugin package's :ament_index
as data so the XML, resource record and library are available in runfiles.
Do not add a component-to-root label or scan the host ament environment.

Give auxiliary shared libraries package-specific shared_lib_name values too.
Independent CUDA helpers named :gpu_preprocess must not both become
libgpu_preprocess.so: different Bazel repository labels do not give their ELF
SONAMEs different identities. Preserve the component project's library names
and inspect both SONAME and DT_NEEDED when composing native SDKs.

Provide package_xml: pluginlib reads the enclosing manifest to identify the
provider even when its XML/resource record is present. For test-only plugins,
expose a test-specific ament_index view with the original package.xml and required
runtime indexes. A test selects that view instead of the production view for
that package. Keep test plugin DSOs in data; prelinking them into a loader
executable changes factory ownership and does not prove runtime discovery.

Validate each factory through a real consumer, including discovery and clean
shutdown. For behavior planners, loading uses the fully-qualified plugin class;
unloading uses the module name (stop_line). Run
//bazel/tests:behavior_velocity_planner_standard_runtime_test and
//bazel/tests:behavior_velocity_planner_experimental_runtime_test with
--config=no-agnocast after changing their plugin assembly.
When a native component uses the broad `@autoware_utils` facade, include
`@autoware_utils//:runtime_dynamic_deps` in its dynamic-dependency aggregate.
Header-facing dependencies can still pull static SDK objects into a DSO;
PCL, VTK and Qt globals must remain in their existing shared owners.
Check actual ELF exports/dependencies and unload multiple components together;
a standalone process exiting once does not exercise cross-DSO ownership.
The parking-component ownership regression is
//bazel/tests/autoware_freespace_planner:unload_test.

Give independent components separate runtime dependency providers. Image transport
constructs pluginlib loaders during library initialization, so image consumers
carry @image_transport//:ament_index_plugin in their indexed data. Visualization
consumers use :roi_runtime_dynamic_deps for the image component and
:map_runtime_dynamic_deps for the map component. This keeps each consumer's
shared libraries and runtime metadata aligned with its actual inputs.

Expose reusable plugin-package algorithms through a package-owned `cc_library`.
Have the plugin implementation and other components depend on that provider,
with shared SDK libraries supplied by the existing runtime dependency aggregate.
For example, `@autoware_behavior_velocity_intersection_module//:utils` owns
`src/util.cpp`; both the intersection plugin and roundabout consume it.
Factory registration remains in each package's plugin implementation.

Roundabout also indexes its original `ttc.py` plotting command. Use
`bazel run --config=runtime @autoware_behavior_velocity_roundabout_module//:ttc.py -- --help`
to inspect its arguments. Recording uses `--save` and flushes its GIF on
interruption. The GUI requires an accessible DISPLAY and XAUTHORITY. Validate
the registered command as its own process, including its startup environment,
message/resource closure and shutdown. Its complete gate is
`//bazel/tests/autoware_behavior_velocity_roundabout_module:all`; the plotting
test exercises real ROS inputs, recording and shutdown before any data arrives.

CPU filter consumers compile against
@autoware_pointcloud_preprocessor//:pointcloud_preprocessor_filter_base and link
through its :filter_base_runtime_dynamic_deps provider. Header-only consumers
can use :filter_base_headers. This preserves the original helper shared-library
boundary without depending on the complete filter-plugin DSO. The package owns
the helper, compiled utility roots and shared SDK delegation; products select
versions and compose consumers.

Consumers needing only point-cloud layout checks compile against
@autoware_pointcloud_preprocessor//:pointcloud_layout_library and link its
:pointcloud_layout shared owner. The filter-base provider re-exports this API
and delegates to the same owner. This keeps utility-only consumers independent
of filter components and their compiled geometry/math libraries.

Keep existing test helper sources in testonly libraries rather than linking
planning test managers into production components.
Unused test-helper dependencies can embed separate GoogleTest globals in
production DSOs and cause exit-time double frees. Check the actual shared owners
and clean process exit when diagnosing this failure.

For dependency repositories containing several ROS packages, give each ament
index and interface declaration an explicit ROS package identity (`export_name`
and `package` in RCR rules). Keep original package/library names independent
of Bzlmod repository names. Publish a transitive dynamic-dependency provider for
native consumers of inline/plugin APIs; a raw shared-library target alone need
not link their direct references to its dependencies. See the
[grid-map provider conventions](../../../third_party/grid_map/README.md).

The occupancy-grid module exposes laserscan_based_occupancy_grid_map_node,
pointcloud_based_occupancy_grid_map_node and synchronized_grid_map_fusion_node
under @autoware_probabilistic_occupancy_grid_map. Its resource index includes
their original launchers and converter/container providers. All three components
use the same USE_CUDA-enabled common class layout. Laser-scan computation and
synchronized fusion operate on CPU maps; the point-cloud mapper requires CUDA.
Keep USE_CUDA consistent when consuming the public costmap headers.

Build the module index, run its package-local C++ tests and the companions under
//bazel/tests/occupancy_grid/... with --config=runtime --config=no-agnocast.
GPU checks require the NVIDIA runtime. Run transport_test again with Agnocast
enabled, its kernel device available and libagnocast_heaphook.so preloaded.
Keep the existing launch_test as the CPU converter/laser-scan regression gate.


For the motion planner, the configured fully-qualified class name is also its
module name: use it for both load and unload. Run
//bazel/tests:motion_velocity_planner_runtime_test with --config=no-agnocast
after changing its obstacle-stop plugin assembly. Declare the real plugin index
on node tests that request it, alongside any intentionally unavailable plugin
names used to check error handling.

A plugin's parameter lifetime belongs to its hosting node. If that node supports
unload/reload, initialize parameters with read-or-declare semantics and preserve
current values. Verify a real reload after a parameter update; constructing a
plugin only once cannot expose repeated-declaration failures.

Keep plugin-private C++ types unique within the process, using a module namespace
or a distinct type name. Separate DSOs do not isolate incompatible definitions
with the same C++ identity: exported weak constructors/destructors can bind to
another plugin's layout. Validate selected factories together as well as alone.
For subprocess log capture, read a shared regular-file descriptor with os.pread;
seeking it also changes the child's write offset and can corrupt captured output.

## Native subprocess utilities

Declare external commands as runtime inputs, not assumptions about apt packages
or the caller's PATH. Reusable tool acquisition/helpers belong in third_party/;
the consuming package indexes its required tree and keeps the original command
names. The Linux x86_64 linux_tools provider supplies pinned CLI payloads and
with_linux_tools for declared runfiles or indexed execution. Extend its manifest
and tools_test together when adding commands; retain canonical platform/C++
libraries rather than introducing another libc/libstdc++ from binary packages.

Keep native tool runtime prerequisites explicit: a chronyc executable does not
configure chronyd, and reader binaries do not grant kernel/device permissions.
For host-dependent original suites, stage writable fixtures under TEST_TMPDIR
and control threshold-test inputs in bazel/tests/. Preserve original assertions
and pair controlled inputs with an actual-runtime companion. Full mount suites
must obtain real required mounts in an isolated namespace and report missing
prerequisites as failures. See the [monitor gate](../JOURNAL.md#phase-917-system-monitor).

When inspecting a live subprocess log, preserve the writer's file offset.
A TemporaryFile passed as stdout shares its open file description with the
child: seek/read on that object can overwrite earlier output. Use os.pread with
an explicit offset, or open a separate reader, and retain the full diagnostic
and startup assertions. See the [command-gate fixture evidence](../JOURNAL.md#phase-9202-command-gate-log).
Named log files also permit Path.read_text() through a separate reader; keep the
writer handle open until the child stops. The
[decoder companion](../JOURNAL.md#phase-9211-decoder-log-capture) uses this pattern.

## Launch resource composition

For file-only inspection, export the required XML/configuration files and
manifest from their owning source package with exports_files. A package-local
MODULE.bazel can expose that resource-only boundary without acquiring every
node referenced by its launch files. Consumers under bazel/ select logical
module labels and compose their fixtures there; avoid checkout-relative src/
paths in a metarepository filegroup. The root selects the local module override.
For example, @autoware_perception_launch currently exports only the YOLOX
launcher-check inputs. It has no runtime :ament_index target; adding that
target requires its selected runtime dependency closure and launch gate.

Keep ROS executable names stable even when Bazel target labels differ. Use
register_ament_files renames under lib/<package> to expose the names declared by
original launch files/CMake. Rootpath-based binary checks do not verify this
contract. Give component shared libraries package-qualified shared_lib_name
values: resource indexes share one lib directory, so generic physical names
can select a different package's factory. Existing launcher/component macros
consume the actual shared-library provider; preserve their stable target labels.

For a package containing real launch/config resources, expose them through
ament_index and compose its runtime dependencies' indexes through deps. Declare
vehicle/model parameter inputs at launch boundaries. Run the original XML
through launch_test, checking configuration/remaps and clean exits. Core planning
uses //bazel/tests:core_planning_launch_test; core control uses
//bazel/tests:core_control_launch_test and
//bazel/tests:core_control_gate_launch_test, all with --config=no-agnocast.

Before ending a composed launch test, poll each container's
composition_interfaces/srv/ListNodes service for the complete selected set.
A node can appear in graph discovery while its constructor is still running.
For standalone nodes, request a parameter response to establish executor
readiness, and provide real constructor dependencies such as map-loader
parameter services. Require clean exit codes from every launched process.

Dynamic launch arguments do not create Bazel dependency edges. The global
parameter loader resolves `<vehicle_model>_description` at runtime; keep that
loader independent of a particular vehicle. The application or test bundle must
explicitly include its selected description's `:ament_index` in runtime `data`
and select that module in its dependency graph. For example,
`vehicle_model=autoware_sample_vehicle` requires
`@autoware_sample_vehicle_description//:ament_index`. A root `bazel_dep` and
`local_path_override` select the local source, but the runtime data edge is what
makes its resources available to the launched process. Include all supported
model descriptions when a bundle permits choosing among several models.

Vehicle rendering uses `@autoware_core_vehicle//:ament_index` plus the selected
vehicle and sensor-description indexes in the caller's runtime data. That
index composes the robot-state-publisher runtime provider and the xacro index,
which publishes `bin/xacro` for the original launch command substitution.
Do not rely on a host-installed xacro. The sample and AWSIM description checks
are `//bazel/tests:vehicle_description_sample_launch_test` and
`//bazel/tests:vehicle_description_awsim_launch_test` with `--config=no-agnocast`.

Graphical consumers also exercise the platform driver's native ABI closure.
The declared graphics runtime pins GLVND/X11 and its GNU libgcc dependency,
while using the root-selected libstdc++ provider. The runtime platform supplies
the display and its compatible rendering driver.
Run //third_party/graphics_runtime:all with authenticated DISPLAY/XAUTHORITY when
changing that boundary. An EGL dispatch-only check does not prove that a Mesa
or vendor GLX driver can load and create RViz's visual.

## Python providers in runtime compositions

Use `runtime_python` from `//third_party/runtime:python.bzl` when a Python
consumer needs Python libraries reached through a non-Python product's runtime
graph. Set roots to the existing product target and add the resulting target
to the consumer's deps. The aspect collects PyInfo through deps, data, srcs,
libraries, executables, components and dynamic_deps; it merges the product's
runfiles and Python import/source providers. Ordinary data edges alone do not
propagate PyInfo to a py_binary. Keep runtime dependencies declared by their
owners rather than introducing a parallel package inventory.

Python plugin discovery also requires distribution metadata. The
`//third_party/ros2cli:entry_points` provider generates missing SDK CLI metadata
from the dependencies' own setup.py files using pinned setuptools. Add it to
the CLI's deps; keep entrypoint declarations and versions with those sources.
Its complete gate is `//third_party/ros2cli:metadata_test`. Generation runs in
an empty temporary directory with declared outputs, independently of checkout
package discovery or host Python installations.

The manifest output group records the selected roots and their declared runfile
symlink paths. It supports checking that a composed artifact preserves its
selected product's indexes/resources; it does not discover undeclared sources
or validate directory completeness. Run the generic helper's complete suite:

```sh
bazel test --config=runtime --config=no-agnocast \
  //third_party/runtime:runtime_python_test
```

## Target and execution platforms

Keep the platform running an action separate from the platform of its output.
Code generators, compiler executables and assembly utilities must run on their
execution platform; generated application code, native Python extensions and
shipped libraries must match the target platform. Declare action tools with
cfg="exec" or the appropriate toolchain. A utility shipped for an application's
subprocess is a target dependency, even if the build also uses a host copy.

A layout or ABI probe describes the target even when its driver runs natively.
Do not change such a probe to an execution-configured binary just to make it run.
Prefer compile-only measurements using the selected target toolchain and headers;
compare them with actual target execution during qualification. See the
[allocator experiment](../JOURNAL.md#phase-83-foonathan-layout).

Select target-specific archives and SDKs through explicit platform constraints
and providers, never the builder's uname. Repository acquisition is not a target
configuration transition: make required variants available as separate pinned
inputs and select the appropriate provider in the configured graph. Keep root
version/product selection and component dependency boundaries intact.

Include preloaded libraries and native wheel payloads carried only through data
or runfiles in that selection and audit. A successful link does not check their
ELF architecture; inspect them and verify loading in matching target userspace.

The existing //bazel/platforms:linux keeps the native host-derived CPU and pinned
GNU ABI. //bazel/platforms:linux_x86_64 and //bazel/platforms:linux_aarch64 state
explicit Linux CPU targets with the same initial GNU ABI selections.
An analyzed platform is not a qualified compiler,
SDK or runtime profile; consult [current qualification](../PLAN.md#phase-81-target-contract).
GPU code architecture is a separate choice from the application's CPU platform.
`--config=linux-x86_64` selects that explicit x86 platform as the application
target too, with its own output suffix. Omitting CPU profiles retains the
host-derived native default; neither explicit CPU profile enables emulation.
CPU profiles set the application platform and output suffix, without forcing
the worker CPU. The host-derived Linux execution platform keeps build tools
native; explicit execution-platform overrides belong to worker selection.
The profile suffixes distinguish ordinary fastbuild trees such as
`k8-fastbuild-linux-x86_64` and `k8-fastbuild-linux-aarch64`; transitions can add
configuration hashes. `bazel-bin` follows the latest selected tree, so invoke
labels with the appropriate profile rather than hardcoding these paths.
ELF headers establish actual architecture. Emulator launchers use the worker
architecture, while the original application executables use the target CPU.

For a cross-built product, inspect ELF machine type, interpreter, symbol versions
and shared-library closure, including dlopen and native Python imports. An OCI
architecture field cannot convert its payload. Execute target tests only with
an explicit compatible runner. QEMU user mode and system emulation establish
different evidence; neither establishes physical GPU, kernel-driver or real-time
behavior. A single emulator prefix is insufficient to qualify a launcher's
entire subprocess tree without a demonstrated child-execution mechanism. The
[ARM VM runner](../../../bazel/tests/cross/vm/README.md) preserves the original
test command, environment and runfiles while executing its descendants natively
inside the guest.

Extra runtime payloads for unchanged component suites belong in caller-owned
test composition. Select those inputs for the target CPU and preserve their
runtime aliases; attaching them to an execution-configured controller selects
the worker payload instead. See the [guest runtime composition](../../../bazel/tests/cross/vm/README.md#guest-runtime-launchers).

For the selected CPU targets, use `--config=linux-x86_64` or
`--config=linux-aarch64`. Both keep Clang 21.1.8, a GNU glibc 2.34 compile/link
floor and libstdc++ 13.3.0. Their output suffixes keep native and cross artifacts
separate. Keep CPU selection and emulator opt-in orthogonal: add `--config=qemu`
to the CPU profile to register the selected companions' test executor explicitly.
The emulator option does not set the target platform, worker CPU or output suffix.
The companions select the target platform and loader/libc from CPU constraints;
the test executor permits their native Linux harnesses. Upstream rules_qemu
selects the emulator using both execution and target constraints, and owns
binary wrapping and emulator acquisition; standard test rules own args,
environment and acceptance metadata.
Prefer maintained dependency rules before introducing local wrappers. Keep any
remaining product test composition under bazel/, with generic extraction helpers
under their third-party owner. The [cross-test guide](../../../bazel/tests/cross/README.md)
owns commands, qualification scope and independently pinned Ubuntu loader/libc
fixtures for both targets.
CPU profiles alone do not qualify ARM GPU SDKs or launcher process trees; use
the explicit runner and the selected product's behavior/shutdown gate.

## C++ runtime policy

The root Linux platform selects Clang 21.1.8, libstdc++ 13.3.0 and the glibc
2.34 ABI floor. Compiler and standard-library selection are separate settings.
Use ordinary C++ rules in components; select versions and platform constraints
at the product root. LLVM's patched runtime provider gives binaries and shared
libraries one shared libstdc++, even when ordinary dependencies use static
archives. Fully static GNU links remain unsupported and fail explicitly. Rust executables
also receive LLVM's static unwinder through their legacy toolchain input; that
archive is separate from the C++ standard library.

Ordinary dependency linkage is independent of this runtime policy. Compile
private implementations as cc_library/cuda_library targets, assemble their
shared owner with cc_shared_library, and use dynamic_deps for code supplied by
other owners. This permits static implementation code inside a shared component
without embedding another C++ runtime. See [native plugin libraries](#native-plugin-libraries)
for component ownership.

Publish @llvm//runtimes/libstdcxx:libstdcxx_shared_soname through runtime_libraries
when assembling native runtime data. TensorRT, embedded Python and graphics
consumers use that provider too; do not independently download another
libstdc++. Preserve separately declared SDK/unwind dependencies and runtime
resource discovery. No host GCC installation is required. Rebuild in-process C++ dependencies and
all Agnocast shared-memory peers together when changing the standard library;
do not combine peers with different message object layouts.

Runtime providers must preserve dependency runfiles when composed. In
`runtime_libraries`, inherited SONAME aliases remain available alongside aliases
declared by the outer provider. Conflicting paths to different files fail during
analysis; repeated mappings to the same file are allowed.

Run //third_party/runtime:all after changing this policy. Its native fixture
exchanges strings, vectors and exceptions across a DSO under both ordinary
dependency link modes, traverses directories in target and build-tool executions,
rejects LLVM C++ runtimes in process maps and checks
that exactly one GNU runtime resolves to the declared provider. Also exercise
exceptions from dynamically loaded native extensions when embedding Python; a
common C++ standard library alone does not prevent incompatible unwinder bindings.
Run the complete affected component suites and native consumers. A successful link
alone cannot prove ABI compatibility or process shutdown safety.

### Scientific Python and GNU unwinding

For CPU scientific-Python consumers, use the pinned providers under
`@python_ml` and `@scipy`; reuse RCR NumPy rather than adding a second copy.
Python entrypoints combining GNU-built wheels and registry-built native ROS
extensions must select GNU unwinding before any native imports. Depend on
`@python_ml//:runtime`, call preload_gnu_unwinder and retain its returned handle
in a Bazel-owned bootstrap before importing the original entrypoint. Preserve the
component's original program and use its public input/history initialization API.
For a script with its own main block, use @python_ml//:defs.bzl gnu_py_binary;
it generates this bootstrap and preserves direct/indexed execution, arguments,
source identity and script-directory imports. Test fixtures importing original
modules must initialize the same runtime before native imports.
[Provider usage](../../../third_party/python_ml/README.md).

A lib/ data dependency or one shared libstdc++ does not determine which unwinder
binds first. Do not hide an unwind failure with a populated font cache or early
plotting import. Exercise native exceptions after ROS imports with a fresh cache,
as well as actual controller/simulator outputs. Put writable Numba and plotting
caches outside source/runfiles. [Evidence](../JOURNAL.md#phase-916-python-unwinder).

## Python entrypoints and indexed resources

Use py_library for importable Python source and py_binary only for real command
entrypoints. An upstream CMake install(PROGRAMS) list can include helper modules;
installation mode alone does not make a file a command. Keep those helpers as
plain Python files in the indexed install directory. A generated shell launcher
named config.py or calc_utils.py can shadow the real source on a launcher's
PYTHONPATH and cause an import-time SyntaxError.

Declare the source import directories and Python/native dependency providers in
the library. If commands need their own indexed resources, give the library a
resource-only ament_index view in data. Compose a complete index from that view
and registered executables. Both views represent the same ROS package identity;
do not invent another package or create a library -> full index -> command ->
library dependency cycle. Keep the package's complete index as the consumer-facing
install provider.

Use the RCR launch_ros_binary rule for launch composition. When a fixture invokes
its executable directly through subprocess rather than bazel run, pass the
indexed launch XML explicitly: Bazel's default args are not embedded in the
executable. Normalize runfiles-relative index/library paths before changing a
child's working directory; retain declared runfiles as the source of resources.

Treat indexed model/configuration/map inputs as read-only. Put generated logs,
calibrated maps and other mutable outputs in explicitly configured writable
paths, and forward shared paths to every actual consumer in a launcher.

For calibration changes, run the complete package and both root companions:

```sh
bazel test --keep_going --config=runtime --config=no-agnocast \
  --local_test_jobs=1 --test_env=RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
  --test_output=errors @autoware_accel_brake_map_calibrator//... \
  //bazel/tests/autoware_accel_brake_map_calibrator:all
```

The original XML accepts csv_default_map_dir, csv_calibrated_map_dir and
output_log_file. Select a writable calibrated-map directory; the log defaults
to log.csv there and is forwarded to the plotting server. Keep the indexed
original maps separate. The software gate checks synthetic feedback, exports,
reports, helper publishers, the real service/client and launch parameter
propagation. It does not qualify physical calibration or optional RViz behavior.

The calibration tools gate exercises every installed main as well as the
in-process classes. Keep the declared GNU launcher on delay_estimator.py,
view_statistics.py, view_plot.py and new_accel_brake_map_server.py: their ROS
and plotting extensions need one selected unwinder before native imports.
Import order or a warmed font cache is not a substitute. Keep the other six
commands ordinary unless their own execution exposes a need. See
[command/runtime evidence](../JOURNAL.md#phase-9202-calibrator-commands).
