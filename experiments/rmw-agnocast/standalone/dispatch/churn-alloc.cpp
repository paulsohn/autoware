// Count ordinary C++ allocations in a separate diagnostic binary. Excludes
// direct malloc, custom pools and over-aligned new. Never log while allocating.
#include <atomic>
#include <cstdint>
#include <cstdlib>
#include <new>

namespace {
std::atomic<uint64_t> calls{}, bytes{};
thread_local uint64_t local_calls{};
}

extern "C" void allocation_snapshot(uint64_t * process, uint64_t * worker, uint64_t * requested)
{
  *process = calls.load(std::memory_order_relaxed);
  *worker = local_calls;
  *requested = bytes.load(std::memory_order_relaxed);
}

void * operator new(std::size_t n)
{
  void * p = std::malloc(n ? n : 1);
  if (!p) throw std::bad_alloc();
  ++local_calls;
  calls.fetch_add(1, std::memory_order_relaxed);
  bytes.fetch_add(n, std::memory_order_relaxed);
  return p;
}
void * operator new[](std::size_t n) { return ::operator new(n); }
void operator delete(void * p) noexcept { std::free(p); }
void operator delete[](void * p) noexcept { std::free(p); }
void operator delete(void * p, std::size_t) noexcept { std::free(p); }
void operator delete[](void * p, std::size_t) noexcept { std::free(p); }
