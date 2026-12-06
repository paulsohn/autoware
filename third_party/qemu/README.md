# AArch64 CPU execution on an x86 builder

The root includes `qemu.MODULE.bazel` to select two independent inputs:

| Input | Selection |
| --- | --- |
| Execution tool | Ubuntu amd64 qemu-user-static 1:8.2.2+ds-0ubuntu1.20; qemu-aarch64-static reports QEMU 8.2.2. |
| Target loader/libc | Ubuntu arm64 libc6 2.39-0ubuntu8.12. |

Archive URLs and SHA-256 values are pinned in that fragment. Metadata comes from
Ubuntu noble-updates' universe/binary-amd64 and main/binary-arm64 package indexes.
The repository rule unpacks the Debian data payload without installing packages
or executing maintainer scripts. It supplies the usr-merged `lib` alias needed
by the ARM ELF interpreter path. It does not register binfmt handlers or change
host drivers, services or the running kernel.

## Build and test

From the repository root on the supported Linux x86_64 builder:

```sh
bazel build --config=jetpack-aarch64 --config=no-agnocast \
  //third_party/runtime:cpp_probe_static_deps \
  //third_party/runtime:cpp_probe_dynamic_deps \
  //bazel/tests:talker //bazel/tests:listener
bazel test --config=jetpack-aarch64 --config=no-agnocast \
  --nocache_test_results --local_test_jobs=1 --test_output=errors \
  //third_party/qemu:cpp_runtime_test //bazel/tests/cross:pubsub_test
```

`--config=jetpack-aarch64` selects the ARM CPU target and an x86 execution
platform. It does not automatically emulate `bazel run` or every test, and
does not yet select qualified ARM CUDA/TensorRT SDKs. Native builds omit it.
Use `//bazel/tests/cross:talker` or `:listener` with `bazel run` to invoke the
explicit wrappers; the original `//bazel/tests:talker` remains an ARM executable.

## Rule boundary

`qemu_binary(binary = ...)` preserves the executable's target configuration and
runfiles. The QEMU file uses `cfg = "exec"`; the ARM loader/runtime stays in the
target data. Its generated launcher locates both through runfiles and invokes
QEMU with `-cpu max`, `-L` and the private target libc search path. The compiled
application's declared GNU C++ and other shared libraries still come from its
normal runtime closure. The emulator and a target SDK are different dependencies.

`qemu_test` runs an x86 shell harness through an explicit `test` execution group.
Its ordered `arguments` are single-file target labels; `data` supplies additional
build prerequisites and runfiles. The harness invokes `qemu_binary` wrappers for
each ARM process. This avoids advertising ARM hardware as an execution platform
or disabling Bazel's default test-platform checks globally. Ordinary unwrapped
ARM tests still need their own execution mechanism. Do not use this shell-harness
rule to run an arbitrary ARM executable directly.

The C++ gate reuses the original runtime test script and both linkage variants.
It checks strings/vectors, streams, cross-library exceptions, directory traversal,
compatibility exports and the identity of the single loaded GNU runtime. Its
execution prerequisite runs the same C++ fixture natively as an x86 build tool,
with its runtime dependency in the execution configuration too.

The ROS companion requires five increasing message sequences between the
original talker/listener and graceful publisher shutdown. It uses Cyclone DDS,
a separate ROS domain and localhost discovery. It covers ROS generators,
typesupport, shared-library loading and message delivery for that selected pair.

## Limits and changes

This runner shares the builder's kernel and network. Its CPU feature profile
is an emulator setting, not a Thor hardware qualification. It does not establish
GPU, kernel-module, real-time, performance or whole-product compatibility. A
launcher that starts more ARM processes needs explicit wrapping of each child,
an independently provisioned binfmt setup or an ARM VM; wrapping only the first
process is insufficient.

When updating QEMU, the loader or compiler/runtime inputs, rerun both gates and
inspect ELF machine/interpreter/dependency records. Verify that the execution
probe is x86 and application/target libraries are AArch64. Preserve native
runtime regression coverage. Inspect the runfiles of the test/wrapper actually
executed; an unused standalone binary's runfiles directory may belong to an
earlier configuration. Use Bazel to rebuild the selected profile before running
it rather than assuming an existing output path still has the desired CPU.
See the [platform convention](../../docs/bazel/development/build-rules.md#target-and-execution-platforms)
and [qualification status](../../docs/bazel/PLAN.md#phase-82-cross-bootstrap).
