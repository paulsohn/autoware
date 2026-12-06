// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <cuda_runtime.h>

extern __device__ float shared_offset(float value);

__global__ void second_kernel(float * output) { *output = shared_offset(7.F); }

extern "C" int second_rdc_value(float * output)
{
  float * device = nullptr;
  auto status = cudaMalloc(&device, sizeof(float));
  if (status != cudaSuccess) return status;
  second_kernel<<<1, 1>>>(device);
  status = cudaGetLastError();
  if (status == cudaSuccess) {
    status = cudaMemcpy(output, device, sizeof(float), cudaMemcpyDeviceToHost);
  }
  const auto released = cudaFree(device);
  return status == cudaSuccess ? released : status;
}
