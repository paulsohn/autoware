// Reader-only probe. Log the previous ppoll after its callback has run.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <poll.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>

static long long monotonic_ns(void)
{
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

int ppoll(struct pollfd *fds, nfds_t count, const struct timespec *timeout, const sigset_t *mask)
{
  static _Thread_local int (*next)(struct pollfd *, nfds_t, const struct timespec *, const sigset_t *);
  static _Thread_local long long start, end;
  static _Thread_local int before, after, ready;
  if (!next) {
    next = dlsym(RTLD_NEXT, "ppoll");
    if (!next) abort();
  }
  if (ready > 0) {
    fprintf(stderr, "wakeup %d %lld %lld %d %d\n", gettid(), start, end, before, after);
  }
  before = sched_getcpu();
  start = monotonic_ns();
  ready = next(fds, count, timeout, mask);
  int saved = errno;
  end = monotonic_ns();
  after = sched_getcpu();
  errno = saved;
  return ready;
}
