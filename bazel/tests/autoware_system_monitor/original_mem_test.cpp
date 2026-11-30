// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "fixture.hpp"
#define main original_main
#include "test/src/mem_monitor/test_mem_monitor.cpp"
#undef main
int main(int argc, char ** argv)
{
  if (argc < 4) throw std::runtime_error("Expected declared memory snapshot argument");
  namespace fs = std::filesystem;
  const auto snapshot = fs::absolute(argv[3]);
  for (int i = 3; i + 1 < argc; ++i) argv[i] = argv[i + 1];
  argv[--argc] = nullptr;
  auto executable = system_monitor_fixture::prepare(argc, argv);
  const auto tools = fs::path(executable).parent_path() / "memory_tools";
  fs::create_directories(tools);
  fs::copy_file(snapshot, tools / "free", fs::copy_options::overwrite_existing);
  const auto path = tools.string() + ":" + std::getenv("PATH");
  setenv("PATH", path.c_str(), 1);
  argv[0] = executable.data();
  return original_main(argc, argv);
}
