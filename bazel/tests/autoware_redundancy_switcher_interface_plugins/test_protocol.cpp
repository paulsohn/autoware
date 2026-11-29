// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "uds_types.hpp"

#include <agnocast/node/agnocast_only_single_threaded_executor.hpp>
#include <autoware/agnocast_wrapper/node.hpp>
#include <nlohmann/json.hpp>
#include <pluginlib/class_loader.hpp>
#include <redundancy_switcher_interface/core_logic/processor.hpp>
#include <redundancy_switcher_interface/plugin/event_gateway.hpp>

#include <gtest/gtest.h>
#include <poll.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#include <array>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <optional>
#include <stdexcept>
#include <thread>

namespace rs = autoware::redundancy_switcher;
namespace wrapper = autoware::agnocast_wrapper;
using namespace std::chrono_literals;
using Json = nlohmann::json;

namespace
{
struct Directory
{
  std::string path;
  Directory()
  {
    char pattern[] = "/tmp/aw_rsi_XXXXXX";
    const auto result = mkdtemp(pattern);
    if (!result) throw std::runtime_error("mkdtemp failed");
    path = result;
  }
  ~Directory() { std::filesystem::remove_all(path); }
};
struct Datagram
{
  int fd = socket(AF_UNIX, SOCK_DGRAM, 0);
  std::string bound;
  explicit Datagram(std::string path = "") : bound(std::move(path))
  {
    if (fd < 0) throw std::runtime_error("socket failed");
    if (!bound.empty()) {
      auto address = destination(bound);
      if (bind(fd, reinterpret_cast<sockaddr *>(&address), sizeof(address)) < 0)
        throw std::runtime_error("bind failed");
    }
  }
  ~Datagram()
  {
    close(fd);
    if (!bound.empty()) unlink(bound.c_str());
  }
  static sockaddr_un destination(const std::string & path)
  {
    sockaddr_un address{};
    address.sun_family = AF_UNIX;
    if (path.size() >= sizeof(address.sun_path)) throw std::runtime_error("socket path too long");
    std::memcpy(address.sun_path, path.c_str(), path.size() + 1);
    return address;
  }
  void send(const std::string & path, const std::vector<uint8_t> & bytes)
  {
    auto address = destination(path);
    if (
      sendto(
        fd, bytes.data(), bytes.size(), 0, reinterpret_cast<sockaddr *>(&address),
        sizeof(address)) < 0)
      throw std::runtime_error("sendto failed");
  }
  std::optional<Json> receive(int timeout_ms = 20)
  {
    pollfd ready{fd, POLLIN, 0};
    if (poll(&ready, 1, timeout_ms) <= 0) return std::nullopt;
    std::array<uint8_t, 4096> buffer;
    const auto size = recv(fd, buffer.data(), buffer.size(), 0);
    if (size <= 0) throw std::runtime_error("recv failed");
    return Json::from_cbor(buffer.begin(), buffer.begin() + size);
  }
};
}  // namespace

