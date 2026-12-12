// Diagnostic only. Observe ordinary C++ new calls, leaving malloc routing to heaphook.
// Keep the counters allocation-free and exclude this run from latency comparisons.
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <initializer_list>
#include <new>

extern "C" uint32_t agnocast_get_borrowed_publisher_num();

namespace {
struct Bucket {
  std::atomic<uint64_t> calls{}, bytes{}, elapsed_ns{};
  std::atomic<uintptr_t> low{UINTPTR_MAX}, high{};
};
Bucket counts[2][2];

uint64_t now()
{
  timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return uint64_t(ts.tv_sec) * 1000000000 + ts.tv_nsec;
}

__attribute__((destructor)) void report()
{
  for (int loan : {0, 1}) {
    for (int large : {0, 1}) {
      auto & c = counts[loan][large];
      std::fprintf(stderr, "allocations loan=%d large=%d calls=%lu bytes=%lu ns=%lu range=%lx-%lx\n",
                   loan, large, c.calls.load(), c.bytes.load(), c.elapsed_ns.load(),
                   c.low.load(), c.high.load());
    }
  }
}
}  // namespace

void * operator new(std::size_t size)
{
  const bool loan = agnocast_get_borrowed_publisher_num() != 0;
  const bool large = size >= 65536;
  const auto start = large ? now() : 0;
  void * ptr = std::malloc(size ? size : 1);
  if (!ptr) throw std::bad_alloc();
  auto & c = counts[loan][large];
  if (large) c.elapsed_ns.fetch_add(now() - start, std::memory_order_relaxed);
  c.calls.fetch_add(1, std::memory_order_relaxed);
  c.bytes.fetch_add(size, std::memory_order_relaxed);
  if (loan) {
    auto begin = reinterpret_cast<uintptr_t>(ptr);
    auto end = begin + size;
    auto low = c.low.load();
    while (begin < low && !c.low.compare_exchange_weak(low, begin)) {}
    auto high = c.high.load();
    while (end > high && !c.high.compare_exchange_weak(high, end)) {}
  }
  return ptr;
}

void * operator new[](std::size_t n) { return ::operator new(n); }
void operator delete(void * p) noexcept { std::free(p); }
void operator delete[](void * p) noexcept { std::free(p); }
void operator delete(void * p, std::size_t) noexcept { std::free(p); }
void operator delete[](void * p, std::size_t) noexcept { std::free(p); }
