#include <string_view>
// Diagnostic probes for the Lyrical x86-64 fixture. All interposed C++
// arguments here are pointers or references at the Itanium ABI boundary.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <dlfcn.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

namespace {
long ns(clockid_t clock) {
  timespec t{};
  if (clock_gettime(clock, &t)) std::abort();
  return t.tv_sec * 1000000000L + t.tv_nsec;
}
struct Trace {
  struct Event {const char * name; long wall, cpu, switches;};
  Event events[4096];
  unsigned n = 0;
  bool accounting = std::getenv("DISPATCH_CPU") != nullptr;
  void mark(const char * name, bool boundary = false) {
    if (n == 4096) std::abort();
    auto & e = events[n++];
    e.name = name;
    e.wall = ns(CLOCK_MONOTONIC);
    if (accounting && boundary) {
      e.cpu = ns(CLOCK_THREAD_CPUTIME_ID);
      rusage usage{};
      if (getrusage(RUSAGE_THREAD,&usage)) std::abort();
      e.switches = usage.ru_nvcsw + usage.ru_nivcsw;
    }
  }
  ~Trace() {
    if (!n) return;
    char path[128];
    snprintf(path,sizeof(path),"/logs/markers-%d-%d",getpid(),gettid());
    auto f = fopen(path,"w");
    if (!f) std::abort();
    for (unsigned i=0;i<n;++i) {
      const auto & e = events[i];
      fprintf(f,"%s %ld %ld %ld\n",e.name,e.wall,e.cpu,e.switches);
    }
    fclose(f);
  }
};
thread_local Trace trace;
template<class T> T next(const char * name) {
  auto p = reinterpret_cast<T>(dlsym(RTLD_NEXT,name));
  if (!p) {fprintf(stderr,"missing %s\n",name); std::abort();}
  return p;
}
}
extern "C" int rmw_wait(void*a,void*b,void*c,void*d,void*e,void*f,const void*g) {
  static auto real=next<decltype(&rmw_wait)>("rmw_wait");
  int rc=real(a,b,c,d,e,f,g);
  trace.mark("rmw_return",true);
  return rc;
}
extern "C" int rcl_wait(void*a,int64_t b) {
  static auto real=next<decltype(&rcl_wait)>("rcl_wait");
  int rc=real(a,b);
  trace.mark("rcl_return");
  return rc;
}
#define SELECT "_ZN6rclcpp8Executor25get_next_ready_executableERNS_13AnyExecutableE"
#define EXEC "_ZN6rclcpp8Executor22execute_any_executableERNS_13AnyExecutableE"
#define SUB "_ZN6rclcpp8Executor20execute_subscriptionERKSt10shared_ptrINS_16SubscriptionBaseEE"
#define LOAN "_ZNK6rclcpp16SubscriptionBase17can_loan_messagesEv"
#define TOPIC "_ZNK6rclcpp16SubscriptionBase14get_topic_nameEv"
#define TAKE "_ZN6rclcpp16SubscriptionBase16take_type_erasedEPvRNS_11MessageInfoE"
extern "C" bool select_ready(void*,void*) asm(SELECT);
bool select_ready(void*a,void*b) {
  static auto real=next<decltype(&select_ready)>(SELECT);
  trace.mark("select");
  bool result=real(a,b);
  trace.mark(result?"selected":"empty");
  return result;
}
extern "C" void execute(void*,void*) asm(EXEC);
void execute(void*a,void*b) {
  static auto real=next<decltype(&execute)>(EXEC);
  trace.mark("execute");
  real(a,b);
}
extern "C" void subscription(const void*) asm(SUB);
void subscription(const void*a) {
  static auto real=next<decltype(&subscription)>(SUB);
  trace.mark("subscription");
  real(a);
}
extern "C" bool can_loan(const void*) asm(LOAN);
bool can_loan(const void*a) {
  static auto real=next<decltype(&can_loan)>(LOAN);
  bool result=real(a);
  trace.mark(result?"loan":"create");
  return result;
}
extern "C" const char * topic(const void*) asm(TOPIC);
const char * topic(const void*a) {
  static auto real=next<decltype(&topic)>(TOPIC);
  trace.mark("topic");
  return real(a);
}
extern "C" bool take(const void*,void*,void*) asm(TAKE);
bool take(const void*a,void*b,void*c) {
  static auto real=next<decltype(&take)>(TAKE);
  trace.mark("cpp_take");
  return real(a,b,c);
}
extern "C" int rcl_take(const void*a,void*b,void*c,void*d) {
  static auto real=next<decltype(&rcl_take)>("rcl_take");
  trace.mark("rcl_take");
  return real(a,b,c,d);
}
extern "C" int rmw_take_with_info(const void*a,void*b,void*c,void*d,void*e) {
  static auto real=next<decltype(&rmw_take_with_info)>("rmw_take_with_info");
  trace.mark("rmw_take",true);
  return real(a,b,c,d,e);
}
#ifdef DETAIL
#define NOTIFY "_ZN6rclcpp9executors22ExecutorNotifyWaitable8is_readyERK14rcl_wait_set_s"
#define WORK "_ZN6rclcpp8Executor13wait_for_workENSt6chrono8durationIlSt5ratioILl1ELl1000000000EEEE"
extern "C" bool check_notify(void*,const void*) asm(NOTIFY);
bool check_notify(void*a,const void*b) {
  static auto real=next<decltype(&check_notify)>(NOTIFY);
  trace.mark("notify");
  bool result=real(a,b);
  trace.mark("checked");
  return result;
}
extern "C" void wait_work(void*,long) asm(WORK);
void wait_work(void*a,long b) {
  static auto real=next<decltype(&wait_work)>(WORK);
  real(a,b);
  trace.mark("worked");
}
#endif
#ifdef DETAIL
#define RELEASE "_ZN6rclcpp17wait_set_policies14DynamicStorage26storage_release_ownershipsEv"
extern "C" void release_owners(void*) asm(RELEASE);
void release_owners(void*a) {
  static auto real=next<decltype(&release_owners)>(RELEASE);
  trace.mark("release");
  real(a);
  trace.mark("released");
}
extern "C" bool rcutils_logging_logger_is_enabled_for(const char * name,int severity) {
  static auto real=next<decltype(&rcutils_logging_logger_is_enabled_for)>("rcutils_logging_logger_is_enabled_for");
  if (!trace.n || std::string_view(trace.events[trace.n-1].name)!="rcl_take") return real(name,severity);
  trace.mark("logging");
  bool enabled=real(name,severity);
  trace.mark("logged");
  return enabled;
}
#endif