TEST(RedundancyProtocol, CborRequestsStatusTimeoutAndRecovery)
{
  Directory directory;
  const auto commands_path = directory.path + "/commands";
  const auto status_path = directory.path + "/status";
  Datagram commands(commands_path), sender;
  auto node = std::make_shared<wrapper::Node>(
    "redundancy_protocol",
    rclcpp::NodeOptions().parameter_overrides(
      {rclcpp::Parameter("is_main_ecu", true),
       rclcpp::Parameter("uds.switcher_command_path", commands_path),
       rclcpp::Parameter("uds.switcher_status_path", status_path),
       rclcpp::Parameter("uds.election_status_timeout_milli", 200.0),
       rclcpp::Parameter("uds.election_request_send_interval_milli", 20.0)}));
  auto processor = std::make_shared<rs::Processor>();
  auto bus = std::make_shared<rs::CommandBus>();
  auto gateway = std::make_shared<rs::EventGateway>(processor, bus);
  pluginlib::ClassLoader<rs::IAdapterPlugin> loader(
    "autoware_redundancy_switcher_interface", "autoware::redundancy_switcher::IAdapterPlugin");
  auto plugin =
    loader.createSharedInstance("autoware::redundancy_switcher::RedundancySwitcherAdapter");
  plugin->initialize(node.get(), gateway);
  bus->add_handler(plugin);
  auto wait = [](auto condition, auto publish) {
    const auto end = std::chrono::steady_clock::now() + 3s;
    do {
      publish();
      if (condition()) return true;
      std::this_thread::sleep_for(5ms);
    } while (std::chrono::steady_clock::now() < end);
    return condition();
  };
  auto packet = [&](auto predicate) {
    return wait(
      [&] {
        const auto value = commands.receive();
        return value && predicate(*value);
      },
      [] {});
  };
  gateway->submit(rs::SetAutowareReadyEvent{{rs::AutowareReady::True, "fixture"}});
  gateway->submit(rs::SetPriorityEvent{{42, "fixture"}});
  ASSERT_TRUE(packet([](const Json & value) {
    return value.at("autoware_ready") == true && value.at("priority") == 42;
  }));
  plugin->execute(rs::SelfInterruptionCommand{});
  ASSERT_TRUE(packet([](const Json & value) { return value.at("self_fault_request") == true; }));
  plugin->execute(rs::ResetCommand{});
  ASSERT_TRUE(packet([](const Json & value) { return value.at("reset_request") == true; }));
  auto send_status = [&](uint8_t state) {
    rs::ElectionStatus value;
    value.node_state = state;
    value.active_nodes = 5;
    sender.send(status_path, Json::to_cbor(Json(value)));
  };
  auto signals = [&] { return gateway->snapshot().switcher; };
  auto wait_status = [&](auto condition, std::optional<uint8_t> state) {
    return wait(condition, [&] {
      if (state) send_status(*state);
      while (commands.receive(0)) {
      }
    });
  };
  auto exercise = [&] {
    ASSERT_TRUE(wait_status(
      [&] {
        auto s = signals();
        return s && s->value.is_stable;
      },
      4));
    ASSERT_TRUE(wait_status(
      [&] {
        auto s = signals();
        return s && s->value.is_self_interrupted;
      },
      7));
    sender.send(status_path, {0xff});
    ASSERT_TRUE(wait_status(
      [&] {
        auto s = signals();
        return s && s->value.is_stable;
      },
      4));
    ASSERT_TRUE(wait_status(
      [&] {
        auto s = signals();
        return s && s->value.is_faulted;
      },
      6));
    ASSERT_TRUE(wait_status(
      [&] {
        auto s = signals();
        return s && s->value.is_stable;
      },
      4));
    ASSERT_TRUE(wait_status(
      [&] {
        auto s = signals();
        return s && s->value.is_faulted && s->annotation.find("timeout") != std::string::npos;
      },
      std::nullopt));
    ASSERT_TRUE(wait_status(
      [&] {
        auto s = signals();
        return s && s->value.is_stable;
      },
      4));
  };
  auto run = [&](auto & executor) {
    std::thread thread([&] { executor.spin(); });
    exercise();
    executor.cancel();
    thread.join();
  };
  if (wrapper::use_agnocast()) {
    agnocast::AgnocastOnlySingleThreadedExecutor executor;
    executor.add_node(node->get_agnocast_node());
    run(executor);
  } else {
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(node->get_rclcpp_node());
    run(executor);
  }
  // Finish the receiver while its node and socket directory are still alive.
  plugin.reset();
}

int main(int argc, char ** argv)
{
  ::testing::InitGoogleTest(&argc, argv);
  wrapper::init(argc, argv, true);
  const int result = RUN_ALL_TESTS();
  wrapper::shutdown();
  return result;
}
