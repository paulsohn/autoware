#include <agnocast/ipc_utils.hpp>
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/string.hpp>

#include <algorithm>
#include <array>
#include <barrier>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <optional>
#include <thread>
#include <utility>

using namespace std::chrono_literals;
using Message = std_msgs::msg::String;
using Publisher = rclcpp::Publisher<Message>;
using Subscription = rclcpp::Subscription<Message>;
using Loan = decltype(std::declval<Publisher &>().borrow_loaned_message());
extern "C" unsigned agnocast_get_borrowed_publisher_num();

static void require(bool condition, const char * reason)
{
  if (!condition) {
    std::fprintf(stderr, "FAILED: %s\n", reason);
    std::abort();
  }
}

static void routing(bool expected)
{
  require(bool(agnocast_get_borrowed_publisher_num()) == expected, "allocation counter");
  void * p = std::malloc(32768);
  require(p && agnocast::is_in_local_mempool(p, 32768) == expected, "actual allocation domain");
  std::free(p);
}

// Do not touch the large spans. Only TLSF metadata becomes resident.
// Use fixed bookkeeping so a full pool cannot cause the harness to allocate.
struct Pressure
{
  std::array<void *, 4096> blocks{};
  size_t count{}, charged{};
  void exhaust()
  {
    require(agnocast_get_borrowed_publisher_num(), "no active loan");
    // Preserve the actual allocator calls in optimized builds, including
    // the final null result that would otherwise have no escaping pointer.
    auto * volatile allocate = &std::malloc;
    size_t total = 0;
    for (size_t size = 64 * 1024 * 1024; size; size /= 2) {
      while (void * p = allocate(size)) {
        require(count < blocks.size(), "pressure limit");
        require(agnocast::is_in_local_mempool(p, size), "private allocation under pressure");
        blocks[count++] = p;
        total += size;
      }
    }
    require(total > 512 * 1024 * 1024, "insufficient sparse coverage");
    require(!allocate(1), "pool not exhausted");
    charged = total;
  }
  void release() {
    while (count) std::free(blocks[--count]);
  }
  ~Pressure() { release(); }
};

static void receive(Subscription & sub, const void * sent, char expected)
{
  auto * raw = rcl_subscription_get_rmw_handle(sub.get_subscription_handle().get());
  void * ptr = nullptr;
  bool taken = false;
  const auto until = std::chrono::steady_clock::now() + 5s;
  while (!taken) {
    require(rmw_take_loaned_message(raw, &ptr, &taken, nullptr) == RMW_RET_OK, "take");
    require(std::chrono::steady_clock::now() < until, "receive timeout");
    if (!taken) std::this_thread::sleep_for(100us);
  }
  const auto & str = static_cast<Message *>(ptr)->data;
  require(str.size() == 4096 && str.data() == sent, "recovery identity");
  for (char ch : str) require(ch == expected, "recovery contents");
  require(rmw_return_loaned_message_from_subscription(raw, ptr) == RMW_RET_OK, "return");
}

static void recovery(Publisher & pub, Subscription & sub, int iteration)
{
  routing(false);
  auto loan = pub.borrow_loaned_message();
  routing(true);
  const char ch = 'A' + iteration % 26;
  loan.get().data.assign(4096, ch);
  auto * data = loan.get().data.data();
  pub.publish(std::move(loan));
  routing(false);
  receive(sub, data, ch);
}

