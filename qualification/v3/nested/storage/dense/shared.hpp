#pragma once
#include <rosidl_storage_cpp/ops.hpp>
#include <string>
#include <vector>

struct SharedAllocation
{
  rosidl_storage::Region region;
  bool found = false;

  template<class T>
  void operator()(const std::vector<T> & v)
  {
    if (!found && v.capacity()) {
      found = region.contains(region.context, v.data(), v.capacity() * sizeof(T));
    }
  }

  void operator()(const std::string & s)
  {
    if (found) return;
    // Inline storage lives in its parent. It cannot be retained separately.
    const auto p = reinterpret_cast<uintptr_t>(s.data());
    const auto b = reinterpret_cast<uintptr_t>(&s);
    if (p >= b && p - b < sizeof(s)) return;
    found = region.contains(region.context, s.data(), s.capacity() + 1);
  }
};
