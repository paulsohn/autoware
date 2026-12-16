#pragma once
#include <atomic>
#include <chrono>
#include <cstdio>
#include <pthread.h>
#include <sched.h>
struct PathLog {
  struct Event { long time; const char * label; unsigned long thread; int cpu; };
  Event events[8192]{};
  std::atomic<unsigned> size{};
  void mark(const char * label) {
    auto t = std::chrono::steady_clock::now().time_since_epoch().count();
    auto i = size.fetch_add(1, std::memory_order_relaxed);
    if (i < 8192) events[i] = {t, label, pthread_self(), sched_getcpu()};
  }
  ~PathLog() {
    if (!size) return;
    auto * file = std::fopen("trace", "a");
    if (!file) return;
    for (unsigned i=0; i<size && i<8192; ++i) {
      auto & e = events[i];
      std::fprintf(file,"%ld %s %lu %d\n",e.time,e.label,e.thread,e.cpu);
    }
    std::fclose(file);
  }
};
inline PathLog stages;
