// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <autoware_command_mode_decider/plugin.hpp>
#include <autoware_command_mode_types/modes.hpp>
#include <pluginlib/class_list_macros.hpp>

#include <autoware_adapi_v1_msgs/msg/mrm_state.hpp>
#include <autoware_adapi_v1_msgs/msg/operation_mode_state.hpp>

namespace bazel_tests
{
class Decider : public autoware::command_mode_decider::DeciderPlugin
{
public:
  void initialize() override {}
  uint16_t from_operation_mode(uint16_t mode) override
  {
    using State = autoware_adapi_v1_msgs::msg::OperationModeState;
    namespace modes = autoware::command_mode_types::modes;
    if (mode == State::STOP) return modes::stop;
    if (mode == State::AUTONOMOUS) return modes::autonomous;
    return modes::unknown;
  }
  uint16_t to_operation_mode(uint16_t mode) override
  {
    using State = autoware_adapi_v1_msgs::msg::OperationModeState;
    namespace modes = autoware::command_mode_types::modes;
    if (mode == modes::stop) return State::STOP;
    if (mode == modes::autonomous) return State::AUTONOMOUS;
    return State::UNKNOWN;
  }
  uint16_t to_mrm_behavior(uint16_t) override
  {
    return autoware_adapi_v1_msgs::msg::MrmState::NONE;
  }
  std::vector<uint16_t> decide(
    const autoware::command_mode_decider::RequestModeStatus & request,
    const autoware::command_mode_decider::CommandModeStatusTable &) override
  {
    return {request.operation_mode};
  }
};
}  // namespace bazel_tests

PLUGINLIB_EXPORT_CLASS(bazel_tests::Decider, autoware::command_mode_decider::DeciderPlugin)
