// Source process only. Time the original generated Python conversion and ROS calls.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>

static _Thread_local uint64_t times[12];
static bool (*convert)(void *, void *);
static int (*rcl)(const void *, const void *, void *);
static int (*rmw)(const void *, const void *, void *);

void road_mark(int index)
{
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  times[index] = (uint64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}

static void * original(const char * library, const char * symbol)
{
  void * handle = dlopen(library, RTLD_LAZY | RTLD_NOLOAD);
  void * fn = handle ? dlsym(handle, symbol) : NULL;
  if (!fn) abort();
  return fn;
}

int rcl_publish(const void * pub, const void * msg, void * allocation)
{
  if (!rcl) rcl = original("librcl.so", "rcl_publish");
  road_mark(8);
  int rc = rcl(pub, msg, allocation);
  road_mark(11);
  return rc;
}

int rmw_publish(const void * pub, const void * msg, void * allocation)
{
  if (!rmw) rmw = original("librmw_implementation.so", "rmw_publish");
  road_mark(9);
  int rc = rmw(pub, msg, allocation);
  road_mark(10);
  return rc;
}

static bool timed_convert(void * py, void * msg)
{
  for (int i = 0; i < 12; i++) times[i] = 0;
  road_mark(6);
  bool ok = convert(py, msg);
  road_mark(7);
  return ok;
}

void * road_convert(void * fn)
{
  convert = fn;
  return timed_convert;
}

uint64_t * road_times(void) { return times; }
