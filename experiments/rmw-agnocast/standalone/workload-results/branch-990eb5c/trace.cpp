// Diagnostic only. All processes record CLOCK_REALTIME, the source header's clock.
// Use a separate file per process. Keep formatted I/O out of the measured path.
#include <atomic>
#include <cerrno>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <dlfcn.h>
#include <poll.h>
#include <sched.h>
#include <sys/epoll.h>
#include <sys/ioctl.h>
#include <unistd.h>

namespace {
struct Event { int64_t ns, stamp; int tid, cpu; char name[24]; };
Event events[32768];
std::atomic<unsigned> count{0};
pid_t owner;
__attribute__((constructor)) void init_probe() { owner = getpid(); }
__attribute__((destructor)) void save_probe() {
  const char *file = getenv("BRANCH_TIMES");
  if (!file || owner != getpid()) return;
  FILE *out = fopen(file, "wx");
  if (!out) return;
  for (unsigned i = 0; i < count && i < 32768; ++i) {
    auto &e = events[i];
    fprintf(out, "%ld,%s,%ld,%d,%d\n", long(e.ns), e.name, long(e.stamp), e.tid, e.cpu);
  }
  if (count > 32768) fprintf(out, "overflow\n");
  fclose(out);
}
}
extern "C" void stage_mark(const char *name, int64_t stamp = 0) {
  timespec ts{};
  clock_gettime(CLOCK_REALTIME, &ts);
  unsigned i = count.fetch_add(1, std::memory_order_relaxed);
  if (i >= 32768) return;
  auto &e = events[i];
  e.ns = ts.tv_sec * 1000000000LL + ts.tv_nsec;
  e.stamp = stamp;
  static thread_local int tid = gettid();
  e.tid = tid;
  e.cpu = sched_getcpu();
  strncpy(e.name, name, sizeof(e.name)-1);
}

// Lyrical x86-64. Capture only Agnocast publish and receive operations.
// Forward the x86-64 third argument register unchanged, including for unrelated requests.
extern "C" int trace_ioctl(int, unsigned long, void *) asm("ioctl");
extern "C" int trace_ioctl(int fd, unsigned long code, void *arg) {
  static auto next = reinterpret_cast<decltype(&ioctl)>(dlsym(RTLD_NEXT,"ioctl"));
  const auto op = _IOC_TYPE(code) == 0xa6 ? _IOC_NR(code) : 0;
  if (op != 7 && op != 8) return next(fd, code, arg);
  stage_mark(op == 7 ? "tx" : "rx");
  int ret = next(fd, code, arg);
  const int saved = errno;
  if (ret == 0) {
    if (op == 7) {
      int64_t id;
      memcpy(&id, arg, sizeof(id));
      stage_mark("published", id);
    } else {
      uint16_t n;
      memcpy(&n, arg, sizeof(n));
      int64_t id = 0;
      if (n) memcpy(&id, static_cast<char *>(arg)+8, sizeof(id));
      stage_mark(n == 1 ? "received" : "other", id);
    }
  } else stage_mark("io_error");
  errno = saved;
  return ret;
}
extern "C" int poll(pollfd *fds, nfds_t n, int timeout) {
  static auto next = reinterpret_cast<decltype(&poll)>(dlsym(RTLD_NEXT,"poll"));
  int ret = next(fds,n,timeout);
  if (ret > 0) stage_mark("poll");
  return ret;
}
extern "C" int epoll_wait(int fd, epoll_event *events_out, int n, int timeout) {
  static auto next = reinterpret_cast<decltype(&epoll_wait)>(dlsym(RTLD_NEXT,"epoll_wait"));
  int ret = next(fd,events_out,n,timeout);
  if (ret > 0) stage_mark("epoll");
  return ret;
}
#define TAKE(fn) \
extern "C" int fn(const void *s, void *m, void *info, void *alloc) { \
  static auto next = reinterpret_cast<decltype(&fn)>(dlsym(RTLD_NEXT,#fn)); \
  stage_mark("take"); \
  int ret = next(s,m,info,alloc); \
  stage_mark(ret == 0 ? "taken" : "miss"); \
  return ret; \
}
TAKE(rcl_take)
TAKE(rcl_take_loaned_message)
extern "C" int rcl_wait(void *s, int64_t timeout) {
  static auto next = reinterpret_cast<decltype(&rcl_wait)>(dlsym(RTLD_NEXT,"rcl_wait"));
  int ret = next(s,timeout);
  if (!ret) stage_mark("ready");
  return ret;
}
