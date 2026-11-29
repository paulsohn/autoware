// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "test_cpp_library.hpp"

#include <sstream>
#include <stdexcept>
std::string runtime_join(const std::vector<std::string> & values)
{
  std::ostringstream result;
  for (const auto & value : values) result << value << ':';
  return result.str();
}
void runtime_reject()
{
  throw std::out_of_range("shared-library exception");
}
