# CARLA 1.0 client provider

This module supplies the Linux x86-64 typesafe-carla 0.8.7 wheel and its matching
typesafe-carla-toolchain 0.19.3 wheel. MODULE.bazel pins both URLs and SHA-256
digests. The wheels require glibc 2.28 or newer. Other architectures are not
qualified by these targets.

The Python binding needs libcodonrt.so even when it uses its prebuilt extension.
Preserve the toolchain wheel, its dist-info and the client's Codon sources and
stamp metadata. The client compares their contents before selecting its prebuilt
extension. A mismatched installation can otherwise compile on first import.
Set TYPESAFE_CARLA_PYCARLA_BUILD=0 in consuming programs and tests. The interface
console scripts enforce this setting before importing the client.

Select TYPESAFE_CARLA_CARLA_REF=1.0 for the CARLA 1.0 profile. LibCarla and the
Codon runtime receive the root-selected LLVM GNU standard library beside their
native payloads, using the wheels' existing relative RUNPATHs. Copy the Python
and native payloads together: the loader resolves __file__ symlinks, so placing
only the additional libraries in runfiles would leave the resolved source-wheel
directory without them. The wheel carries
its Fortran, OpenMP and GNU unwinder dependencies. glibc remains a runtime-host
boundary. Verify loaded paths with client_test before accepting the provider.
Do not substitute this client for the independent CARLA 0.9.15 Python provider.

Preparation checks verified the wheel digests, matching prebuilt stamp, native
geometry and client protocol version 1.0. Bazel client_test passes all four
checks, including declared native-library paths. The interface's 69 original
simulator-free cases and three package runtime checks pass. Server
interoperability requires a separately
qualified CARLA 1.0 server with ROS 2 and Cyclone DDS enabled.
