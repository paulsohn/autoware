// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <ament_index_cpp/get_resource.hpp>
#include <autoware/velodyne_monitor/velodyne_monitor.hpp>
#include <rclcpp/rclcpp.hpp>

#include <diagnostic_msgs/msg/diagnostic_array.hpp>

#include <arpa/inet.h>
#include <cpprest/http_listener.h>
#include <gtest/gtest.h>
#include <sys/socket.h>
#include <unistd.h>

#include <atomic>
#include <chrono>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>

namespace
{
using Status = diagnostic_msgs::msg::DiagnosticStatus;
using namespace std::chrono_literals;

unsigned short available_port()
{
  const int fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
  if (fd < 0) throw std::runtime_error("Cannot allocate loopback HTTP socket");
  sockaddr_in address{};
  address.sin_family = AF_INET;
  address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  socklen_t size = sizeof(address);
  if (
    bind(fd, reinterpret_cast<sockaddr *>(&address), size) != 0 ||
    getsockname(fd, reinterpret_cast<sockaddr *>(&address), &size) != 0) {
    close(fd);
    throw std::runtime_error("Cannot select loopback HTTP port");
  }
  close(fd);
  return ntohs(address.sin_port);
}

class Monitor : public autoware::velodyne_monitor::VelodyneMonitor
{
public:
  using VelodyneMonitor::checkConnection;
  using VelodyneMonitor::checkMotorRpm;
  using VelodyneMonitor::checkTemperature;
  using VelodyneMonitor::VelodyneMonitor;
  void update() { updater_.force_update(); }
};

class HttpMonitorTest : public ::testing::Test
{
protected:
  void SetUp() override
  {
    address_ = "127.0.0.1:" + std::to_string(available_port());
    listener_ =
      std::make_unique<web::http::experimental::listener::http_listener>("http://" + address_);
    listener_->support(web::http::methods::GET, [this](web::http::http_request request) {
      if (unavailable_) {
        request.reply(web::http::status_codes::ServiceUnavailable);
        return;
      }
      auto json = web::json::value::object();
      const auto path = request.relative_uri().path();
      if (path == "/cgi/info.json") {
        json["model"] = web::json::value::string("VLP-16");
        json["serial"] = web::json::value::string("loopback-fixture");
      } else if (path == "/cgi/diag.json") {
        const double temperature = temperature_;
        const auto raw = static_cast<int>(std::lround(
          (1.8639 - ((temperature + 1481.96) * (temperature + 1481.96) - 2.1962e6) * 3.88e-6) *
          4096.0 / 5.0));
        json["volt_temp"]["top"]["lm20_temp"] = web::json::value::number(raw);
        json["volt_temp"]["bot"]["lm20_temp"] = web::json::value::number(raw);
      } else if (path == "/cgi/settings.json") {
        json["rpm"] = web::json::value::number(600);
      } else if (path == "/cgi/status.json") {
        json["motor"]["rpm"] = web::json::value::number(rpm_.load());
      } else {
        request.reply(web::http::status_codes::NotFound);
        return;
      }
      request.reply(web::http::status_codes::OK, json);
    });
    listener_->open().wait();
    rclcpp::NodeOptions options;
    options.parameter_overrides(
      {{"ip_address", address_},
       {"timeout", 0.5},
       {"temp_cold_warn", -5.0},
       {"temp_cold_error", -10.0},
       {"temp_hot_warn", 75.0},
       {"temp_hot_error", 80.0},
       {"rpm_ratio_warn", 0.8},
       {"rpm_ratio_error", 0.7}});
    monitor_ = std::make_shared<Monitor>(options);
  }
  void TearDown() override
  {
    monitor_.reset();
    listener_->close().wait();
  }
  std::atomic<double> temperature_{30.0};
  std::atomic<int> rpm_{600};
  std::atomic<bool> unavailable_{false};
  std::string address_;
  std::unique_ptr<web::http::experimental::listener::http_listener> listener_;
  std::shared_ptr<Monitor> monitor_;
};

TEST_F(HttpMonitorTest, ThresholdsAndHttpFailureRecovery)
{
  diagnostic_updater::DiagnosticStatusWrapper result;
  monitor_->checkConnection(result);
  ASSERT_EQ(result.level, Status::OK) << result.message;
  for (const auto & [temperature, expected] :
       {std::pair{30.0, Status::OK},
        {78.0, Status::WARN},
        {85.0, Status::ERROR},
        {-8.0, Status::WARN},
        {-15.0, Status::ERROR},
        {30.0, Status::OK}}) {
    temperature_ = temperature;
    monitor_->checkTemperature(result);
    EXPECT_EQ(result.level, expected) << temperature << ": " << result.message;
  }
  for (const auto & [rpm, expected] :
       {std::pair{600, Status::OK}, {450, Status::WARN}, {360, Status::ERROR}, {600, Status::OK}}) {
    rpm_ = rpm;
    monitor_->checkMotorRpm(result);
    EXPECT_EQ(result.level, expected) << rpm << ": " << result.message;
  }
  unavailable_ = true;
  monitor_->checkConnection(result);
  EXPECT_EQ(result.level, Status::ERROR);
  EXPECT_NE(result.message.find("503"), std::string::npos);
  monitor_->checkTemperature(result);
  EXPECT_EQ(result.level, Status::ERROR);
  monitor_->checkMotorRpm(result);
  EXPECT_EQ(result.level, Status::ERROR);
  unavailable_ = false;
  monitor_->checkConnection(result);
  EXPECT_EQ(result.level, Status::OK);
}

TEST_F(HttpMonitorTest, IndexedComponentPublishesSensorDiagnostics)
{
  std::string resource;
  ASSERT_TRUE(
    ament_index_cpp::get_resource("rclcpp_components", "autoware_velodyne_monitor", resource));
  EXPECT_NE(resource.find("autoware::velodyne_monitor::VelodyneMonitor"), std::string::npos);
  auto peer = std::make_shared<rclcpp::Node>("velodyne_diagnostic_peer");
  bool received = false;
  auto subscription = peer->create_subscription<diagnostic_msgs::msg::DiagnosticArray>(
    "/diagnostics", 10, [&](const diagnostic_msgs::msg::DiagnosticArray & message) {
      int matched = 0;
      for (const auto & status : message.status) {
        if (
          status.name.find("velodyne_") != std::string::npos && status.level == Status::OK &&
          status.hardware_id == "VLP-16: loopback-fixture")
          ++matched;
      }
      received = matched == 3;
    });
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(monitor_);
  executor.add_node(peer);
  const auto deadline = std::chrono::steady_clock::now() + 8s;
  while (!received && std::chrono::steady_clock::now() < deadline) {
    monitor_->update();
    executor.spin_some();
    std::this_thread::sleep_for(50ms);
  }
  EXPECT_TRUE(received);
}
}  // namespace

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  ::testing::InitGoogleTest(&argc, argv);
  const int status = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return status;
}
