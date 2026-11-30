// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#ifndef BAZEL_TESTS_SYSTEM_MONITOR_FIXTURE_HPP_
#define BAZEL_TESTS_SYSTEM_MONITOR_FIXTURE_HPP_
#include <ament_index_cpp/get_package_prefix.hpp>

#include <cstdlib>
#include <filesystem>
#include <stdexcept>
#include <string>
namespace system_monitor_fixture
{
inline std::string prepare(int & argc, char **& argv, bool cpu = false)
{
  if (argc < 3) throw std::runtime_error("Expected declared free1 and process fixture arguments");
  namespace fs = std::filesystem;
  const auto free = fs::absolute(argv[1]);
  const auto fixtures = fs::absolute(argv[2]).parent_path();
  const char * tmp = std::getenv("TEST_TMPDIR");
  if (!tmp) throw std::runtime_error("TEST_TMPDIR is required for writable original fixtures");
  const auto work = fs::path(tmp) / "original_driver";
  fs::create_directories(work);
  fs::copy_file(free, work / "free1", fs::copy_options::overwrite_existing);
  for (const auto & f : fs::directory_iterator(fixtures))
    if (f.path().extension() == ".bz2")
      fs::copy_file(f.path(), work / f.path().filename(), fs::copy_options::overwrite_existing);
  if (cpu && fs::exists("/tmp/msr_reader.sock"))
    throw std::runtime_error(
      "The original CPU fixture needs exclusive /tmp/msr_reader.sock; stop its owner or use an "
      "isolated test environment");
  const auto prefix =
    fs::absolute(ament_index_cpp::get_package_prefix("autoware_system_monitor")).string();
  const auto sdk = prefix + "/lib/autoware_system_monitor/linux_tools";
  const auto path = sdk + "/bin:" + (std::getenv("PATH") ? std::getenv("PATH") : "/usr/bin:/bin");
  const auto libs = prefix + "/lib:" + sdk + "/payload/lib/x86_64-linux-gnu:" + sdk +
                    "/payload/usr/lib/x86_64-linux-gnu";
  setenv("PATH", path.c_str(), 1);
  setenv("LD_LIBRARY_PATH", libs.c_str(), 1);
  setenv("AMENT_PREFIX_PATH", prefix.c_str(), 1);
  setenv("LC_ALL", "C", 1);
  fs::current_path(work);
  argc -= 2;
  argv += 2;
  return (work / "test_driver").string();
}
}  // namespace system_monitor_fixture
#endif
