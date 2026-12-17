#include "endpoints.hpp"
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <atomic>
#include <fstream>
#include <future>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Message = std_msgs::msg::UInt64;
using Reader = rmw_agnocast::endpoints::Reader;

void check(bool ok, const char * reason)
{
  if (!ok) throw std::runtime_error(reason);
}

template<class F>
void until(F ready)
{
  const auto end = std::chrono::steady_clock::now() + 2s;
  while (!ready()) {
    check(std::chrono::steady_clock::now() < end, "timeout");
    std::this_thread::sleep_for(1ms);
  }
}

int main(int argc, char ** argv)
{
  if (argc != 3) return 2;
  rclcpp::init(argc, argv);
  const std::string overlay = argv[1], mode = argv[2];
  auto node = std::make_shared<rclcpp::Node>("retirement");
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  for (auto lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
      "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
    auto prefix = std::string(lib).find("rclcpp/") == 0 ? overlay : "candidate";
    auto path = "/work/" + prefix + "/install/" + lib;
    check(paths.find(path) != paths.npos, path.c_str());
  }
  rclcpp::executors::SingleThreadedExecutor exec;
  exec.add_node(node);
  auto pub = node->create_publisher<Message>("lifetime", 1);
  int stale = 0, admitted = 0, matched = 0;
  for (unsigned i = 1; i <= 30; ++i) {
    Message::ConstSharedPtr held;
    const Message * address = nullptr;
    auto sub = node->create_subscription<Message>("lifetime", 1,
      [&](Message::ConstSharedPtr msg) {
        check(msg.get() == address, "expected shared delivery");
        held = mode == "snapshot" ? std::make_shared<Message>(*msg) : msg;
      });
    std::weak_ptr<rcl_subscription_t> handle = sub->get_subscription_handle();
    std::weak_ptr<rclcpp::Subscription<Message>> wrapper = sub;
    auto marker = std::make_shared<int>(0);
    std::weak_ptr<int> token = marker;
    std::atomic<size_t> notifications{0};
    std::promise<void> entered, resume;
    auto gate = resume.get_future().share();
    sub->set_on_new_message_callback([&, marker](size_t n) {
      notifications += n;
      if (mode == "overlap" && notifications == 2) {
        entered.set_value();
        gate.wait();
      }
    });
    marker.reset();
    auto loan = pub->borrow_loaned_message();
    address = &loan.get();
    loan.get().data = i;
    pub->publish(std::move(loan));
    until([&] { exec.spin_once(5ms); return held && notifications == 1; });
    check(!token.expired(), "missing callback capture");
    if (mode == "explicit") sub->clear_on_new_message_callback();
    if (mode == "overlap") {
      check(overlay == "retire", "overlap requires the cleanup patch");
      pub->publish(Message{});
      check(entered.get_future().wait_for(2s) == std::future_status::ready, "no active callback");
      auto destroy = std::async(std::launch::async, [owner = std::move(sub)]() mutable {
        owner.reset();
      });
      until([&] { return wrapper.expired(); });
      auto status = destroy.wait_for(2ms);
      resume.set_value();
      destroy.get();
      check(status == std::future_status::timeout, "destructor did not wait for notification");
    } else {
      sub.reset();
    }
    check(wrapper.expired() && token.expired(), "wrapper or callback still owned");
    matched += pub->get_subscription_count();
    if (auto retained = handle.lock()) {
      check(mode != "snapshot", "snapshot kept handle");
      auto raw = rcl_subscription_get_rmw_handle(retained.get());
      auto & reader = *static_cast<Reader *>(raw->data);
      bool registered;
      {
        std::lock_guard lock(reader.callback_mutex);
        registered = reader.callback || reader.callback_data;
      }
      // Never publish to a stale callback. Clear it while traffic is stopped.
      if (registered) {
        ++stale;
        check(rcl_subscription_set_on_new_message_callback(retained.get(), nullptr, nullptr)
          == RCL_RET_OK, "cleanup failed");
      }
      Message next;
      next.data = i + 1;
      pub->publish(next);
      until([&] {
        std::lock_guard lock(reader.context->mutex);
        return reader.sequence == (mode == "overlap" ? 3u : 2u) && reader.pending.size() == 1;
      });
      ++admitted;
    } else {
      check(mode == "snapshot", "loan lost handle");
    }
    check(held->data == i && notifications == (mode == "overlap" ? 2u : 1u), "sample or notification changed");
    std::thread releaser([sample = std::move(held)]() mutable { sample.reset(); });
    for (int j = 0; j < 32; ++j) pub->publish(Message{});
    releaser.join();
    check(handle.expired() && !pub->get_subscription_count(), "endpoint survived release");
  }
  std::cout << overlay << " " << mode << " trials=30 stale=" << stale
            << " matched=" << matched << " admitted=" << admitted << std::endl;
  check(matched == (mode == "snapshot" ? 0 : 30) && matched == admitted, "match mismatch");
  rclcpp::shutdown();
  if (overlay == "candidate" && mode == "automatic") check(stale == 30, "partial reproduction");
  return stale ? 3 : 0;
}
