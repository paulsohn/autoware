// Benchmark only. Capture the existing stage markers without rebuilding the
// producers or writing to a pipe on the callback thread.
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

struct event {
  char name[24];
  long long stamp, when;
};
enum { capacity = 1024 };
static struct event events[capacity];
static atomic_uint count;

__attribute__((constructor)) static void prepare(void)
{
  // Fault in storage before any callback.
  memset(events, 1, sizeof events);
}

int fprintf(FILE * stream, const char * format, ...)
{
  va_list args;
  va_start(args, format);
  int result = 0;
  if (stream == stderr && !strcmp(format, "lidar_stage,%s,%lld,%lld\n")) {
    // Only mark() uses this format. It ignores the return value.
    unsigned i = atomic_fetch_add_explicit(&count, 1, memory_order_relaxed);
    const char * name = va_arg(args, const char *);
    if (i < capacity && strlen(name) < sizeof events[i].name) {
      strcpy(events[i].name, name);
      events[i].stamp = va_arg(args, long long);
      events[i].when = va_arg(args, long long);
    }
  } else {
    result = vfprintf(stream, format, args);
  }
  va_end(args);
  return result;
}

// The launcher reads these process-private files after workers have joined.
__attribute__((destructor)) static void flush_stages(void)
{
  unsigned n = atomic_load(&count);
  if (!n) return;
  char path[80];
  snprintf(path, sizeof path, "/tmp/stages-%ld.csv", (long)getpid());
  FILE * out = fopen(path, "w");
  if (!out) return;
  if (n > capacity) fputs("overflow\n", out);
  for (unsigned i = 0; i < n && i < capacity; ++i) {
    fprintf(out, "lidar_stage,%s,%lld,%lld\n", events[i].name, events[i].stamp, events[i].when);
  }
  fclose(out);
}
