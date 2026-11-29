// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <pluginlib/class_loader.hpp>
#include <redundancy_switcher_interface/plugin/i_adapter_plugin.hpp>

#include <gtest/gtest.h>

TEST(RedundancyPluginFactories, CreateAndDestroyBeforeInitialization)
{
  pluginlib::ClassLoader<autoware::redundancy_switcher::IAdapterPlugin> loader(
    "autoware_redundancy_switcher_interface", "autoware::redundancy_switcher::IAdapterPlugin");
  const auto classes = loader.getDeclaredClasses();
  ASSERT_EQ(classes.size(), 3U);
  for (const auto & type : classes) {
    SCOPED_TRACE(type);
    auto plugin = loader.createSharedInstance(type);
    ASSERT_NE(plugin, nullptr);
    plugin.reset();
  }
}
