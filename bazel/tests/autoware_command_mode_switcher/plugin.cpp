// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <autoware_command_mode_switcher/command_plugin.hpp>
#include <autoware_command_mode_types/modes.hpp>
#include <autoware_command_mode_types/sources.hpp>
#include <pluginlib/class_list_macros.hpp>
namespace bazel_tests
{
class Stop : public autoware::command_mode_switcher::CommandPlugin
{
public:
  uint16_t mode() const override { return autoware::command_mode_types::modes::stop; }
  uint16_t source() const override { return autoware::command_mode_types::sources::stop; }
  bool autoware_control() const override { return true; }
  void initialize() override {}
};
class Autonomous : public Stop
{
public:
  uint16_t mode() const override { return autoware::command_mode_types::modes::autonomous; }
  uint16_t source() const override { return autoware::command_mode_types::sources::main; }
};
}  // namespace bazel_tests
PLUGINLIB_EXPORT_CLASS(bazel_tests::Stop, autoware::command_mode_switcher::CommandPlugin)
PLUGINLIB_EXPORT_CLASS(bazel_tests::Autonomous, autoware::command_mode_switcher::CommandPlugin)
