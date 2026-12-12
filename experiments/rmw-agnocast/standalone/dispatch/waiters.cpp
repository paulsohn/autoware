// Exercise distinct subscriptions and wait sets sharing one context. The test
// executable interposes libc calls only on its two rmw_wait threads.
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>
#include <dlfcn.h>
#include <poll.h>
#include <sys/eventfd.h>

#include <array>
#include <atomic>
#include <chrono>
#include <cstdlib>
#include <iostream>
#include <string_view>
#include <thread>

namespace {
using namespace std::chrono_literals;
using Msg = std_msgs::msg::Int32;
thread_local int worker = -1;
std::atomic<int> signal_fd[2] = {-1, -1};
std::atomic<int> self_writes{}, peer_writes{};

void require(bool ok, const char *what)
{
  if (!ok) throw std::runtime_error(what);
}
}

// The direct poll set appends its context eventfd after the subscription routes.
extern "C" int ppoll(pollfd *fds, nfds_t count, const timespec *ts, const sigset_t *mask)
{
  static auto real = reinterpret_cast<decltype(&ppoll)>(dlsym(RTLD_NEXT, "ppoll"));
  if (worker >= 0 && count > 1) signal_fd[worker] = fds[count - 1].fd;
  return real(fds, count, ts, mask);
}

extern "C" int eventfd_write(int fd, eventfd_t value)
{
  static auto real = reinterpret_cast<decltype(&eventfd_write)>(dlsym(RTLD_NEXT, "eventfd_write"));
  int result = real(fd, value);
  if (worker >= 0 && result == 0) {
    if (fd == signal_fd[worker]) ++self_writes;
    if (fd == signal_fd[1 - worker]) ++peer_writes;
  }
  return result;
}

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("two_direct_waiters");
  auto context = node->get_node_base_interface()->get_context()->get_rcl_context();
  auto ctx = rcl_context_get_rmw_context(context.get());
  const char *topic = std::getenv("AGNOCAST_RMW_POLL_TOPIC");
  auto pub = node->create_publisher<Msg>(topic, 8);
  std::array<rclcpp::Subscription<Msg>::SharedPtr, 2> subs;
  rmw_subscription_t *raw[2];
  rmw_wait_set_t *sets[2];
  for (int i = 0; i < 2; ++i) {
    subs[i] = node->create_subscription<Msg>(topic, 8, [](const Msg &) {});
    raw[i] = rcl_subscription_get_rmw_handle(subs[i]->get_subscription_handle().get());
    sets[i] = rmw_create_wait_set(ctx, 1);
    require(raw[i] && sets[i], "missing wait entity");
  }
  constexpr int frames = 32;
  for (int seq = 0; seq <= frames; ++seq) {
    signal_fd[0] = signal_fd[1] = -1;
    std::thread workers[2];
    for (int i = 0; i < 2; ++i) {
      workers[i] = std::thread([&, i] {
        void *data = raw[i]->data;
        rmw_subscriptions_t list{1, &data};
        worker = i;
        auto result = rmw_wait(&list, nullptr, nullptr, nullptr, nullptr, sets[i], nullptr);
        worker = -1;
        require(result == RMW_RET_OK, "wait failed");
        require(data == (seq < frames ? raw[i]->data : nullptr), "wrong readiness");
      });
    }
    auto limit = std::chrono::steady_clock::now() + 2s;
    while (signal_fd[0] < 0 || signal_fd[1] < 0) {
      require(std::chrono::steady_clock::now() < limit, "waiter did not enter ppoll");
      std::this_thread::sleep_for(100us);
    }
    require(signal_fd[0] != signal_fd[1], "shared descriptor");
    if (seq == frames) {
      rclcpp::shutdown();
    } else {
      Msg sample;
      sample.data = seq;
      pub->publish(sample);
    }
    for (auto &thread : workers) thread.join();
    if (seq == frames) break;
    for (auto sub : raw) {
      Msg sample;
      bool taken = false;
      require(rmw_take(sub, &sample, &taken, nullptr) == RMW_RET_OK &&
              taken && sample.data == seq, "missing or reordered sample");
      require(rmw_take(sub, &sample, &taken, nullptr) == RMW_RET_OK && !taken, "duplicate sample");
    }
  }
  std::cout << "deliveries=" << frames * 2 << " self=" << self_writes
            << " peer=" << peer_writes << " shutdown=2" << std::endl;
  bool skip = std::string_view(std::getenv("EXPECT_SKIP")) == "1";
  require(self_writes == (skip ? 0 : 2 * frames), "self notification count");
  // With transient descriptors the first waiter may detach before the second signals.
  bool reuse = std::string_view(std::getenv("AGNOCAST_RMW_REUSE_WAIT_FD")) != "0";
  require(peer_writes >= (reuse ? 2 : 1) * frames, "missing peer notification");
  for (auto set : sets) require(rmw_destroy_wait_set(set) == RMW_RET_OK, "destroy failed");
}
