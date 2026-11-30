// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <gtest/gtest.h>

#include <cstdlib>
#include <filesystem>
int main(int argc, char ** argv)
{
  // Original evaluators write relative metric files when their nodes are destroyed.
  if (const auto * tmp = std::getenv("TEST_TMPDIR")) std::filesystem::current_path(tmp);
  testing::InitGoogleTest(&argc, argv);
  return RUN_ALL_TESTS();
}
