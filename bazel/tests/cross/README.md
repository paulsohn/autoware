# AArch64 CPU checks on the Linux x86 builder

The root pins BCR `rules_qemu` 0.4.0. Its module extension selects checksum-pinned
QEMU 11.0.0 static prebuilts (artifact release 11.0.0.1); its `qemu_binary` rule
owns emulator toolchain resolution, platform transitions, launcher generation
and application runfiles. No local emulator repository or QEMU rule is needed.
See the [upstream rules](https://github.com/hermeticbuild/rules_qemu/tree/v0.4.0).

The root separately selects Ubuntu arm64 libc6 2.39-0ubuntu8.12 in
[emulation.MODULE.bazel](../../platforms/emulation.MODULE.bazel). The shared
[Debian extraction helper](../../../third_party/deb_payloads/README.md) unpacks
its data without installing host packages or executing maintainer scripts.
This userspace fixture is independent of the compiler's GNU 2.34 link sysroot;
it is not a complete JetPack filesystem.

## Build and test

```sh
bazel build --config=linux-aarch64 --config=no-agnocast \
  //third_party/runtime:cpp_probe_static_deps \
  //third_party/runtime:cpp_probe_dynamic_deps \
  //bazel/tests:talker //bazel/tests:listener
bazel test --config=linux-aarch64 --config=qemu --config=no-agnocast \
  --nocache_test_results --local_test_jobs=1 --test_output=errors \
  //bazel/tests/cross:cpp_runtime_test //bazel/tests/cross:pubsub_test \
  //bazel/tests/cross:graphics_dispatch_test
```

`linux-aarch64` selects an explicit ARM target, x86 execution platform and
separate output suffix. It produces ordinary ARM executables; deployment uses
those original targets. Independently adding `qemu` registers the narrowly
selected test toolchain so the native emulator launchers can execute on the x86
worker. The generic CPU config alone supplies no test executor. Native builds
omit both profiles. JetPack-specific GPU SDK selection remains a separate gate.
The public companions and wrappers match that existing toolchain-selection
option; without it they are incompatible. No additional Boolean flag duplicates
the execution profile.
The `qemu` option selects no CPU or output suffix. `linux-x86_64` is the equivalent
explicit x86 CPU/ABI build profile, with a
separate output suffix. Omitting CPU profiles retains the host-derived native
default. An x86 emulated test composition/userspace is not yet integrated; it
would use the same `qemu` option with that CPU profile, without another mode name.

## Composition and runtime environment

Keep compiled targets and original test assertions unchanged. This package wraps
the selected ARM ELF binaries with upstream `qemu_binary` and invokes them from
standard `sh_test` harnesses. It does not implement a replacement test rule or
maintain a separate execution-enabled build setting.

The small `with_userspace.sh` bootstrap resolves the declared target loader and
sets QEMU_LD_PREFIX, QEMU_CPU=max and target-only QEMU_SET_ENV. Its library path
includes the target libc and the application's normal runfiles `lib` directory.
The host shell and upstream launcher retain their native loader environment.
An executable wrapper preserves files but does not automatically preserve the
original test's args, environment, timeout or tags; declare the required test
contract on the outer harness. In particular, dispatch libraries loaded through
dlopen need the target `LD_LIBRARY_PATH` even when the ELF itself links correctly.

The C++ gate reuses test_cpp.sh and both original linkage variants. It checks
containers/streams, exceptions across a DSO, directory traversal, GNU compatibility
exports and loaded-runtime identity. Its native build-tool prerequisite remains
in execution configuration. The Cyclone DDS companion checks five increasing
message payloads and graceful publisher SIGINT shutdown. The graphics companion
executes the existing dispatch test without requiring a display or vendor backend.
Its vendor lookup is explicitly disabled. Native `egl_vendor_test` retains
the vendor-extension assertion, and `glx_display_test` retains display coverage.

## Scope

Each ARM child in these selected shell harnesses is explicitly wrapped. This is
not a general `--run_under` backend for arbitrary shell/Python tests or complete
ROS launch trees. Those still need a qualified child-execution environment as
part of Phase 8.3; wrapping a shell script itself with qemu-user is insufficient.
No host-wide binfmt registration is performed. Emulation shares the host kernel
and network, and establishes no GPU, Agnocast kernel-module, real-time,
performance or physical Thor qualification.

When changing emulator/userspace/compiler inputs, rerun the selected gates and
the affected native regressions. Inspect the runfiles actually executed: target
application ELF and libraries must be ARM, while QEMU, the native launcher and
build tools must remain x86. An unused standalone runfiles directory may belong
to an earlier configuration. See the
[platform convention](../../../docs/bazel/development/build-rules.md#target-and-execution-platforms)
and [qualification plan](../../../docs/bazel/PLAN.md#phase-82-cross-bootstrap).
