// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <rmw_agnocast/host_cloud_view.hpp>
#include <agnocast/agnocast_publisher.hpp>

#include <cstdlib>
#include <span>
#include <stdexcept>
#include <vector>

namespace benchmark {
inline const std::string & buffer_backend()
{
  static const std::string cpu = "cpu";
  return cpu;
}

inline bool explicit_subscription()
{
  return std::getenv("BENCH_TYPED_INPUT") != nullptr;
}

inline void resize_point_payload(rosidl::Buffer<uint8_t> & buffer, size_t size)
{
  if (std::getenv("BENCH_PAYLOAD_SCOPE")) {
    struct SharedAllocation {
      SharedAllocation() { agnocast::increment_borrowed_publisher_num(); }
      ~SharedAllocation() { agnocast::decrement_borrowed_publisher_num(); }
    } allocation;
    buffer.resize(size);
  } else {
    buffer.resize(size);
  }
}

class InputBytes {
public:
  std::span<const uint8_t> bytes;
  explicit InputBytes(const rosidl::Buffer<uint8_t> & buffer)
  {
    if (std::getenv("AGNOCAST_RMW_HOST_VIEW")) {
      if (buffer.get_backend_type() != "agnocast_host_view") {
        throw std::runtime_error("expected receiver-owned Agnocast host view");
      }
      bytes = dynamic_cast<const rmw_agnocast::HostCloudView &>(*buffer.get_impl()).bytes();
    } else {
      bytes = static_cast<const std::vector<uint8_t> &>(buffer);
    }
  }
};

inline void prepare_output(rosidl::Buffer<uint8_t> &) {}
}  // namespace benchmark
