#pragma once
#include <sys/resource.h>
#include <unistd.h>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

inline void require(bool condition, const char *detail) {
  if (!condition)
    throw std::runtime_error(detail);
}
inline int64_t now_ns() {
  using namespace std::chrono;
  return duration_cast<nanoseconds>(steady_clock::now().time_since_epoch()).count();
}
inline double percentile(std::vector<int64_t> values, unsigned pct) {
  std::sort(values.begin(), values.end());
  return values[(values.size() * pct - 1) / 100] / 1000.;
}
inline long resident() {
  long total, rss;
  std::ifstream("/proc/self/statm") >> total >> rss;
  return rss * sysconf(_SC_PAGESIZE) / 1024;
}
struct Usage {
  rusage ru{};
  long rss = resident();
  Usage() {
    std::ifstream status("/proc/self/status");
    std::string line;
    getrusage(RUSAGE_SELF, &ru);
    while (std::getline(status, line))
      if (line.starts_with("VmHWM:")) {
        ru.ru_maxrss = std::stol(line.substr(6));
        break;
      }
  }
  int64_t cpu() const {
    return (ru.ru_utime.tv_sec + ru.ru_stime.tv_sec) * 1000000LL + ru.ru_utime.tv_usec +
           ru.ru_stime.tv_usec;
  }
};
inline void report(const std::vector<int64_t> &values) {
  std::cout << ',' << percentile(values, 50) << ',' << percentile(values, 95);
}
inline void resources(const Usage &start, const Usage &end) {
  std::cout << ',' << end.cpu() - start.cpu() << ',' << end.ru.ru_minflt - start.ru.ru_minflt << ','
            << end.ru.ru_maxrss << ',' << start.rss << ',' << end.rss;
}
