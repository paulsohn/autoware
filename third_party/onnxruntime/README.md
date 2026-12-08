# ONNX Runtime native SDK

This module supplies the Linux x86_64 GPU SDK, matching C/C++ headers and native
execution-provider libraries. Root selects its local override and the existing
CUDA/TensorRT providers. No .NET runtime, host CUDA installation or Python SDK
installation is required. CPU execution is available within this GPU SDK; this
is not a separate no-SDK build of Diffusion Planner.

## Pinned inputs

- [Official ONNX Runtime 1.32.0 native NuGet archive](https://api.nuget.org/v3-flatcontainer/microsoft.ml.onnxruntime.gpu.linux/1.32.0/microsoft.ml.onnxruntime.gpu.linux.1.32.0.nupkg),
  acquired through BCR `onnxruntime_prebuilt` 0.2.0 with the same published SHA512
  integrity value. Select its explicit `1.32.0-linux-x64-gpu_cuda12` repository:
  that catalog entry names this exact archive; the unversioned GPU alias selects
  a different artifact. The catalog flavor is not an ELF ABI inspection.
  Headers and all four core/provider DSOs come from the same archive, source revision
  fab30a46491a40f5e4c968b80e8a59acbbb91b53, C API 32.
- [cuDNN 9.21.0.82 CUDA 13 redistribution](https://developer.download.nvidia.com/compute/cudnn/redist/redistrib_9.21.0.json),
  pinned by SHA256. Its [support matrix](https://docs.nvidia.com/deeplearning/cudnn/backend/v9.21.0/reference/support-matrix.html)
  includes CUDA 13.2, SM120 and driver 580.65.06 or newer. This accepted input
  matches the existing 595 driver profile; no driver/toolkit upgrade was needed.
- Root-selected CUDA 13.2.2, TensorRT 10.16.1.11, GNU runtime and registry zlib.
  The [ORT CUDA provider contract](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html)
  permits newer CUDA 13.x runtimes for its CUDA 13 package.

Full ELF inspection finds CUDA-provider dependencies on cublasLt13, cublas13,
curand10, cudart13 and the runtime driver's libcuda.so.1. The TensorRT provider
also needs nvinfer10, nvonnxparser10 and cuDNN9; cuDNN needs zlib. No cuFFT
component is required by this SDK. The imported core requires GLIBC 2.28 and
GLIBCXX 3.4.22, within the selected platform/runtime boundary.

## Consumer contract

Use `@onnxruntime` for C/C++ headers and core linkage. Its cc_import consumes a
libonnxruntime.so.1 alias matching the actual SONAME. The maintained acquisition
rule normalizes the archive into include/ and lib/ and supplies the library
family's aliases. Its public targets are filegroups, so this module adds a thin
standard copy_to_directory/cc_import/cc_library adapter for CcInfo. Use the public
SDK :include, :shared_library and :lib targets rather than NuGet-internal paths.
Keep all providers at the same release.
`runtime_libs` exports declared shared-library families and aliases, excluding
headers, static archives and CUDA stubs. libz.so.1 resolves to the registry's
source-built zlib owner rather than a host installation.

For an executable, `onnxruntime_cc_binary` records the native command identity
in its generated launcher and forwards normal CLI arguments. The launcher
retains both alias and canonical library directories and preloads the canonical
core so its adjacent providers remain discoverable. A caller-owned capability
condition can omit these SDK runtime inputs. Model, backend, precision and
preparation policy remain caller/product choices. For an existing native test,
use `@onnxruntime//:native_runner` with the existing TensorRT test launcher.

A component library also needs its installed runtime inputs when another
process loads it. Supply `@onnxruntime//:runtime_files` to its ament_index.lib_data;
this PackageFilesInfo installs the same families under lib/. An executable-only
wrapper cannot establish the external container's loader environment. Preserve
this mapping in native/archive assembly, including SONAME aliases.

## Verification

Run the complete SDK suite with the selected runtime and an accessible GPU:

```sh
bazel test --config=runtime --config=no-agnocast --local_test_jobs=1 \
  --test_output=errors @onnxruntime//...
```

All three provider runners pass. Each executes MatMul on the 150-byte IR9/opset17
fixture, checks [5,6] times [[1,2],[3,4]] equals [23,34], and requires a profile
kernel for its requested provider. GPU cases disable CPU fallback; TensorRT-only
fallback to CUDA cannot satisfy the TensorRT assertion. The TensorRT case also
checks that cuDNN loaded the declared zlib library. Reproduce the fixture with
`python3 generate_fixture.py /tmp/matmul.onnx`; its SHA256 is
3be9674c6167c2f785b8abbabe2ce48b04d3f7b26d4b873ae7f73f22ce036569.

Real model-stage and planner behavior gates belong to the consumer, not this
small SDK probe. See the [SDK experiment](../../docs/bazel/JOURNAL.md#phase-9202-onnxruntime-sdk),
[maintained acquisition qualification](../../docs/bazel/JOURNAL.md#onnxruntime-maintained-acquisition)
and [Diffusion Planner acceptance](../../docs/bazel/JOURNAL.md#phase-9202-diffusion-ort) for supported configurations
and numerical/runtime limitations.
