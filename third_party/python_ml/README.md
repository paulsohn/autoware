# CPU scientific learning provider

This module supplies CPU PyTorch, Numba/llvmlite, scikit-learn and the
Plotly/simplejson dependencies used by numerical simulation tools. Consumers use
`@python_ml//:torch`, `:numba`, `:sklearn`, `:plotly` and `:simplejson`.
Root selects this module with an adjacent versionless dependency/local override.

MODULE.bazel pins official wheels and their transitive inputs by URL and SHA-256.
The qualified profile is CPython 3.14 on Linux x86_64, reusing RCR's
NumPy/common Python dependencies and the existing `@scipy` provider. PyTorch
comes from the official CPU index, avoiding a second CUDA installation. SymPy's
mpmath upper bound is respected. Other Python/platform profiles require separate
qualified inputs. The complete provider gate passes for this profile; it does not qualify all
features of these libraries.

Native wheel imports must use the product's selected GNU C++ runtime. The
`gnu_runtime` filegroup exports the source-built shared libstdc++ and pinned
libgcc unwinder for runtime assembly. A consumer must arrange loader lookup or
preloading; a Python data dependency alone does not change the native loader's
search path. The test explicitly loads the unwinder followed by libstdc++ before
native imports and verifies that the process maps only that C++ runtime. Do not
use the host libstdc++ to hide a missing ABI export. The selected Clang currently
needs [the scoped compatibility workaround](../llvm/patches/gnu_exception_ptr_abi.patch).
Its complete rebuilt-runtime and native Python/JIT gate passes.

Python entrypoints mixing these wheels with registry-built ROS extensions must
preload the GNU unwinder before any native imports. Depend on
`@python_ml//:runtime` and retain the returned handle:

```python
from python_ml_runtime import preload_gnu_unwinder
_unwinder = preload_gnu_unwinder()
```

The helper resolves the declared libgcc input through its own repository mapping
and loads it globally. Publishing a library under lib/ alone does not establish
which unwinder binds first. A Bazel-owned bootstrap can call the unchanged
component entrypoint afterward. Do not replace this with a font-cache warmup,
import-order workaround or host library. Smart MPC verifies ROS and fresh-cache
Matplotlib in the same interpreter, including a deliberate native font exception.

The GNU bootstrap selects the pinned libgcc 12.2 archive for the target CPU
(Linux x86_64 or AArch64) and exposes it at a stable module-owned runfiles path.
Consumers keep using `:runtime`, `:gnu_runtime` and `gnu_py_binary`; they do not
select an artifact repository. The numerical-wheel targets retain their separate
x86_64 constraints; ARM bootstrap support does not qualify those wheel profiles.

Run the provider's complete seven-case gate and the affected generic runtime suite:

```sh
env -i HOME="$HOME" PATH="$HOME/.local/bin:/usr/bin:/bin" \
  bazel test --config=runtime --config=no-agnocast --local_test_jobs=1 \
  --strategy=TestRunner=local --test_output=errors \
  @python_ml//... //third_party/runtime/...
```

The cases exercise Torch CPU gradients/checkpoint reload, actual Numba native JIT,
SciPy/sklearn polynomial fitting and joblib serialization, plus Plotly/simplejson
output. Smart MPC's extension, controller and ROS behavior remain a separate
consumer gate. Offline Gaussian-process training through GPy is not supplied by
this provider; it is not an unconditional controller dependency. A later training
target must qualify its own GPy dependency rather than importing a host install.

For a source file that has its own main block, use the provider-owned bootstrap:

```starlark
load("@python_ml//:defs.bzl", "gnu_py_binary")

gnu_py_binary(
    name = "plotter",
    main = "scripts/plotter.py",
    deps = ["@rclpy", requirement("matplotlib")],
)
```

`gnu_py_binary` accepts the other `py_binary` attributes. It generates a main
that loads the declared GNU unwinder, resolves the original source through
runfiles, and executes it as `__main__`. Keep source behavior and import order
unchanged. Source-directory imports, `__file__`, and CLI arguments retain their
ordinary script semantics. Register the binary through the existing ament
executable registration rule; do not register the generated main source.
The public launcher works when started directly or through a registered command
or subprocess. A child that bypasses the launcher and invokes a raw Python source
file must arrange its own native-runtime initialization.

The `gnu_py_binary_test` gate runs an actual ROS-first Matplotlib import,
rendering and native font exception with a new cache in every child process.
It also checks a two-hop command symlink under a path with spaces and original
main identity in help output. The existing scientific-wheel suite remains
required; this targeted probe does not replace it.
