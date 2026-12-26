#include "rmw_agnocast.hpp"
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <filesystem>
#include <iostream>
#include <set>
#include <thread>

namespace
{
using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
using Msg = std_msgs::msg::Int32;
using Sub = const rmw_subscription_t *;

void require(bool ok, const char * description)
{
  if (ok) return;
  std::cerr << "Failed: " << description << " (" << rmw_get_error_string().str << ")" << std::endl;
  std::_Exit(1);
}

std::set<int> descriptors()
{
  std::set<int> result;
  for (const auto & file : std::filesystem::directory_iterator("/proc/self/fd")) {
    std::error_code ec;
    if (std::filesystem::read_symlink(file.path(), ec) == "anon_inode:[eventfd]")
      result.insert(std::stoi(file.path().filename()));
  }
  return result;
}

// Observe readiness without draining the descriptor owned by the wait set.
bool pending(int fd)
{
  pollfd item{fd, POLLIN, 0};
  int result;
  do {
    result = poll(&item, 1, 0);
  } while (result < 0 && errno == EINTR);
  require(result >= 0 && !(item.revents & ~POLLIN), "poll wait-set descriptor");
  return result == 1;
}

// Use the same registration barrier as context_check. A sleep here would
// sometimes trigger the guard before the competing wait has a descriptor.
void registered(rmw_context_t * ctx, size_t count)
{
  auto & state = *reinterpret_cast<rmw_agnocast::Context *>(ctx->impl);
  auto deadline = Clock::now() + 3s;
  for (;;) {
    {
      std::lock_guard lock(state.mutex);
      if (state.waits.registered() == count) return;
    }
    require(Clock::now() < deadline, "registered waiters");
    std::this_thread::yield();
  }
}

enum Ready : unsigned { none = 0, data = 1, triggered = 2, stopped = 4 };

struct Wait
{
  rmw_wait_set_t * set;
  rmw_guard_condition_t * guard;
  explicit Wait(rmw_context_t * ctx)
  : set(rmw_create_wait_set(ctx, 3)), guard(rmw_create_guard_condition(ctx))
  {
    require(set && guard, "create wait set and guard");
  }
  Wait(const Wait &) = delete;
  ~Wait()
  {
    require(rmw_destroy_wait_set(set) == RMW_RET_OK, "destroy wait set");
    require(rmw_destroy_guard_condition(guard) == RMW_RET_OK, "destroy guard");
  }
  void signal() const
  {
    require(rmw_trigger_guard_condition(guard) == RMW_RET_OK, "trigger guard");
  }

