#include "exchange.hpp"
#include <sys/mman.h>
#include <atomic>
#include <fcntl.h>

constexpr size_t capacity = 4194304;
struct Slot {
  std::atomic<unsigned> refs{0};
  uint64_t generation{};
  alignas(64) uint8_t payload[capacity];
};
static_assert(std::atomic<unsigned>::is_always_lock_free);
struct Pool {
  Slot slots[3];
  Slot *reserve(unsigned &index, unsigned fanout) {
    for (unsigned j = 0; j < 3; j++) {
      unsigned free = 0;
      auto &slot = slots[j];
      if (slot.refs.compare_exchange_strong(free, fanout)) {
        index = j;
        ++slot.generation;
        return &slot;
      }
    }
    return nullptr;
  }
  Sample read(const Packet &p) {
    require(p.index < 3 && p.size <= capacity, "descriptor");
    auto &slot = slots[p.index];
    require(slot.refs.load() && slot.generation == p.generation, "generation");
    // Each queued reader owns one counted reference before its descriptor is visible.
    return {{slot.payload, p.size}, std::shared_ptr<const void>(&slot, [](const void *p) {
              auto *s = static_cast<Slot *>(const_cast<void *>(p));
              require(s->refs.fetch_sub(1) > 0, "underflow");
            })};
  }
};
#include "fallback.hpp"
Pool *pool;
struct Provider {
  struct Writer {
    void put(Packet &p) {
      Slot *slot = pool->reserve(p.index, 1);
      require(slot, "exhausted");
      p.generation = slot->generation;
      fill(slot->payload, p);
    }
  };
  struct Reader {
    Sample get(const Packet &p) { return pool->read(p); }
  };
};
// Two independent readers consume descriptors after publication. Neither
// uses a shared_ptr across processes. Only the slot count crosses processes.
void fanout() {
  int fds[2][2];
  pid_t children[2]{};
  for (int i : {0, 1}) {
    require(!socketpair(AF_UNIX, SOCK_SEQPACKET, 0, fds[i]), "control");
    children[i] = fork();
    require(children[i] >= 0, "fork reader");
    if (!children[i]) {
      alarm(10);
      Channel ch{fds[i][1]};
      auto p = ch.take<Packet>();
      if (i)
        require(ch.take<int>() == 1, "slow gate");
      {
        auto msg = pool->read(p);
        verify(msg.bytes, 42);
      }
      _exit(0);
    }
  }
  Packet p{42, 65536};
  Slot *a = pool->reserve(p.index, 2);
  p.generation = a->generation;
  fill(a->payload, p);
  for (auto &f : fds)
    Channel{f[0]}.post(p);
  int status;
  require(waitpid(children[0], &status, 0) == children[0] && status == 0, "first reader");
  require(a->refs.load() == 1, "queued reader");
  Channel{fds[1][0]}.post(1);
  require(waitpid(children[1], &status, 0) == children[1] && status == 0 && !a->refs.load(),
          "last reader");
  for (auto &f : fds) {
    close(f[0]);
    close(f[1]);
  }
}
void pressure() {
  Packet p{9, 1024};
  auto slot = pool->reserve(p.index, 2);
  p.generation = slot->generation;
  fill(slot->payload, p);
  auto first = pool->read(p);
  first = {};
  unsigned a, b, c;
  require(pool->reserve(a, 1) && pool->reserve(b, 1) && !pool->reserve(c, 1), "queued fan-out");
  auto last = pool->read(p);
  verify(last.bytes, 9);
  require(!pool->reserve(c, 1), "held reader");
  last = {};
  require(pool->reserve(c, 1) == slot, "recycling");
  bool stale = false;
  try {
    pool->read(p);
  } catch (const std::runtime_error &) {
    stale = true;
  }
  require(stale, "stale accepted");
  for (auto &s : pool->slots)
    require(s.refs.exchange(0) == 1, "unpublished rollback");
}
int main(int argc, char **argv) {
  int fd = memfd_create("p5pool", MFD_CLOEXEC);
  require(fd >= 0 && !ftruncate(fd, sizeof(Pool)), "memfd");
  auto ptr = mmap(nullptr, sizeof(Pool), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
  require(ptr != MAP_FAILED, "map");
  pool = new (ptr) Pool;
  pressure();
  fanout();
  serialized_fallback<sensor_msgs::msg::Image>(*pool);
  serialized_fallback<sensor_msgs::msg::PointCloud2>(*pool);
  int result = exchange<Provider>(argc, argv);
  for (auto &s : pool->slots)
    require(!s.refs, "lease leak");
  return result;
}
