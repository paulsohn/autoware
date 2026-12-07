# AArch64 process-tree tests

Use this runner for ARM shell/Python tests and launchers that execute further
target binaries. The existing user-mode companions in [the parent package](../README.md)
wrap individual executable children. This runner boots a complete disposable
ARM userspace and invokes the original Bazel test command there.

## Run existing tests

```sh
bazel test --config=linux-aarch64 --config=runtime --config=qemu --config=expensive \
  --incompatible_bazel_test_exec_run_under \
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
The full core behavior/shutdown gate remains separate acceptance work in
[Phase 8.3](../../../../docs/bazel/PLAN.md).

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
