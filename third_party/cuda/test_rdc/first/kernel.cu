// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <cuda_runtime.h>

__device__ float shared_offset(float value) { return value + 2.F; }

__global__ void first_kernel(float * output) { *output = shared_offset(3.F); }

extern "C" int first_rdc_value(float * output)
{
  float * device = nullptr;
  auto status = cudaMalloc(&device, sizeof(float));
  if (status != cudaSuccess) return status;
  first_kernel<<<1, 1>>>(device);
  status = cudaGetLastError();
  if (status == cudaSuccess) {
    status = cudaMemcpy(output, device, sizeof(float), cudaMemcpyDeviceToHost);
  }
  const auto released = cudaFree(device);
  return status == cudaSuccess ? released : status;
}
