#include <autoware_perception_msgs/msg/detected_objects.hpp>
#include <autoware_perception_msgs/msg/predicted_objects.hpp>
#include <autoware_perception_msgs/msg/tracked_objects.hpp>
#include <autoware_planning_msgs/msg/trajectory.hpp>
#include <nav_msgs/msg/path.hpp>
#include <rclcpp/rclcpp.hpp>
#include <rclcpp/serialization.hpp>
#ifdef NATIVE
#include <agnocast/agnocast.hpp>
#endif

#include <chrono>
#include <fstream>
#include <string>
#include <thread>
#include <vector>
#include <unistd.h>

using namespace std::chrono_literals;
using namespace autoware_perception_msgs::msg;
using autoware_planning_msgs::msg::Trajectory;
using nav_msgs::msg::Path;

void require(bool check, const char * reason)
{
  if (!check) throw std::runtime_error(reason);
}

// Observe all live dynamic allocations. Do not call data() on empty sequences
// to infer whether their invisible capacity belongs to this publisher.
template<class M>
void addresses(const M & m, std::vector<uintptr_t> & out)
{
  out.clear();
  out.push_back(reinterpret_cast<uintptr_t>(&m));
  auto add = [&](const auto & seq) {
    if (!seq.empty()) out.push_back(reinterpret_cast<uintptr_t>(seq.data()));
  };
  add(m.header.frame_id);
  if constexpr (std::is_same_v<M, Path>) {
    add(m.poses);
    for (const auto & p : m.poses) add(p.header.frame_id);
  } else if constexpr (std::is_same_v<M, Trajectory>) {
    add(m.points);
  } else {
    add(m.objects);
    for (const auto & obj : m.objects) {
      add(obj.classification);
      add(obj.shape.footprint.points);
      if constexpr (std::is_same_v<M, PredictedObjects>) {
        add(obj.kinematics.predicted_paths);
        for (const auto & p : obj.kinematics.predicted_paths) add(p.path);
      }
    }
  }
}

template<class M>
void check(rclcpp::Node & node, bool writer, int ack, const std::string & name, std::ofstream & log)
{
  const std::string topic = "/nested_" + name;
  constexpr int depth = 2;
#ifdef NATIVE
  auto pub = writer ? agnocast::create_publisher<M>(&node, topic, depth) : nullptr;
  auto sub = writer ? nullptr : agnocast::create_take_subscription<M>(&node, topic, depth);
#else
  auto pub = writer ? node.create_publisher<M>(topic, depth) : nullptr;
  auto sub = writer ? nullptr : node.create_subscription<M>(topic, depth, [](const M &) {});
  require(writer ? pub->can_loan_messages() : sub->can_loan_messages(), "loan unavailable");
#endif
  if (pub) {
    auto deadline = std::chrono::steady_clock::now() + 10s;
    while (!pub->get_subscription_count()) {
      require(std::chrono::steady_clock::now() < deadline, "no subscriber");
      std::this_thread::sleep_for(5ms);
    }
  }
  std::ifstream file("/out/data/" + name + ".bin", std::ios::binary);
  require(file.good(), "missing dataset");
  rclcpp::Serialization<M> codec;
  std::vector<uintptr_t> trace;
  size_t index = 0;
  while (file.peek() != EOF) {
    uint32_t size{};
    file.read(reinterpret_cast<char *>(&size), sizeof(size));
    require(size && size < 16000000, "record size");
    rclcpp::SerializedMessage serialized(size);
    auto & raw = serialized.get_rcl_serialized_message();
    file.read(reinterpret_cast<char *>(raw.buffer), size);
    require(file.good(), "incomplete data");
    raw.buffer_length = size;
    M expected;
    codec.deserialize_message(&serialized, &expected);
    addresses(expected, trace);  // reserve trace capacity outside the loan
    char token = 'a';
    if (writer) {
      auto loan = pub->borrow_loaned_message();
#ifdef NATIVE
      auto & msg = *loan;
#else
      auto & msg = loan.get();
#endif
      // Identical construction on both stacks. Source assignment is outside
      // the question of whether publish makes a second, avoidable copy.
      msg = expected;
      addresses(msg, trace);
      pub->publish(std::move(loan));
      require(::read(ack, &token, 1) == 1 && token == 'a', "subscriber stopped");
    } else {
      auto verify = [&](const M & msg) {
        require(msg == expected, "value mismatch");
        addresses(msg, trace);
      };
      auto deadline = std::chrono::steady_clock::now() + 10s;
      while (true) {
#ifdef NATIVE
        auto received = sub->take();
        if (received) {
          verify(*received);
          break;
        }
#else
        void * ptr = nullptr;
        rmw_message_info_t info{};
        auto * handle = sub->get_subscription_handle().get();
        auto rc = rcl_take_loaned_message(handle, &ptr, &info, nullptr);
        if (rc == RCL_RET_OK) {
          verify(*static_cast<const M *>(ptr));
          require(rcl_return_loaned_message_from_subscription(handle, ptr) == RCL_RET_OK, "return");
          break;
        }
        require(rc == RCL_RET_SUBSCRIPTION_TAKE_FAILED, "take failed");
#endif
        require(std::chrono::steady_clock::now() < deadline, "no sample");
        std::this_thread::sleep_for(100us);
      }
      require(::write(ack, &token, 1) == 1, "publisher stopped");
    }
    log << name << ' ' << index++;
    for (auto addr : trace) log << ' ' << addr;
    log << '\n';
  }
  log.flush();
  require(index && log.good(), "missing trace");
}

int main(int argc, char ** argv)
{
  const bool writer = std::string(argv[1]) == "writer";
  const int fd = std::stoi(argv[2]);
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node(writer ? "nested_source" : "nested_sink");
    std::ofstream log(std::string(argv[1]) + ".trace");
    check<DetectedObjects>(node, writer, fd, "detected", log);
    check<TrackedObjects>(node, writer, fd, "tracked", log);
    check<PredictedObjects>(node, writer, fd, "predicted", log);
    check<Trajectory>(node, writer, fd, "trajectory", log);
    check<Path>(node, writer, fd, "path", log);
  }
  rclcpp::shutdown();
}
