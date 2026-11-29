// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <pluginlib/class_list_macros.hpp>
#include <redundancy_switcher_interface/plugin/event_gateway.hpp>
#include <redundancy_switcher_interface/plugin/i_adapter_plugin.hpp>
namespace bazel_tests
{
class StableAdapter : public autoware::redundancy_switcher::IAdapterPlugin
{
public:
  void initialize(
    autoware::agnocast_wrapper::Node *,
    std::shared_ptr<autoware::redundancy_switcher::EventGateway> gateway) override
  {
    using namespace autoware::redundancy_switcher;
    gateway->submit(SetSwitcherSignalsEvent{{SwitcherSignals{true, false, false}, "test"}});
    gateway->submit(SetActiveControlUnitEvent{{ActiveControlUnit{{0, 2}}, "test"}});
  }
  void execute(const autoware::redundancy_switcher::OutputCommand &) override {}
};
}  // namespace bazel_tests
PLUGINLIB_EXPORT_CLASS(bazel_tests::StableAdapter, autoware::redundancy_switcher::IAdapterPlugin)
