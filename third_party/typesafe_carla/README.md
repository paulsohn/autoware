# CARLA 1.0 client provider

This module supplies the Linux x86-64 typesafe-carla 0.8.15 wheel and its matching
typesafe-carla-toolchain 0.19.3 wheel. MODULE.bazel pins both URLs and SHA-256
digests. The wheels require glibc 2.28 or newer. Other architectures are not
qualified by these targets.

The Python binding needs libcodonrt.so even when it uses its prebuilt extension.
Preserve the toolchain wheel, its dist-info and the client's Codon sources and
stamp metadata. The client compares their contents before selecting its prebuilt
extension. A mismatched installation can otherwise compile on first import.
Set TYPESAFE_CARLA_PYCARLA_BUILD=0 in consuming programs and tests. The interface
console scripts enforce this setting before importing the client.

The wheel contains two selected backends:

| TYPESAFE_CARLA_CARLA_REF | LibCarla version | Source commit |
| --- | --- | --- |
| 1.0 | 1.0-3ea166118 | 3ea166118d2c3c094b13b15c5b7a66a9a279998d |
| ue58-dev | 1.0-f522b4626 | f522b4626c4f94c0bf9e59d42d4d1e6cb2d0fd99 |

These ref names select immutable payloads inside the checksum-pinned wheel;
they do not fetch a branch on import. Component defaults remain release 1.0;
the root live CARLA profile explicitly selects ue58-dev. The older release
client cannot decode the newer server's world data, even though both belong
to the 1.0 family. Check exact client/server versions and execute the live gate
before accepting another pair.

LibCarla and the
Codon runtime receive the root-selected LLVM GNU standard library beside their
native payloads, using the wheels' existing relative RUNPATHs. Copy the Python
and native payloads together: the loader resolves __file__ symlinks, so placing
only the additional libraries in runfiles would leave the resolved source-wheel
directory without them. The wheel carries
its Fortran, OpenMP and GNU unwinder dependencies. glibc remains a runtime-host
boundary. Verify loaded paths with client_test before accepting the provider.
Do not substitute this client for the independent CARLA 0.9.15 Python provider.

client_test and development_client_test each check the selected backend's
embedded version/source revision, prebuilt stamp, geometry, declared native
library paths and closed-endpoint failure. Keep both four-case gates when
changing the SDK. The interface's complete offline and native live suites
qualify its consumers separately; unit geometry alone does not establish
server protocol compatibility. The selected live fixture reports
1.0-d795c0dc1 (source d795c0dc1fd63818aaaadf442114ab36114bcc72), paired with
the ue58-dev backend above. Full driving is a separate product gate.
