# CPU emulation checks

The root pins BCR `rules_qemu` 0.4.0. Its module extension selects checksum-pinned
QEMU 11.0.0 static prebuilts (artifact release 11.0.0.1); its `qemu_binary` rule
owns emulator toolchain resolution, platform transitions, launcher generation
and application runfiles. No local emulator repository or QEMU rule is needed.
See the [upstream rules](https://github.com/hermeticbuild/rules_qemu/tree/v0.4.0).

The root separately selects Ubuntu arm64 and amd64 libc6 2.39-0ubuntu8.12 in
[emulation.MODULE.bazel](../../platforms/emulation.MODULE.bazel). The shared
[Debian extraction helper](../../../third_party/deb_payloads/README.md) unpacks
its data without installing host packages or executing maintainer scripts.
This userspace fixture is independent of the compiler's GNU 2.34 link sysroot;
it is not a complete JetPack filesystem.

## Execution matrix on an x86 worker

`qemu` enables the explicit wrapper/companion targets in this package. It does
not automatically wrap ordinary compiled targets such as `//bazel/tests:talker`.
`//bazel/tests/cross:talker` and `:pubsub_test` are examples of explicit wrappers
and companions. With the host-derived native default on a Linux x86-64 worker:

| CPU profile | `--config=qemu` | Ordinary compiled binary/test | Explicit QEMU wrapper/companion |
| --- | --- | --- | --- |
| None | No | Native x86-64 | Disabled |
| `linux-x86_64` | No | Native x86-64 | Disabled |
| `linux-aarch64` | No | Builds ARM; needs an ARM executor | Disabled |
| None | Yes | Native x86-64 | QEMU emulating x86-64 |
| `linux-x86_64` | Yes | Native x86-64 | QEMU emulating x86-64 |
| `linux-aarch64` | Yes | ARM; still needs an execution mechanism | QEMU emulating AArch64 |

Without QEMU opt-in, the wrappers are incompatible. An ordinary ARM test target
may analyze successfully; that alone does not provide a compatible runner.
Directly executing an ARM ELF on this worker fails without an external emulation
handler. With QEMU opt-in, the test executor permits native harnesses but does
not insert an emulator into ordinary targets. These statements concern compiled
executables: shell/Python harnesses
can have their own interpreter and child-process requirements.

## Build and test

```sh
bazel build --config=linux-aarch64 --config=no-agnocast \
  //third_party/runtime:cpp_probe_static_deps \
  //third_party/runtime:cpp_probe_dynamic_deps \
  //bazel/tests:talker //bazel/tests:listener
for cpu in linux-x86_64 linux-aarch64; do
  bazel test --config="$cpu" --config=qemu --config=no-agnocast \
    --nocache_test_results --local_test_jobs=1 --test_output=errors \
    //bazel/tests/cross:cpp_runtime_test //bazel/tests/cross:pubsub_test \
    //bazel/tests/cross:graphics_dispatch_test
done
```

The CPU profiles select an explicit application CPU/ABI and separate output
suffix. They produce ordinary executables for deployment; build tools follow
the host-derived Linux execution platform. No CPU profile forces an x86 worker.
Omitting CPU profiles retains the host-derived native target default.

Independently adding `qemu` registers `//bazel/platforms:qemu_tests`, which permits
the declared native Linux test harnesses to execute independently of the target
CPU. It sets no application platform, worker CPU or output suffix. The public
companions/wrappers match that existing registration option; without it they
are incompatible. No additional Boolean flag duplicates the execution profile.
The generic CPU config alone does not arrange execution of cross-built tests.
JetPack-specific GPU SDK selection remains a separate gate.

## Composition and runtime environment

Keep compiled targets and original test assertions unchanged. This package wraps
the selected target ELF binaries with upstream `qemu_binary` and invokes them from
standard `sh_test` harnesses. It does not implement a replacement test rule or
maintain a separate execution-enabled build setting.

The small `with_userspace.sh` bootstrap resolves the declared target loader and
sets QEMU_LD_PREFIX, QEMU_CPU=max and target-only QEMU_SET_ENV. Its library path
includes the target libc and the application's normal runfiles `lib` directory.
BUILD aliases select loader/runtime files from the target CPU; the script derives
the prefix and library directory from that loader, without inspecting the host.
The amd64 fixture also declares the ELF interpreter's `lib64` alias.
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

Each target child in these selected shell harnesses is explicitly wrapped. This is
not a general `--run_under` backend for arbitrary shell/Python tests or complete
ROS launch trees. The [AArch64 VM runner](vm/README.md) supplies a process-tree
environment and passes the original generic runtime suite; the full core launch
gate remains pending in Phase 8.3. Wrapping a shell script itself with qemu-user
is insufficient.
No host-wide binfmt registration is performed. Emulation shares the host kernel
and network, and establishes no GPU, Agnocast kernel-module, real-time,
performance or physical Thor qualification.

When changing emulator/userspace/compiler inputs, rerun the selected gates and
the affected native regressions. Inspect the runfiles actually executed: target
application ELF and libraries must match the selected CPU, while QEMU, the native
launcher and build tools must match their execution platform. Same-CPU emulation
also needs evidence that the emulator actually ran, such as a retained QEMU
syscall trace; matching ELF machine types alone cannot prove that. An unused
standalone runfiles directory may belong to an earlier configuration. See the
[platform convention](../../../docs/bazel/development/build-rules.md#target-and-execution-platforms)
and [qualification plan](../../../docs/bazel/PLAN.md#phase-82-cross-bootstrap).

Execution on a native ARM worker remains unverified without such a worker.
The configuration and upstream QEMU toolchains permit both worker CPUs; this
is not qualification of every dependency for an ARM builder.
