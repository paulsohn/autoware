#include "pool.hpp"
#include <autoware_perception_msgs/msg/detected_objects.hpp>
#include <nav_msgs/msg/path.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sched.h>
#include <unistd.h>

using Objects = autoware_perception_msgs::msg::DetectedObjects;
using Path = nav_msgs::msg::Path;
using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;

uint64_t cpu_ns()
{
  timespec t{};
  require(!clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t), "thread time");
  return t.tv_sec * 1000000000ULL + t.tv_nsec;
}

template<class M> auto & leaf(M & msg, size_t i)
{
  if constexpr (requires { msg.poses; }) return msg.poses[i].header.frame_id;
  else return msg.objects[i].shape.footprint.points;
}

template<class M>
void fill(M & msg, int serial, bool empty, size_t length, bool short_text)
{
  msg.header.stamp.sec = serial;
  msg.header.frame_id.assign(short_text ? 3 : 48, 'x');
  if constexpr (std::is_same_v<M, Path>) {
    msg.poses.resize(length);
    for (auto & p : msg.poses) p.header.frame_id.assign(short_text ? 3 : 48, 'f');
    if (empty) msg.poses.back().header.frame_id.clear();
  } else {
    msg.objects.resize(100);
    for (auto & o : msg.objects) {
      o.classification.resize(2);
      if (!empty || &o != &msg.objects.back()) {
        o.shape.footprint.points.resize(4);
        o.shape.footprint.points.front().x = serial;
      }
    }
  }
}

template<class M>
void measure(rclcpp::Node & node, bool writer, int fd, const std::string & name, std::ostream & log, size_t length = 512)
{
  const auto topic = "/storage_cost_" + name;
  auto pub = writer ? node.create_publisher<M>(topic, 2) : nullptr;
  auto sub = writer ? nullptr : node.create_subscription<M>(topic, 2, [](const M &) {});
  require(writer ? pub->can_loan_messages() : sub->can_loan_messages(), "loan unavailable");
  auto deadline = Clock::now() + 10s;
  while (writer && !pub->get_subscription_count()) {
    require(Clock::now() < deadline, "match");
    std::this_thread::sleep_for(5ms);
  }
  Pool pool{};
  auto shared = [&](const auto & v) {
    if (!v.capacity()) return true;
    auto addr = reinterpret_cast<uintptr_t>(v.data());
    return addr >= pool.start && addr < pool.end &&
           v.capacity() <= (pool.end - addr) / sizeof(typename std::decay_t<decltype(v)>::value_type);
  };
#ifdef DENSE_CHECK
  constexpr std::array cases = {"all_private", "short", "last_shared", "shared_header"};
#else
  constexpr std::array cases = {"direct", "empty", "one_private", "private_parent", "all_private"};
#endif
  constexpr int n = cases.size();
  for (int i = 0; i < 100 + 200 * n; ++i) {
    int mode = (i / n) % 2 ? n - 1 - i % n : i % n;
    char ack = 'a';
    M expected;
#ifdef DENSE_CHECK
    fill(expected, i, false, length, mode == 1);
#else
    fill(expected, i, mode == 1, length, false);
#endif
    auto record = [&](const M & msg) {
      log << name << ' ' << i << ' ' << cases[mode] << ' ' << &msg << ' '
          << outer(msg).data() << ' ' << static_cast<const void *>(leaf(msg, 0).data()) << ' '
          << static_cast<const void *>(leaf(msg, outer(msg).size() - 1).data()) << ' ';
    };
    if (writer) {
#ifdef DENSE_CHECK
      auto loan = pub->borrow_loaned_message();
      auto & msg = loan.get();
      if (!pool.start) pool = Pool::locate(&msg, true);
      msg = std::move(expected);
      if (mode == 2) {
        auto & last = leaf(msg, length - 1);
        std::string replacement(last);
        last.swap(replacement);
      }
      if (mode == 3) {
        std::string replacement(msg.header.frame_id);
        msg.header.frame_id.swap(replacement);
      }
      require(!shared(outer(msg)) && !shared(leaf(msg, 0)) &&
              shared(leaf(msg, length - 1)) == (mode == 2) &&
              shared(msg.header.frame_id) == (mode == 3 || mode == 1), "input provenance");
#else
      // Allocate the outer vector privately, then grow within its capacity
      // during the loan so every non-inline child can be shared.
      M before;
      if (mode == 3) outer(before).reserve(outer(expected).size());
      auto loan = pub->borrow_loaned_message();
      auto & msg = loan.get();
      if (!pool.start) pool = Pool::locate(&msg, true);
      if (mode == 3) outer(msg) = std::move(outer(before));
      if (mode == 4) msg = std::move(expected);
      else fill(msg, i, mode == 1, length, false);
      const auto last = outer(msg).size() - 1;
      if (mode == 2) leaf(msg, last) = std::move(leaf(expected, last));
      require(shared(outer(msg)) == (mode < 3) && shared(leaf(msg, 0)) == (mode != 4) &&
              shared(leaf(msg, last)) == (mode != 2 && mode != 4), "input provenance");
#endif
      // Record addresses before the application relinquishes ownership.
      record(msg);
      const auto cpu = cpu_ns();
      const auto start = Clock::now();
      pub->publish(std::move(loan));
      const auto wall = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start);
      const auto elapsed = cpu_ns() - cpu;
      log << wall.count() << ' ' << elapsed << '\n';
      require(read(fd, &ack, 1) == 1, "reader stopped");
    } else {
      void * p = nullptr;
      rmw_message_info_t info{};
      auto handle = sub->get_subscription_handle();
      deadline = Clock::now() + 10s;
      for (;;) {
        const auto rc = rcl_take_loaned_message(handle.get(), &p, &info, nullptr);
        if (rc == RCL_RET_OK) break;
        require(rc == RCL_RET_SUBSCRIPTION_TAKE_FAILED && Clock::now() < deadline, "take");
        std::this_thread::sleep_for(25us);
      }
      if (!pool.start) pool = Pool::locate(p, false);
      const auto & msg = *static_cast<const M *>(p);
      require(shared(msg.header.frame_id) && shared(outer(msg)), "private parent");
      for (size_t j = 0; j < outer(msg).size(); ++j) {
        require(shared(leaf(msg, j)), "private child");
        if constexpr (std::is_same_v<M, Objects>)
          require(shared(msg.objects[j].classification), "private classification");
      }
      require(msg == expected, "incorrect received value");
      record(msg);
      log << '\n';
      require(rcl_return_loaned_message_from_subscription(handle.get(), p) == RCL_RET_OK, "return");
      require(write(fd, &ack, 1) == 1, "publisher stopped");
    }
  }
}

int main(int argc, char ** argv)
{
  const bool writer = std::string(argv[1]) == "writer";
  cpu_set_t mask;
  CPU_ZERO(&mask);
  CPU_SET(writer ? 4 : 6, &mask);
  require(!sched_setaffinity(0, sizeof(mask), &mask), "affinity");
  const int fd = std::stoi(argv[2]);
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node(writer ? "cost_source" : "cost_sink");
    std::ofstream log(std::string(argv[1]) + ".trace");
#ifdef DENSE_CHECK
    for (size_t n : {10, 128, 512})
      measure<Path>(node, writer, fd, "path" + std::to_string(n), log, n);
#else
    measure<Objects>(node, writer, fd, "detected", log);
    measure<Path>(node, writer, fd, "path", log);
#endif
    log.flush();
    require(log.good(), "missing trace");
  }
  rclcpp::shutdown();
}