  // A second ordinary reader forces the condition-variable path. A single
  // reader with a positive timeout competes with its own independent worker.
  unsigned wait(Sub reader, std::chrono::nanoseconds duration = 3s, Sub idle = nullptr) const
  {
    void * entries[]{reader->data, idle ? idle->data : nullptr};
    rmw_subscriptions_t subs{idle ? 2u : 1u, entries};
    void * g = guard->data;
    rmw_guard_conditions_t guards{1, &g};
    auto ns = static_cast<uint64_t>(duration.count());
    rmw_time_t timeout{ns / 1000000000, ns % 1000000000};
    auto start = Clock::now();
    auto ret = rmw_wait(&subs, &guards, nullptr, nullptr, nullptr, set,
                        duration < 0ns ? nullptr : &timeout);
    require(!entries[1] && (!entries[0] || entries[0] == reader->data) &&
            (!g || g == guard->data), "filter inactive slots");
    if (ret == RMW_RET_TIMEOUT) {
      require(!entries[0] && !g, "timeout with live slots");
      require(duration >= 0ns && Clock::now() - start >= duration, "early timeout");
      return none;
    }
    require(ret == RMW_RET_OK, "wait result");
    if (!g && !entries[0]) return stopped;
    return (entries[0] ? data : none) | (g ? triggered : none);
  }
};

void take(Sub reader, int value)
{
  Msg msg;
  bool taken = false;
  require(rmw_take(reader, &msg, &taken, nullptr) == RMW_RET_OK && taken &&
          msg.data == value, "ordered take");
}

void empty(Sub reader)
{
  Msg msg;
  bool taken = true;
  require(rmw_take(reader, &msg, &taken, nullptr) == RMW_RET_OK && !taken, "duplicate take");
}

void exercise(bool candidate)
{
  auto node = std::make_shared<rclcpp::Node>("notification_probe");
  auto context = node->get_node_base_interface()->get_context()->get_rcl_context();
  auto ctx = rcl_context_get_rmw_context(context.get());
  auto first = node->create_subscription<Msg>("first", 128, [](const Msg &) {});
  auto second = node->create_subscription<Msg>("second", 128, [](const Msg &) {});
  auto pub = node->create_publisher<Msg>("first", 128);
  auto other = node->create_publisher<Msg>("second", 128);
  Sub a = rcl_subscription_get_rmw_handle(first->get_subscription_handle().get());
  Sub b = rcl_subscription_get_rmw_handle(second->get_subscription_handle().get());
  auto publish = [](const auto & writer, int n) {
    Msg sample;
    sample.data = n;
    writer->publish(sample);
  };
  Wait left(ctx), right(ctx);
  const auto initial = descriptors();
  require(left.wait(a, 2ms) == none, "warmup timeout");
  auto added = descriptors();
  for (int fd : initial) added.erase(fd);
  require(added.size() == 1, "ordinary competing reader has one wait descriptor");
  const int fd = *added.begin();
  int tokens = 0;
  for (int i = 0; i < 64; ++i) {
    std::thread signal([&] { registered(ctx, 1); left.signal(); });
    require(left.wait(a) == triggered, "lone guard");
    signal.join();
    const bool unread = pending(fd);
    tokens += unread;
    require(left.wait(a, 0ns) == none, "stale token seen by immediate wait");
    require(left.wait(a, 100us, b) == none, "stale token after adding a reader");
    require(pending(fd) == unread, "nonpolling paths changed the descriptor");
    require(left.wait(b, 300us) == none, "stale token after replacing a reader");
    require(!pending(fd), "stale token survived blocking reuse");
    auto target = i % 2 ? a : b;
    publish(i % 2 ? pub : other, i);
    require(left.wait(target) == data, "data after reconfiguration");
    take(target, i);
    empty(target);
  }
  std::cout << "guard tokens left readable " << tokens << "/64" << std::endl;
  require(candidate ? tokens > 0 : tokens == 0, "expected notification policy observed");

  // A guard for another wait set wakes the same context, but is never
  // sufficient to satisfy this wait. The original timeout must still apply.
  for (int i = 0; i < 32; ++i) {
    std::atomic<bool> done{false};
    std::thread noise([&] {
      do {
        right.signal();
        std::this_thread::sleep_for(50us);
      } while (!done);
    });
    auto start = Clock::now();
    require(left.wait(a, 2ms) == none, "unrelated guard caused readiness");
    done = true;
    noise.join();
    require(Clock::now() - start < 1s, "unrelated notifications extended timeout");
    auto seen = right.wait(b, 0ns);
    require(seen == triggered, "unrelated guard filtering");
  }

  // Two independent wait sets must observe the same queued item. Neither
  // waiter may consume it. Then race the consumers and require one take.
  for (int i = 0; i < 128; ++i) {
    unsigned l = none, r = none;
    std::thread one([&] { l = left.wait(a); });
    std::thread two([&] { r = right.wait(a); });
    registered(ctx, 2);
    publish(pub, i);
    one.join();
    two.join();
    require(l == data && r == data, "both competing wait sets see the sample");
    std::atomic<int> wins{0};
    auto consume = [&] {
      Msg value;
      bool taken = false;
      require(rmw_take(a, &value, &taken, nullptr) == RMW_RET_OK, "concurrent take");
      if (taken) {
        require(value.data == i, "concurrent value");
        ++wins;
      }
    };
    std::thread competitor(consume);
    consume();
    competitor.join();
    require(wins == 1, "exactly one concurrent take");
    require(left.wait(a, 0ns) == none && right.wait(a, 0ns) == none, "stale competing take");
  }
  std::cout << "competing waiters and racing takes 128/128" << std::endl;

  // Now consume immediately. The loser may still be asleep, may see
  // an obsolete wake, or may find an empty queue at take. Its next wait
  // must still receive the second publication without a third wake.
  std::atomic<int> stale_takes{0};
  for (int i = 0; i < 128; ++i) {
    std::atomic<bool> consumed{false};
    auto consume = [&](Wait & waiter) {
      for (;;) {
        require(waiter.wait(a) == data, "contended reader did not resume");
        Msg value;
        bool taken = false;
        require(rmw_take(a, &value, &taken, nullptr) == RMW_RET_OK, "contended take");
        if (taken) {
          if (value.data == 2 * i) consumed = true;
          return value.data;
        }
        ++stale_takes;
      }
    };
    int x = -1, y = -1;
    std::thread one([&] { x = consume(left); });
    std::thread two([&] { y = consume(right); });
    registered(ctx, 2);
    publish(pub, 2 * i);
    auto end = Clock::now() + 3s;
    while (!consumed) {
      require(Clock::now() < end, "first contended take");
      std::this_thread::yield();
    }
    if (i % 2) registered(ctx, 1);
    publish(pub, 2 * i + 1);
    one.join();
    two.join();
    require(std::min(x, y) == 2 * i && std::max(x, y) == 2 * i + 1, "contended sequence");
    empty(a);
  }
  std::cout << "contended pairs 128, stale takes retried " << stale_takes << std::endl;

  // Alternate timer-first and data-first races. Data arriving after a
  // timeout belongs to the next call, including when it wins the recheck.
  int timeouts = 0;
  for (int i = 0; i < 256; ++i) {
    std::thread sender([&] {
      if (i % 4) std::this_thread::sleep_for(100us * (i % 4));
      publish(pub, i);
    });
    auto result = left.wait(a, 200us);
    sender.join();
    if (result == none) {
      ++timeouts;
      result = left.wait(a);
    }
    require(result == data, "recover sample on timeout boundary");
    take(a, i);
    empty(a);
  }
  std::cout << "deadline races 256, timeout first " << timeouts << std::endl;

  for (int burst = 0; burst < 64; ++burst) {
    std::thread sender([&] {
      registered(ctx, 1);
      for (int i = 0; i < 64; ++i) {
        publish(pub, burst * 64 + i);
        if (i == 32) left.signal();
      }
    });
    int n = 0, guards = 0;
    while (n < 64 || !guards) {
      auto result = left.wait(a);
      require(result == data || result == triggered || result == (triggered | data), "burst wait");
      if (result & triggered) ++guards;
      if (result & data) take(a, burst * 64 + n++);
    }
    sender.join();
    require(n == 64 && guards == 1 && left.wait(a, 0ns) == none, "burst and guard accounting");
    empty(a);
  }
  std::cout << "burst samples 4096, guard events 64" << std::endl;

  const auto before = descriptors();
  for (int i = 0; i < 64; ++i) {
    Wait temporary(ctx);
    std::thread signal([&] { registered(ctx, 1); temporary.signal(); });
    require(temporary.wait(b) == triggered, "retire with unread token");
    signal.join();
  }
  require(descriptors() == before, "wait descriptor leak");
  std::thread one([&] { require(left.wait(a, -1ns) == stopped, "shutdown A"); });
  std::thread two([&] { require(right.wait(b, -1ns) == stopped, "shutdown B"); });
  registered(ctx, 2);
  rclcpp::shutdown();
  one.join();
  two.join();
  registered(ctx, 0);
  std::cout << "shutdown of two unbounded waits passed" << std::endl;
}
}  // namespace

int main(int argc, char ** argv)
{
  require(argc == 2, "expected base or wake");
  rclcpp::init(argc, argv);
  require(std::string(rmw_get_implementation_identifier()) == "rmw_agnocast", "wrong RMW");
  exercise(std::string(argv[1]) == "wake");
  std::cout << "NOTIFICATION_PASS" << std::endl;
}
