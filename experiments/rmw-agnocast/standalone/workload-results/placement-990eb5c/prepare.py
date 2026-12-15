from pathlib import Path
import shutil
root=Path('build/early/generic/placement-990eb5c')
pkg=root/'universe_detection_replay'
shutil.copytree('src/universe_detection_replay',pkg)
source=Path('src/universe/autoware_universe/perception/autoware_euclidean_cluster/src/euclidean_cluster_node.cpp')
p=pkg/'CMakeLists.txt'
s=p.read_text().replace('${CMAKE_CURRENT_SOURCE_DIR}/..','/ws/src').replace('${node}/src/euclidean_cluster_node.cpp','euclidean_cluster_node.cpp').replace('PRIVATE "${node}/include"', 'PRIVATE "${node}/src" "${node}/include"')
p.write_text(s)
s=source.read_text().replace('#include <memory>', '''#include <memory>
#include <sched.h>
#include <time.h>
#include <cstdio>
#include <cstdlib>
namespace {
long long stamp_ns(clockid_t clock) {
  timespec ts{};
  clock_gettime(clock, &ts);
  return ts.tv_sec * 1000000000LL + ts.tv_nsec;
}
long khz(int cpu) {
  char name[128];
  snprintf(name,sizeof(name),"/sys/devices/system/cpu/cpu%d/cpufreq/scaling_cur_freq",cpu);
  FILE *f = fopen(name,"r");
  if (!f) return -1;
  long value;
  int n = fscanf(f,"%ld",&value);
  fclose(f);
  return n == 1 ? value : -1;
}
}''')
s=s.replace('  stop_watch_ptr_->toc("processing_time", true);','''  auto entry = stamp_ns(CLOCK_MONOTONIC);
  int cpu = sched_getcpu();
  stop_watch_ptr_->toc("processing_time", true);''',1)
s=s.replace('  cluster_->cluster(raw_pointcloud_ptr, clusters);','''  auto start = stamp_ns(CLOCK_MONOTONIC);
  auto t0 = stamp_ns(CLOCK_THREAD_CPUTIME_ID);
  cluster_->cluster(raw_pointcloud_ptr, clusters);
  auto t1 = stamp_ns(CLOCK_THREAD_CPUTIME_ID);
  auto finish = stamp_ns(CLOCK_MONOTONIC);
  int end_cpu = sched_getcpu();''')
s=s.replace('  // build debug msg','''  auto published = stamp_ns(CLOCK_MONOTONIC);
  static FILE *trace = fopen(getenv("BENCH_TRACE"),"w");
  if (!trace) std::abort();
  auto key = input_msg->header.stamp.sec * 1000000000LL + input_msg->header.stamp.nanosec;
  fprintf(trace,"%lld,%lld,%lld,%lld,%lld,%lld,%d,%d,%ld,%u\\n",
    key,entry,start,finish,published,t1-t0,cpu,end_cpu,khz(end_cpu),input_msg->width);
  fflush(trace);
  // build debug msg''')
(pkg/source.name).write_text(s)
