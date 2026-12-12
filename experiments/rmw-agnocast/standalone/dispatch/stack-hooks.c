// Buffer single-hop phase stamps until process exit. No I/O on the measured path.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <poll.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/epoll.h>
#include <time.h>

struct event { char name[24]; int64_t ns, entry; uintptr_t address; };
#ifndef PATH_EVENT_CAPACITY
#define PATH_EVENT_CAPACITY 8192
#endif
static struct event events[PATH_EVENT_CAPACITY];
static atomic_uint used;

void path_mark(const char *name, int64_t entry, uintptr_t address)
{
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  unsigned int i = atomic_fetch_add_explicit(&used, 1, memory_order_relaxed);
  if (i >= PATH_EVENT_CAPACITY) {
    fprintf(stderr, "Path trace capacity exceeded at %u events\n", i);
    abort();
  }
  // The RMW can unload before this library's destructor.
  size_t size = strlen(name) + 1;
  if (size > sizeof(events[i].name)) abort();
  memcpy(events[i].name, name, size);
  events[i].ns = t.tv_sec * 1000000000LL + t.tv_nsec;
  events[i].entry = entry;
  events[i].address = address;
}

__attribute__((destructor)) static void save(void)
{
  if (!used) return;
  FILE *out = fopen(getenv("PATH_STACK_LOG"), "wx");
  if (!out) abort();
  for (unsigned int i = 0; i < used; ++i) {
    struct event e = events[i];
    fprintf(out, "%s,%ld,%ld,%lu\n", e.name, e.ns, e.entry, e.address);
  }
  if (fclose(out)) abort();
}

int ppoll(struct pollfd *fds, nfds_t n, const struct timespec *ts, const sigset_t *mask)
{
  static _Thread_local __typeof__(&ppoll) next;
  if (!next) next = dlsym(RTLD_NEXT, "ppoll");
  int result = next(fds, n, ts, mask);
  int saved = errno;
  if (result > 0) path_mark("ppoll", 0, 0);
  errno = saved;
  return result;
}

int epoll_wait(int fd, struct epoll_event *ev, int n, int timeout)
{
  static _Thread_local __typeof__(&epoll_wait) next;
  if (!next) next = dlsym(RTLD_NEXT, "epoll_wait");
  int result = next(fd, ev, n, timeout);
  int saved = errno;
  if (result > 0) path_mark("epoll", 0, 0);
  errno = saved;
  return result;
}