static void exhaust(Publisher & pub, Subscription & sub, const std::string & mode)
{
  // History rotates live allocations through different slots. Compare the
  // range over whole windows, after one warmup window, to catch drift.
  constexpr int window = 32;
  std::array<size_t, 4 * window> samples{};
  for (int i = 0; i < static_cast<int>(samples.size()); ++i) {
    std::string external(16384, 'z');
    std::optional<Loan> outer;
    if (mode == "nested") outer.emplace(pub.borrow_loaned_message());
    const bool fallback = mode == "fallback" || mode == "nested";
    Pressure full;
    if (mode == "handoff") {
      // Start the worker before borrowing so thread startup does not use the pool.
      std::optional<Loan> pending;
      std::barrier sync(2);
      std::thread worker([&] {
        sync.arrive_and_wait();
        routing(false);
        if (i % 2) pub.publish(std::move(*pending));
        pending.reset();
        routing(false);
      });
      pending.emplace(pub.borrow_loaned_message());
      pending->get().data.assign(4096, 'H');
      auto * data = pending->get().data.data();
      full.exhaust();
      sync.arrive_and_wait();
      worker.join();
      if (i % 2) receive(sub, data, 'H');
    } else if (mode == "unwind") {
      try {
        auto loan = pub.borrow_loaned_message();
        full.exhaust();
        loan.get().data.assign(4096, 'x');
        require(false, "allocation unexpectedly succeeded");
      } catch (const std::bad_alloc &) {
        require(!agnocast_get_borrowed_publisher_num(), "counter after exception");
      }
    } else if (mode == "direct") {
      auto loan = pub.borrow_loaned_message();
      loan.get().data.assign(4096, 'D');
      auto * data = loan.get().data.data();
      full.exhaust();
      pub.publish(std::move(loan));
      require(!agnocast_get_borrowed_publisher_num(), "counter after direct publish");
      receive(sub, data, 'D');
    } else {
      auto loan = pub.borrow_loaned_message();
      if (fallback) loan.get().data.swap(external);
      full.exhaust();
      bool failed = false;
      try {
        if (mode == "borrow") {
          auto another = pub.borrow_loaned_message();
        } else if (mode == "fill") {
          loan.get().data.assign(4096, 'x');
        } else if (fallback) {
          pub.publish(std::move(loan));
        } else if (mode == "cancel") {
          failed = true;  // Attempt destruction while the pool is still full.
        } else {
          require(false, "mode");
        }
      } catch (const std::bad_alloc &) {
        failed = true;
      } catch (const rclcpp::exceptions::RCLErrorBase &) {
        require(mode != "fill", "unexpected message growth exception");
        failed = true;
      }
      require(failed, "operation unexpectedly succeeded");
      require(bool(agnocast_get_borrowed_publisher_num()) == (!fallback || outer.has_value()),
              "incorrect counter after failure");
    }
    outer.reset();
    require(!agnocast_get_borrowed_publisher_num(), "counter after unwind");
    full.release();
    samples[i] = full.charged;
    recovery(pub, sub, i);
  }
  const auto range = [&](int offset) {
    auto first = samples.begin() + offset;
    auto bounds = std::minmax_element(first, first + window);
    return std::make_pair(*bounds.first, *bounds.second);
  };
  const auto expected = range(window);
  for (int offset : {window, 2 * window, 3 * window}) {
    const auto current = range(offset);
    std::fprintf(stderr, "window %d sparse requested bytes=%zu..%zu\n",
                 offset / window, current.first, current.second);
    require(current == expected, "sparse allocation capacity drifted");
  }
}

// Each of four origin threads has two simultaneous loans. A different
// thread resolves each one. Cross-thread completion must clear the origin.
static void overlap(Publisher & pub, Publisher & other)
{
  constexpr int n = 4;
  std::array<std::optional<Loan>, n> sends, cancels;
  std::barrier sync(n);
  std::array<std::thread, n> workers;
  for (int k = 0; k < n; ++k) {
    workers[k] = std::thread([&, k] {
      for (int i = 0; i < 512; ++i) {
        routing(false);
        sends[k].emplace(pub.borrow_loaned_message());
        cancels[k].emplace(other.borrow_loaned_message());
        sends[k]->get().data.assign(8192, 'A' + k);
        cancels[k]->get().data.assign(4096, 'a' + k);
        sync.arrive_and_wait();
        const int neighbor = (k + 1) % n;
        if (i % 2) cancels[neighbor].reset();
        else pub.publish(std::move(*sends[neighbor]));
        sync.arrive_and_wait();
        routing(true);
        sync.arrive_and_wait();
        if (i % 2) pub.publish(std::move(*sends[neighbor]));
        else cancels[neighbor].reset();
        sends[neighbor].reset();
        sync.arrive_and_wait();
        routing(false);
        sync.arrive_and_wait();
      }
    });
  }
  for (auto & worker : workers) worker.join();
  routing(false);
}

int main(int argc, char ** argv)
{
  if (argc != 2) return 2;
  rclcpp::init(argc, argv);
  {
    const std::string mode = argv[1];
    auto options = rclcpp::NodeOptions().enable_rosout(false).start_parameter_services(false)
      .start_parameter_event_publisher(false).use_clock_thread(false);
    rclcpp::Node node("route_stress", options);
    auto pub = node.create_publisher<Message>("/route_stress", 4);
    auto sub = node.create_subscription<Message>("/route_stress", 4, [](const Message &) {});
    require(pub->can_loan_messages(), "publisher loans disabled");
    recovery(*pub, *sub, 0);
    if (mode == "overlap") {
      auto second = node.create_publisher<Message>("/cancel", 1);
      auto concurrent = node.create_publisher<Message>("/concurrent", 1);
      overlap(*concurrent, *second);
      recovery(*pub, *sub, 1);
    } else {
      exhaust(*pub, *sub, mode);
    }
    std::printf("PASS %s\n", mode.c_str());
  }
  rclcpp::shutdown();
}
