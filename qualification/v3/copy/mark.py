"""Instrument only the codec in a private build. Use fixed trace slots until exit."""
from pathlib import Path
p = Path("src/rmw_agnocast/src/message_codec.cpp")
s = p.read_text()
s = '''#include <sys/resource.h>
#include <sched.h>
#include <cstdio>
#include <cstdlib>
''' + s
start = 'using namespace rosidl_typesupport_introspection_cpp;'
s = s.replace(start, start + """
namespace {
struct Trace {
  struct Record {
    long a, b, c, d, minor, switches, cpu_ns;
    int first, last;
    const void * src, * dst;
  } rows[128]{};
  int count{};
  ~Trace() {
    if (!count) return;
    auto * fp = std::fopen("markers", "w");
    if (!fp) return;
    for (int i=0; i<count; ++i) {
      const auto & r = rows[i];
      std::fprintf(fp, "%ld %ld %ld %ld %ld %ld %ld %d %d %p %p\\n",
        r.a,r.b,r.c,r.d,r.minor,r.switches,r.cpu_ns,r.first,r.last,r.src,r.dst);
    }
    std::fclose(fp);
  }
};
thread_local Trace markers;
long cpu_ns() {
  timespec t{};
  clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
  return t.tv_sec * 1000000000L + t.tv_nsec;
}
struct Interval {
  Trace::Record r{};
  rusage usage{};
  Interval() {
    getrusage(RUSAGE_THREAD,&usage);
    r.first = sched_getcpu();
    r.cpu_ns = cpu_ns();
    r.a = system_ns();
  }
  void finish(const void * src, const void * dst) {
    r.d = system_ns();
    r.cpu_ns = cpu_ns() - r.cpu_ns;
    r.last = sched_getcpu();
    rusage after{};
    getrusage(RUSAGE_THREAD,&after);
    r.minor = after.ru_minflt-usage.ru_minflt;
    r.switches = after.ru_nivcsw-usage.ru_nivcsw;
    r.src = src;
    r.dst = dst;
    if (markers.count < 128) markers.rows[markers.count++] = r;
  }
};
}
""",1)
def edit(old, new):
    global s
    assert s.count(old)==1,old
    s=s.replace(old,new)

edit('      *fields[i] = payload;', '''      Interval trace;
      trace.r.b = system_ns();
      fields[i]->reserve(payload.size());
      trace.r.c = system_ns();
      *fields[i] = payload;
      trace.finish(payload.data(), fields[i]->data());''')
edit('      if (f.resize_function) f.resize_function(dst, n);','''      std::optional<Interval> trace;
      if (n == 512 && f.type_id_ == ROS_TYPE_MESSAGE && !fields) {
        trace.emplace();
        trace->r.b = system_ns();
      }
      if (f.resize_function) f.resize_function(dst, n);
      if (trace) trace->r.c = system_ns();''')
edit('      continue;\n    }\n    switch (f.type_id_)', '''      if (trace) trace->finish(f.get_const_function(src, 0), f.get_function(dst, 0));
      continue;
    }
    switch (f.type_id_)''')
p.write_text(s)
