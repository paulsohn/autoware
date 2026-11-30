// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <onnxruntime_cxx_api.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

int main(int argc, char ** argv)
{
  try {
    if (argc != 3) throw std::runtime_error("expected model path and cpu/cuda/tensorrt");
    const std::string provider = argv[2];
    const std::string requested = provider == "cpu"        ? "CPUExecutionProvider"
                                  : provider == "cuda"     ? "CUDAExecutionProvider"
                                  : provider == "tensorrt" ? "TensorrtExecutionProvider"
                                                           : "";
    if (requested.empty()) throw std::runtime_error("unknown provider: " + provider);
    std::cout << "ORT=" << OrtGetApiBase()->GetVersionString() << " API=" << ORT_API_VERSION
              << " requested=" << requested << '\n'
              << Ort::GetApi().GetBuildInfoString() << '\n';
    Ort::Env env(ORT_LOGGING_LEVEL_WARNING, "native-provider-test");
    Ort::SessionOptions options;
    options.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
    const char * tmp = std::getenv("TEST_TMPDIR");
    if (!tmp) throw std::runtime_error("TEST_TMPDIR is absent");
    const std::string profile_prefix = std::string(tmp) + "/ort-" + provider;
    options.EnableProfiling(profile_prefix.c_str());
    const auto & api = Ort::GetApi();
    if (provider != "cpu") {
      options.AddConfigEntry("session.disable_cpu_ep_fallback", "1");
      if (provider == "tensorrt") {
        OrtTensorRTProviderOptionsV2 * trt = nullptr;
        Ort::ThrowOnError(api.CreateTensorRTProviderOptions(&trt));
        auto status = api.SessionOptionsAppendExecutionProvider_TensorRT_V2(options, trt);
        api.ReleaseTensorRTProviderOptions(trt);
        Ort::ThrowOnError(status);
      }
      OrtCUDAProviderOptionsV2 * cuda = nullptr;
      Ort::ThrowOnError(api.CreateCUDAProviderOptions(&cuda));
      auto status = api.SessionOptionsAppendExecutionProvider_CUDA_V2(options, cuda);
      api.ReleaseCUDAProviderOptions(cuda);
      Ort::ThrowOnError(status);
    }
    Ort::Session session(env, argv[1], options);
    std::array<float, 2> input{5.0F, 6.0F};
    const std::array<int64_t, 2> shape{1, 2};
    auto memory = Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);
    auto tensor = Ort::Value::CreateTensor<float>(
      memory, input.data(), input.size(), shape.data(), shape.size());
    const char * inputs[] = {"X"};
    const char * outputs[] = {"Y"};
    auto result = session.Run(Ort::RunOptions{nullptr}, inputs, &tensor, 1, outputs, 1);
    const auto info = result.at(0).GetTensorTypeAndShapeInfo();
    const float * values = result.at(0).GetTensorData<float>();
    if (
      info.GetShape() != std::vector<int64_t>{1, 2} || std::abs(values[0] - 23.0F) > 1e-4F ||
      std::abs(values[1] - 34.0F) > 1e-4F) {
      throw std::runtime_error("MatMul output differs from [23,34]");
    }
    Ort::AllocatorWithDefaultOptions allocator;
    auto profile = session.EndProfilingAllocated(allocator);
    std::ifstream stream(profile.get());
    if (!stream) throw std::runtime_error("profile was not produced");
    std::string json{std::istreambuf_iterator<char>{stream}, std::istreambuf_iterator<char>{}};
    json.erase(
      std::remove_if(
        json.begin(), json.end(),
        [](unsigned char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t'; }),
      json.end());
    if (json.find("\"provider\":\"" + requested + "\"") == std::string::npos) {
      throw std::runtime_error("requested provider executed no profiled graph node: " + requested);
    }
    std::cout << "MatMul=[23,34]; profiled provider=" << requested << '\n';
    if (provider == "tensorrt") {
      std::ifstream maps("/proc/self/maps");
      std::string loaded{std::istreambuf_iterator<char>{maps}, std::istreambuf_iterator<char>{}};
      if (loaded.find("libzlib_shared.so") == std::string::npos) {
        throw std::runtime_error("cuDNN must load the declared zlib provider");
      }
      std::cout << "cuDNN zlib dependency: declared libzlib_shared.so\n";
    }
    return 0;
  } catch (const std::exception & e) {
    std::cerr << e.what() << '\n';
    return 1;
  }
}
