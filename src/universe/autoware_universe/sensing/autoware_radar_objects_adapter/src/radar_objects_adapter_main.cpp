// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0

#include "radar_objects_adapter_node.hpp"

#include <callback_isolated_executor/callback_isolated_executor.hpp>
#include <rmw/rmw.h>

#include <cstring>
#include <memory>

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  {
    auto node = std::make_shared<autoware::radar_objects_adapter::RadarObjectsAdapterNode>(
      rclcpp::NodeOptions{});
    if (std::strcmp(rmw_get_implementation_identifier(), "rmw_agnocast") == 0) {
      CallbackIsolatedExecutor executor;
      executor.add_node(node);
      executor.spin();
    } else {
      rclcpp::spin(node);
    }
  }
  rclcpp::shutdown();
  return 0;
}
