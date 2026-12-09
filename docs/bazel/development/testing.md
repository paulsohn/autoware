# Testing and validation

[Developer guide](../DEVELOPING.md) · [Adoption plan](../PLAN.md) · [Experiment journal](../JOURNAL.md)

Use the sections relevant to the target you are changing. These are development procedures for targets with Bazel support.

- [Middleware configurations](#middleware-configurations)
- [Agnocast runtime tests](#agnocast-runtime-tests)
- [Expensive targets](#expensive-targets)
- [Validation and commits](#validation-and-commits)
- [Standalone test execution](#run-a-built-local-test-after-bazel-exits)
- [Original test source layout](#original-test-source-layout)

## Middleware configurations

Cyclone DDS is the default development middleware. No custom Cyclone DDS XML is
needed for local loopback communication. Add network configuration only for a
topology that demonstrates the need.

Fast DDS is the Tier 2 compatibility configuration. Routine validation uses
Cyclone DDS. Run Fast DDS checks only at major milestones after obtaining the
user's explicit approval for the check. After approval, add `--config=fastdds` to
the same build, test, or run command at the compatibility gate:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --config=fastdds //path/to/package:target_test
```

Do not let a Fast DDS-only workaround determine the primary Cyclone DDS path.

## Agnocast runtime tests

Agnocast support is compiled into supported wrappers unconditionally.
`--config=no-agnocast` selects their RCLCPP backend at runtime. Verify the
complete wrapper C++ suite with both runtime selections:

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --config=no-agnocast --nocache_test_results \
  @autoware_agnocast_wrapper//...
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --strategy=TestRunner=local \
  --run_under=//bazel/agnocast:with_heaphook \
  --test_env=ENABLE_AGNOCAST=1 --nocache_test_results \
  @autoware_agnocast_wrapper//:unit_tests
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test @autoware_agnocast_wrapper//:launch_tests
```

The enabled command builds the heap hook and preloads it from declared
runfiles using repository mapping. The component owns its Cargo setup in
`@agnocast_heaphook`; run allocator unit tests separately with
`bazel test @agnocast_heaphook//:unit_tests`, without production preload.
The enabled command requires a compatible Agnocast kernel module already loaded
and an accessible `/dev/agnocast`. Use local TestRunner execution because Agnocast
shares PID-named objects in the host `/dev/shm`; reused sandbox PIDs can collide.
Compile actions remain sandboxed. Check the GTest log for all 37 C++ cases and the pytest log for all 66
launch-action cases passing with no skips. Do not preload Python test drivers. Run Fast DDS variants only after approval at a major milestone.

## Expensive targets

Costly system checks and distribution assembly are disabled by default. Enable
them explicitly with --config=expensive, then select only the targets needed
for the current change. The configuration unlocks targets; it does not schedule
an entire suite or change the middleware.

The opt-in covers native application/verification archives and their dependent
OCI/OSTree artifacts and checks, plus the original Universe simulator launch
suite. Ordinary package tests and runnable products such as
//bazel/runtime:planning_simulator remain available without this configuration.
Wildcard builds/tests skip disabled targets. Explicitly requesting a disabled
target reports an incompatible-target error; enable the configuration to run it.
Disabled or skipped tests do not count as passing a required completion gate.

Use affected package builds/tests for routine development. Run the relevant
expensive gate when changing product composition, runtime resources, packaging
layout, service supervision, export rules or a gate's behavior, or when an
explicit milestone requires it. Reuse passing results for unchanged inputs;
docs, labels or configuration-only changes can often use analysis with --nobuild
and focused lightweight checks. Identical artifact hashes can support reuse of
the existing runtime evidence. Full simulator driving and OCI export assembly
are not automatic follow-ups to every task or commit. Preserve complete module
acceptance whenever that module's behavior or runtime closure is affected.

For example, when simulator distribution behavior needs verification:

```sh
bazel test --config=expensive --config=runtime --config=no-agnocast \
  --local_test_jobs=1 --test_output=errors \
  //bazel/tests:planning_simulator_native_runtime_test
```

For an export-label change with unchanged assembly rules and payloads, analyze
the export without producing another large archive:

```sh
bazel build --config=expensive --config=runtime --config=no-agnocast --nobuild \
  //bazel/deployments:planning_simulator_oci
```

The shared --config=expensive sets //bazel:enable_expensive_targets=true.
An optional local default can be set in ignored user.bazelrc:

```text
# Enable only while working on costly system/deployment targets.
build --//bazel:enable_expensive_targets=true
```

Omit that override for normal development. Pass
--//bazel:enable_expensive_targets=false to disable it for an individual command.
Keep machine resource limits in user.bazelrc independently of this opt-in.
Fast DDS still requires separate explicit approval.

## Validation and commits

Probe runtime prerequisites (devices, drivers and permissions) from the same
execution environment used by the test. A device hidden from a restricted shell
may still be available to a host-side gate, and the reverse can also occur.

Retain upstream placeholder tests and add root-owned behavior checks when their
assertions do not observe the component. Placeholder success alone does not
establish plugin loading, valid outputs or clean shutdown.

Validate in proportion to the change:

- BUILD or module change: build affected target surfaces; label/selection-only
  changes can use analysis and focused checks when action inputs and runtime
  behavior are unchanged;
- interface definition or declaration change: build generated targets and test
  affected consumers;
- library change: build and run the affected module's complete test suite;
- executable or communication change: run a behavior check;
- builder bootstrap change: build the development image and validate an
  affected target with the source mounted read-only;
- deployment change: select the relevant artifact/behavior gates using the
  [expensive-target convention](#expensive-targets);
- documentation-only change: run targeted documentation checks and state that
  no runtime validation was performed.

Use Cyclone DDS routinely. Run the complete changed module suite and relevant
behavior checks; do not repeat the entire communication matrix for every
commit or phase. Reserve full system matrices for communication-layer changes
or explicitly scoped milestones, and run Fast DDS only with approval. Reuse
passing results when code and configuration are unchanged. Document the actual
scope; an interrupted sweep is not a passing sweep.


<a id="required-test-selection"></a>

Check required test labels before relying on a wildcard package pattern. Bazel
excludes `manual` targets from wildcard selection. Pass those labels explicitly
when they belong to the module's acceptance suite. A plain `xfail` target tag
does not supply passing evidence or excuse a required failure. Inspect test
logs and XML for the actual cases, failures and skips.

For batched gates, check the command's exit status and compare expected test
labels with the build-event test summaries. With --keep_going, every executed
test can pass while other requested targets fail analysis; the passing subset
does not complete the module gate.

Preserve source-owned test logic and initialization-wait strategies when a
failure is caused only by emulation timing. Keep native deadlines unchanged.
Any timing accommodation used to investigate emulation must be temporary:
restore the test code afterwards and retain the modified run only as historical
experiment evidence. Do not maintain emulator-only timeout APIs in ordinary
tests. Keep readiness handling in Bazel-owned companions instead of repairing
upstream fixture flakiness for QEMU. Record retained failures as unqualified and keep
their required module gates open; passing results from withdrawn fixture
variants do not qualify the originals.

For feature-gated native dependency tests, preserve the original driver as well
as its executable. Check that required backends actually ran: an exit-zero
"unsupported" path does not satisfy the gate. Preserve driver contracts such as
argv[0], working directory, repetitions and fixture paths when adapting them to
runfiles. Keep generic adapters with the dependency owner.

For sensor-frame behavior, use a non-identity mounting transform. Check each
conversion direction against a known vector independently; two inverse mistakes
can cancel in a round trip. Preserve tf2's target/source lookup order even when
an older wrapper names its arguments from/to.

For ROS time-window behavior, cover the epoch and exact horizon/retention
boundaries. Preserve zero-based fixtures. Compare ages as signed Durations;
avoid creating negative absolute Time cutoffs while history is warming up.

Run only targeted format and static checks for files changed by the task. Do
not run pre-commit for this experiment.

Use signed-off Conventional Commits. Keep source compatibility changes in a
separate `fix(src/<repository>): ...` commit from Bazel build definitions. Do
not commit `user.bazelrc`, Bazel output trees, or convenience symlinks.

### Run a built local test after Bazel exits

For a non-sharded local test, Bazel can export its standard launcher so build
and runtime execution have separate process lifetimes:

```bash
bazel --batch run --config=runtime --config=no-agnocast \
  --script_path=/tmp/yolox-cache-test.sh //bazel/tests:yolox_runtime_cache_test
```

After the batch process exits, inspect the generated arguments, environment and
runfiles. Start with fresh owned TEST_TMPDIR and XML outputs; set test_tmpdir to
the generated TEST_TMPDIR's absolute path. Match the normal test's HOME and
preserve its declared timeout (900 seconds for this target):

```bash
env -i HOME="$test_tmpdir" /usr/bin/timeout --signal=TERM --kill-after=15s \
  900s /tmp/yolox-cache-test.sh
```

Run the whole suite without filters and check its complete framework summary
and exit status; retain fresh XML when the framework emits it. Bazel's fallback
XML generation is not part of this launcher. Record standalone execution
separately from Bazel test-summary/cache results.
Bazel documents run's test environment as an approximation: verify required
settings individually, and use ordinary bazel test when sharding, sandboxing or
other test options are required. See the [Bazel manual](https://bazel.build/docs/user-manual#running-executables)
and [qualified experiment](../JOURNAL.md#tensorrt-unused-major-definition).

## Original test source layout

Keep original tests in their source packages and expose their inputs through
package-local rules. When a suite assumes sibling source directories, a root
adapter may stage declared runfiles into a temporary directory with the original
package names. Do not resolve that assumption through undeclared checkout paths
or accept dependency-related skips. Supply real generator executables through
runtime data/arguments. The interface-lint suite uses
`//bazel/tests:interface_spec_lint_tests`; it includes all original cases and
its committed-spec/manifest checks. Its original config determines active gates.

For an unchanged C++ test that loads sibling resources through `__FILE__`, declare
those files as test data. External-module compile paths start with `external/`,
whereas their runfiles repository is a sibling of the main runfiles repository.
A test-only `copts = ["-fmacro-prefix-map=external/=../"]` preserves that lookup
without editing the original test or using an undeclared checkout path. Restrict
the mapping to tests that require it; indexed-resource lookups remain preferable
for new tests.

When CMake supplies a test main, keep that driver and link gtest rather than
adding another gtest_main. Give the driver or fixture ownership of ROS context
initialization/shutdown; test bodies reuse an active context. If the original
suite itself initializes an active context twice, reproduce the failure and
correct the redundant call without dropping assertions or test files.

Fixtures must initialize and restore the static parameters they depend on.
Do not rely on another test or source/link registration order to supply them.
When such a dependency is exposed, verify the affected cases in isolation and
the complete suite in shuffled order; retain all original assertions.

Use distinct namespaces or topics for independent transient-local scenarios in
one process. A previous scenario's retained readiness/configuration messages
must not initialize the next scenario implicitly. Confirm suspected leakage by
running the affected case alone before changing production behavior.

If another backend needs a different test initializer, retain the original driver
for its existing backend. Expose the unchanged test CPP through a test-only
textual_hdrs provider and include it in an adapter under bazel/tests, renaming
only its main. The adapter owns backend initialization/shutdown and runs every
original fixture/assertion. Supply only the adapter as the compiled test source;
the included CPP remains a textual input. The concatenator backend driver uses
this pattern to run the original wrapper suite without initializing RCLCPP on
Agnocast-only.

For a C++ fixture-path macro, derive its value from a declared $(rootpath file)
input and the expected parent directories. Keep quoted C++ strings intact
through copts tokenization; do not embed checkout paths or canonical repository
names. Declare runtime class-loader resource indexes as well as fixture bytes.
For components loaded into a separate container process, carry dependency indexes
in the component's own ament_index; a direct C++ test's data edges do not reach
that process. Use ament_package when a launch needs a dependency's installed
executable, rather than only its resource index.

For point-cloud consumers requiring native struct layouts, preserve padding in
fixtures with pcl::toPCLPointCloud2(cloud, message, true) before conversion to ROS,
and check point_step against sizeof(PointT). The ROS conversion convenience API
can remove padding; matching field names alone does not satisfy native offsets.

For outputs with no ordering contract, compare contents using stable fixture
keys while retaining multiplicity, shape and numerical tolerances. Do not change
production ordering or relax tolerances to accommodate container iteration order.

When an original C++ test textually includes a .cpp implementation, expose that
file through textual_hdrs on a test-only cc_library and add that library to the
test's deps. This supplies the sandbox input while preserving the original
relative include. Keep the production compilation in its owning library; adding
the included file to the test's srcs would compile another object unnecessarily.

The example node uses native RCLCPP component registration, with its original
ROS executable name registered under lib/autoware_test_node. Its index owns
that executable registration; avoid an executable-to-same-index data edge.
Use `//bazel/tests:autoware_test_node_launch_test` for standalone/component
checks and `//bazel/tests:autoware_testing_original_smoke_test` for the original
generic smoke helper, both with `--config=no-agnocast`.
