// Exercise the real wait-set implementation without interposing the native
// shared-memory allocator on the sanitizer runtime. Reader state is synthetic.
#include "graph.hpp"
#include <array>
#include <atomic>
#include <chrono>
#include <iostream>
#include <random>
#include <thread>

using namespace std::chrono_literals;

namespace standalone {
Context::~Context() = default;
bool ready(void * reader) { return *static_cast<bool *>(reader); }
void append_routes(void *, std::vector<pollfd> &) {}
void acquire_routes(void *, const pollfd *, size_t) { std::abort(); }
bool rpc_ready(void *) { std::abort(); }
bool event_ready(const void *) { std::abort(); }
}

void check(bool ok, const char * why)
{
  if (!ok) {
    std::cerr << why << std::endl;
    std::abort();
  }
}

#ifdef INJECT
// Only the publishing thread fails allocations during collection.
thread_local bool reject = false;
thread_local int failures = 0;
extern "C" void * __real__Znwm(size_t);
extern "C" void * __wrap__Znwm(size_t size)
{
  if (!reject) return __real__Znwm(size);
  ++failures;
  throw std::bad_alloc();
}
#endif

struct Fixture
{
  standalone::Context state;
  rmw_context_t ctx{};
  std::array<bool, 9> readers{};
  Fixture()
  {
    ctx.implementation_identifier = standalone::id;
    ctx.impl = reinterpret_cast<rmw_context_impl_t *>(&state);
  }

  void registered(int expected)
  {
    auto limit = std::chrono::steady_clock::now() + 3s;
    for (;;) {
      {
        std::lock_guard lock(state.mutex);
        int count = 0;
        for (auto w = state.blocked; w; w = w->next) ++count;
        if (count == expected) return;
      }
      check(std::chrono::steady_clock::now() < limit, "registration timeout");
      std::this_thread::yield();
    }
  }

  void delivery(bool shutdown)
  {
    std::vector<std::thread> workers;
    for (int i = 1; i <= 8; ++i) {
      workers.emplace_back([&, i] {
        auto set = rmw_create_wait_set(&ctx, 2);
        void * data[] = {&readers[0], &readers[i]};
        rmw_subscriptions_t subs{2, data};
        check(rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, nullptr) == RMW_RET_OK,
              "delivery wait");
        check(data[0] == (shutdown ? nullptr : &readers[0]) && !data[1], "delivery mask");
        check(rmw_destroy_wait_set(set) == RMW_RET_OK, "delivery cleanup");
      });
    }
    registered(8);
    if (shutdown) {
      check(rmw_shutdown(&ctx) == RMW_RET_OK, "shutdown");
    } else {
      standalone::WakeBatch batch;
      {
        std::lock_guard lock(state.mutex);
        readers[0] = true;
#ifdef INJECT
        reject = true;
#endif
        state.collect_locked(batch, &readers[0]);
#ifdef INJECT
        reject = false;
        check(failures == 7, "expected seven failed appends");
#endif
      }
      batch.signal();
    }
    for (auto & worker : workers) worker.join();
    registered(0);
    readers[0] = false;
  }

  void churn(unsigned seed)
  {
    std::atomic<int> running{8}, writes{}, ready_count{}, timeouts{};
    std::vector<std::thread> threads;
    for (int i = 0; i < 8; ++i) {
      threads.emplace_back([&, i] {
        std::mt19937 random(seed + i);
        for (int n = 0; n < 1000; ++n) {
          auto set = rmw_create_wait_set(&ctx, 2);
          auto index = random() % 8;
          void * data[] = {&readers[index], &readers[8]};
          rmw_subscriptions_t subs{2, data};
          rmw_time_t timeout{0, (random() % 5) * 50000};
          auto rc = rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &timeout);
          check(!data[1], "idle reader");
          if (rc == RMW_RET_OK) {
            check(data[0] == &readers[index], "readiness mask");
            ++ready_count;
          } else {
            check(rc == RMW_RET_TIMEOUT && !data[0], "timeout mask");
            ++timeouts;
          }
          check(rmw_destroy_wait_set(set) == RMW_RET_OK, "churn cleanup");
        }
        --running;
      });
    }
    for (int i = 0; i < 3; ++i) {
      threads.emplace_back([&, i] {
        std::mt19937 random(seed + 8 + i);
        while (running) {
          auto index = random() % 8;
          standalone::WakeBatch batch;
          {
            std::lock_guard lock(state.mutex);
            readers[index] = !readers[index];
            if (readers[index]) state.collect_locked(batch, &readers[index]);
          }
          if (random() % 2) std::this_thread::yield();
          batch.signal();
          ++writes;
          std::this_thread::sleep_for(10us);
        }
      });
    }
    for (auto & thread : threads) thread.join();
    registered(0);
    check(writes && ready_count && timeouts && ready_count + timeouts == 8000, "coverage");
    std::cout << "seed=" << seed << " writes=" << writes << " ready=" << ready_count
              << " timeouts=" << timeouts << std::endl;
    readers.fill(false);
  }
};

int main()
{
  Fixture f;
  f.delivery(false);
  for (unsigned seed : {41, 113, 709, 1031}) f.churn(seed);
  f.delivery(true);
#ifdef INJECT
  std::cout << "forced allocation failures=" << failures << std::endl;
#endif
}
