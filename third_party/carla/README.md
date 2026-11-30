# CARLA Python client

This module supplies the `carla` import for CPython 3.14 on Linux x86_64. It pins
the published carla-0-9-15 0.0.1 wheel by SHA-256. Its CARLA protocol/client version
is 0.9.15. Official carla 0.9.15 wheels do not support this interpreter.

The provider is a third-party rebuild, not an official CARLA wheel:
[package metadata](https://pypi.org/project/carla-0-9-15/0.0.1/) and
[publisher build recipe](https://github.com/sshawn9/build-carla/tree/main/0.9.15/python-api).
The recipe builds the 0.9.15 client with Python compatibility patches, then repairs
native library paths with auditwheel. Recipe inspection does not attest how the
published wheel was built. Selected artifact: `carla_0_9_15-0.0.1-cp314-cp314-manylinux_2_31_x86_64.whl`.
SHA-256: `75ebe89294f986c5c2b88724b5b529001d476eea16fd3e98e5b043a965fdfdd6`.

Bazel downloads the wheel as an archive and stages its Python/native payload.
The wheel owns its private image codec DSOs. Its private native directory also
contains the pinned zlib, selected GNU libstdc++ and LLVM unwinder providers.
The wheel's relative RPATH locates that directory; patchelf changes the three
copied providers' Bazel-relative RUNPATHs to `$ORIGIN`, so their dependencies
resolve beside them. The client test checks actual loaded zlib/libstdc++ paths,
native geometry, the 0.9.15 client version and a bounded closed-endpoint failure.

Python remains the selected Bazel interpreter. glibc, the ELF loader and libgcc_s
remain platform/runtime responsibilities. No pip installation, CARLA server image
or host interpreter is selected here. The wheel is CPython-3.14/Linux-x86_64
specific. Other interpreters, architectures and live-server compatibility are
not qualified by these client/package tests.
