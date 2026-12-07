# Linux graphics dispatch runtime

The registry's libglvnd 1.7.0.rcr.0 supplies link-time stubs. Applications that
load PCL/VTK/OpenCV libraries still need real GL dispatch DSOs, even in a launch
that creates no graphical context. This provider selects GLVND 1.7.0 and its
X11/XCB load dependencies for Ubuntu 24.04 amd64 and arm64. The configured
`@platforms//cpu` constraint selects the matching payload; CPU selection remains
root-owned.

archives.json pins twelve amd64 binary archives by package version, URL-relative
filename and SHA-256 from Ubuntu's official
[noble main amd64 metadata](https://archive.ubuntu.com/ubuntu/dists/noble/main/binary-amd64/Packages.xz),
inspected 2026-11-20. Bazel downloads and extracts these payloads with its native
[repository archive API](https://bazel.build/rules/lib/builtins/repository_ctx).
No apt/dpkg resolver, maintainer script, host package install or host-file copy
participates. Their per-package copyright notices remain declared resources.
The root selects this runtime alongside its other pinned SDK inputs.

archives_aarch64.json selects the same twelve package versions from the official
[noble main arm64 index](https://ports.ubuntu.com/ubuntu-ports/dists/noble/main/binary-arm64/Packages.xz)
and its noble-updates counterpart, inspected 2026-12-07. The repository selects
the appropriate archive base and library triplet. `:copyrights` follows the same
architecture choice as `:runtime`, so consumers keep one public provider label.

This is a binary runtime provider, not a replacement for registry build headers
or an implementation of a GPU driver. The headless provider gate is
//third_party/graphics_runtime:dispatch_test: load all five real dispatch DSOs,
query the real EGL version and verify error-state behavior with vendor lookup
explicitly disabled. libglvnd returns an empty client-extension string without
a vendor; requiring EGL_EXT_client_extensions would silently depend on the host.
Product acceptance also
requires the selected application's complete relocated behavior/library audit.
The ARM companion `//bazel/tests/cross:graphics_dispatch_test` runs these same
assertions through upstream QEMU with a declared Ubuntu ARM loader/libc; see the
[cross-test guide](../../bazel/tests/cross/README.md). Native display behavior
also has `:glx_display_test`, requiring authenticated DISPLAY/XAUTHORITY. The
separate `:egl_vendor_test` retains the required EGL_EXT_client_extensions
assertion with a host vendor implementation, alongside the version/error checks.
Run all three native runners for the complete module suite. ARM
vendor backends, display rendering and full upstream graphics conformance remain
separate qualification; headless dispatch does not establish them.
