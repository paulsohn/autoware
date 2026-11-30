// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "fixture.hpp"
#define main original_main
#include "test/src/process_monitor/test_process_monitor.cpp"
#undef main
int main(int argc, char ** argv)
{
  auto executable = system_monitor_fixture::prepare(argc, argv);
  argv[0] = executable.data();
  return original_main(argc, argv);
}
