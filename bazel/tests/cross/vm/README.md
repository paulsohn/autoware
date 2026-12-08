# AArch64 process-tree tests

Use this runner for ARM shell/Python tests and launchers that execute further
target binaries. The existing user-mode companions in [the parent package](../README.md)
wrap individual executable children. This runner boots a complete disposable
ARM userspace and invokes the original Bazel test command there.

## Run existing tests

```sh
bazel test --config=linux-aarch64 --config=runtime --config=qemu --config=expensive \
  --incompatible_bazel_test_exec_run_under \
  --test_env=PYTHON_COLORS=0 \
  --run_under=//bazel/tests/cross/vm:aarch64 --strategy=TestRunner=local \
  --nocache_test_results --local_test_jobs=1 --test_timeout=600 --test_output=errors \
  //third_party/runtime:all //third_party/graphics_runtime:dispatch_test \
  //bazel/tests/cross/vm:smoke_test //bazel/tests/cross/vm:pubsub_test
```

Keep ordinary test definitions and assertions. Bazel supplies their arguments,
environment and runfiles to the runner. The explicit execution configuration
keeps the runner's Python and QEMU native to the worker; `linux-aarch64` selects
the application code. `qemu` permits the native test executor without selecting
a CPU. The existing [six-case matrix](../README.md#execution-matrix-on-an-x86-worker)
describes execution when no `--run_under` is provided.

VM execution is an expensive opt-in. Local TestRunner execution avoids copying
large immutable fixtures into a sandbox. The outer test timeout includes input
staging and boot; choose a bounded budget suitable for the selected suite.
The full core behavior/shutdown gate is part of
[Phase 8.3](../../../../docs/bazel/PLAN.md).

Keep native test budgets unchanged and select fixture timeout scales explicitly
for emulation. These are software-verification budgets; real-time qualification
requires the physical target. Disabling Python traceback color keeps
launch_testing failure XML free of terminal control bytes.

### Guest runtime launchers

A native VM controller must not replace a test's required target runtime
launcher. Use `--run_under=//bazel/tests/cross/vm:aarch64_with_runtime` for tests
that normally use `//bazel/agnocast:with_runtime`, including
`//bazel/tests:ekf_localizer_rclcpp_test`. This initializes the declared runtime
inside the guest. The EKF target keeps Python unpreloaded and selects its own
RCLCPP backend; this does not require an Agnocast kernel module.

For native embedding suites, use
`--run_under=//bazel/tests/cross/vm:aarch64_with_python`. It runs the existing
`//bazel/tests:with_python` launcher inside the guest, supplying declared Python
imports, headless rendering, writable output/cache paths and the target GNU
runtime. Keep plotting enabled in the original tests.

For headless native suites whose PCL/VTK dependencies load GL dispatch libraries,
use `--run_under=//bazel/tests/cross/vm:aarch64_with_graphics` and
`--test_env=LD_LIBRARY_PATH=lib`. This declares the existing ARM graphics payload
in the guest runfiles without adding product labels to component packages.
It supplies dispatch libraries, not a display or GPU vendor implementation.

The runner's optional `guest_launcher` is configured for the ARM application
platform independently of the native controller/QEMU. Its executable and
runfiles are declared VM inputs. It receives the unchanged test executable and
arguments; the controller still checks the exit status and process cleanup.
Optional `guest_data` follows the same target-platform selection and preserves
its providers' runfiles, including runtime SONAME aliases. Keep target runtime
data off the execution-configured controller's dependencies.

## Core system behavior

Select `//bazel/tests:core_system_headless_launch_test` with the VM flags above,
plus `--config=runtime --config=no-agnocast --test_timeout=1200` and
`--test_env=CORE_SYSTEM_TEST_TIMEOUT_SCALE=10`. Its native defaults remain 15
seconds for launch readiness, 45 for each behavior condition and 5 for each
shutdown escalation interval; the explicit factor scales these to 150/450/50
seconds. These are bounded software-test budgets, not real-time qualification.

Process start or ROS graph discovery can precede constructor completion. This
gate requires parameter-service responses from all 28 selected application nodes
and complete `ListNodes` responses from both containers before behavior checks
and shutdown. Container managers deliberately disable parameter services. Keep
the normal output, API, parameter and clean-exit assertions under emulation.

For `//bazel/tests:core_context_wall_launch_test` and
`//bazel/tests:core_context_sim_launch_test`, use the graphics runner above with
`--test_env=CORE_CONTEXT_TEST_TIMEOUT_SCALE=10 --test_timeout=1200`. Their native
defaults are 15 seconds for launch readiness, 40 per condition and 5 per shutdown
escalation interval. Both variants require all 17 context nodes, parameter
responses from the 16 non-container nodes and the expected loaded component
before checking parameters, maps, velocity relay and clean shutdown.

For `//bazel/tests:motion_velocity_planner_runtime_test`, select the graphics
runner and `--test_env=MOTION_PLANNER_TEST_TIMEOUT_SCALE=10`. The native
25-second condition and ten-second shutdown budgets remain the defaults;
the selected emulated run uses 250/100 seconds without changing plugin checks.

For `//bazel/tests:default_adapi_original_launch_test`, select the graphics
runner and `--test_env=ADAPI_TEST_TIMEOUT_SCALE=10`. Its native process-startup,
completion and service-discovery budgets remain 1/3/3 seconds; the emulated
fixture uses 10/30/30 seconds. CMake's native test registration is unchanged.

## Inputs and runtime contract

[`vm.MODULE.bazel`](../../../platforms/vm.MODULE.bazel) pins Ubuntu 24.04 ARM
release 20260725's disk, kernel and initrd by SHA-256. See the official
[release artifacts](https://cloud-images.ubuntu.com/releases/noble/release-20260725/)
and [artifact descriptions](https://ubuntu.com/docs/public-images/public-images-reference/artifacts/).
The root's existing `rules_qemu` pin supplies the system binary, image utility
and firmware data through its public aliases in execution configuration.
No additional emulator acquisition rule or third-party facade is maintained.

The controller creates a fresh QCOW2 overlay over the immutable disk. QEMU uses
TCG with a versioned `virt-11.0` machine and a Cortex-A76 CPU, without a network
device. Boot bypasses ordinary guest service startup. No host binfmt handler,
privileged container, KVM access or guest apt/pip/rosdep installation is needed.
This Ubuntu VM is a CPU test fixture, not a Thor BSP or deployable product image.

Only the declared runfiles and test executable are mirrored into a read-only
9p share. Their absolute and logical paths remain available inside the guest;
relative virtualenv links are resolved from the materialized runfiles tree.
Hard links avoid copying file contents where possible, with a copy fallback
across filesystems. Source files are never made writable to the guest. Cache only the immutable
input/control shares in each fresh guest (`cache=loose`); writable result shares
retain the default uncached policy. Do not change inputs during execution. See
the [Linux 9p caching contract](https://docs.kernel.org/filesystems/9p.html#options).
Run-under dependencies also occur in Bazel's merged test runfiles, so those
inputs can include native execution tools. Inspect the ordinary product closure
separately when auditing shipped binary architecture.

The native launcher snapshots the original test environment before starting
its own Python bootstrap. The guest restores it, changes to the original cwd,
and executes the already-tokenized command under the builder's numeric UID/GID.
Only test temporary/output directories are shared writable. Generated XML and
other test results therefore remain visible to Bazel. The controller audits
new live guest processes after the command returns and fails on leaks. It
terminates the owned VM on completion or interruption.

The pub/sub companion reuses the existing exchange/shutdown script with ordinary
target talker/listener binaries. It checks five increasing Cyclone DDS messages
and clean SIGINT shutdown with default discovery settings. No NIC or forced
multicast configuration is added to the guest; loopback peer discovery suffices.

The full serial log is retained as `arm-vm-console.log` in the test's undeclared
outputs. Kernel-coupled Agnocast behavior, GPU/device execution, display/vendor
qualification and real-time performance remain outside this fixture's CPU gate.
