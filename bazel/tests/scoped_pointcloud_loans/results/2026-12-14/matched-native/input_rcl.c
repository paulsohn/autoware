#define _GNU_SOURCE
#include <rcl/publisher.h>
#include <rcl/subscription.h>
#include <dlfcn.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

// The publisher and filter are separate processes. Each has one /input endpoint.
static int64_t samples[60][2];
static unsigned count;

static int64_t realtime_ns(void)
{
  struct timespec now;
  clock_gettime(CLOCK_REALTIME, &now);
  return (int64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}

static void keep(int64_t entry, int64_t end)
{
  if (count >= 60) return;
  samples[count][0] = entry;
  samples[count++][1] = end;
  if (count == 60) {
    char path[4096];
    snprintf(path, sizeof(path), "%s.%s.csv", getenv("INPUT_TRACE"), getenv("BENCH_ROLE"));
    FILE *f = fopen(path, "wx");
    if (!f) abort();
    for (unsigned i = 0; i < count; ++i)
      fprintf(f, "%" PRId64 ",%" PRId64 "\n", samples[i][0], samples[i][1]);
    if (fclose(f)) abort();
  }
}

static pthread_once_t once = PTHREAD_ONCE_INIT;
static __typeof__(&rcl_publish) publish_next;
static __typeof__(&rcl_publisher_get_topic_name) publisher_topic;
static __typeof__(&rcl_take) take_next;
static __typeof__(&rcl_subscription_get_topic_name) subscription_topic;

static void resolve(void)
{
  publish_next = dlsym(RTLD_NEXT, "rcl_publish");
  publisher_topic = dlsym(RTLD_NEXT, "rcl_publisher_get_topic_name");
  take_next = dlsym(RTLD_NEXT, "rcl_take");
  subscription_topic = dlsym(RTLD_NEXT, "rcl_subscription_get_topic_name");
  if (!publish_next || !publisher_topic || !take_next || !subscription_topic) abort();
}

rcl_ret_t rcl_publish(const rcl_publisher_t *p, const void *msg, rmw_publisher_allocation_t *alloc)
{
  pthread_once(&once, resolve);
  if (strcmp(getenv("BENCH_ROLE"), "pub") || strcmp(publisher_topic(p), "/input"))
    return publish_next(p, msg, alloc);
  int64_t entry = realtime_ns();
  rcl_ret_t ret = publish_next(p, msg, alloc);
  if (ret == RCL_RET_OK) keep(entry, realtime_ns());
  return ret;
}

rcl_ret_t rcl_take(const rcl_subscription_t *s, void *msg, rmw_message_info_t *info,
                   rmw_subscription_allocation_t *alloc)
{
  pthread_once(&once, resolve);
  if (strcmp(getenv("BENCH_ROLE"), "filter") || strcmp(subscription_topic(s), "/input"))
    return take_next(s, msg, info, alloc);
  int64_t entry = realtime_ns();
  rcl_ret_t ret = take_next(s, msg, info, alloc);
  if (ret == RCL_RET_OK) keep(entry, realtime_ns());
  return ret;
}
