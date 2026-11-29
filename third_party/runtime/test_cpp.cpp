// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "test_cpp_library.hpp"

#include <dlfcn.h>

#include <filesystem>
#include <fstream>
#include <iostream>
#include <set>
#include <stdexcept>
#if !defined(__GLIBCXX__) || defined(_LIBCPP_VERSION)
#error "The selected application C++ runtime must be libstdc++."
#endif
int main(int argc, char ** argv)
{
  if (runtime_join({"objects", "cross", "the", "DSO"}) != "objects:cross:the:DSO:") return 1;
  try {
    runtime_reject();
    return 2;
  } catch (const std::out_of_range & error) {
    if (std::string(error.what()) != "shared-library exception") return 3;
  }
  std::ifstream maps("/proc/self/maps");
  if (!maps) return 4;
  std::set<std::string> libraries;
  std::string line;
  while (std::getline(maps, line)) {
    if (
      line.find("libc++.so") != std::string::npos ||
      line.find("libc++abi.so") != std::string::npos) {
      std::cerr << "Unexpected LLVM C++ runtime: " << line << '\n';
      return 5;
    }
    if (line.find("libstdc++.so") != std::string::npos) {
      const auto path = line.find('/');
      if (path != std::string::npos) libraries.insert(line.substr(path));
    }
  }
  if (libraries.size() != 1) {
    std::cerr << "Expected one GNU C++ shared runtime, found " << libraries.size() << '\n';
    return 6;
  }
  if (argc != 2 || !std::filesystem::equivalent(*libraries.begin(), argv[1])) {
    std::cerr << "Loaded a different GNU runtime than the declared provider\n";
    return 7;
  }
  // Older binary consumers call these out-of-line complete-object variants.
  for (const auto * symbol :
       {"_ZNSt15__exception_ptr13exception_ptrC1Ev",
        "_ZNSt15__exception_ptr13exception_ptrC1ERKS0_",
        "_ZNSt15__exception_ptr13exception_ptrD1Ev"}) {
    if (!dlvsym(RTLD_DEFAULT, symbol, "CXXABI_1.3.3")) {
      std::cerr << "Missing GNU exception_ptr compatibility export: " << symbol << '\n';
      return 10;
    }
  }
  const std::filesystem::path runtime(argv[1]);
  bool found = false;
  for (const auto & entry : std::filesystem::directory_iterator(runtime.parent_path())) {
    if (entry.path().filename() == runtime.filename()) found = true;
  }
  if (!found) return 8;
  found = false;
  for (const auto & entry : std::filesystem::recursive_directory_iterator(runtime.parent_path())) {
    if (entry.path().filename() == runtime.filename()) found = true;
  }
  if (!found) return 9;
  std::cout << "GNU strings, vectors, streams, cross-DSO exceptions, directory traversal and one "
               "runtime passed\n";
}
