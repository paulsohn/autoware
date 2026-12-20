// Linux x86-64 diagnostic only. Buffer observations until both endpoints finish.
#include <agnocast/agnocast_ioctl.hpp>
#include <rcl/wait.h>
#include <rcl/subscription.h>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <string_view>
#include <dlfcn.h>
#include <poll.h>
#include <sys/epoll.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <sched.h>

namespace {
using namespace agnocast;
long now() {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1000000000L + t.tv_nsec;
}
struct Event { char kind; long id, begin, end, wake; int tid, cpu; };
Event events[4096];
std::atomic<unsigned> count{0};
thread_local long last_wait;
void record(char kind, long id, long start, long end) {
  const auto i = count.fetch_add(1, std::memory_order_relaxed);
  if (i < 4096) events[i] = {kind, id, start, end, last_wait, gettid(), sched_getcpu()};
}
__attribute__((destructor)) void save() {
  const char * path = getenv("TRACE_PATH");
  if (!path || !count || count > 4096) return;
  auto f = fopen(path, "wx");
  if (!f) return;
  for (unsigned i=0;i<count;++i) {
    const auto & e=events[i];
    fprintf(f,"%c %ld %ld %ld %ld %d %d\n",e.kind,e.id,e.begin,e.end,e.wake,e.tid,e.cpu);
  }
  fclose(f);
}
bool target(name_info n) {
  return std::string_view(n.ptr,n.len).find("/payload_0") != std::string_view::npos;
}
}

extern "C" int poll(pollfd *fds,nfds_t n,int timeout) {
  static auto next = reinterpret_cast<decltype(&poll)>(dlsym(RTLD_NEXT,"poll"));
  int rc=next(fds,n,timeout);
  if (rc>0) last_wait=now();
  return rc;
}
extern "C" int ppoll(pollfd *fds,nfds_t n,const timespec *ts,const sigset_t *mask) {
  static auto next = reinterpret_cast<decltype(&ppoll)>(dlsym(RTLD_NEXT,"ppoll"));
  int rc=next(fds,n,ts,mask);
  if (rc>0) last_wait=now();
  return rc;
}
extern "C" int epoll_wait(int fd,epoll_event *events_out,int n,int timeout) {
  static auto next = reinterpret_cast<decltype(&epoll_wait)>(dlsym(RTLD_NEXT,"epoll_wait"));
  int rc=next(fd,events_out,n,timeout);
  if (rc>0) last_wait=now();
  return rc;
}

// Forward the raw third register unchanged, including integer ioctl arguments.
extern "C" int trace_ioctl(int,unsigned long,void *) asm("ioctl");
extern "C" int trace_ioctl(int fd,unsigned long cmd,void *arg) {
  using namespace agnocast;
  auto pub = static_cast<ioctl_publish_msg_args *>(arg);
  auto rx = static_cast<ioctl_receive_msg_args *>(arg);
  if (!((cmd==AGNOCAST_PUBLISH_MSG_CMD && target(pub->topic_name)) ||
        (cmd==AGNOCAST_RECEIVE_MSG_CMD && target(rx->topic_name))))
    return syscall(SYS_ioctl,fd,cmd,arg);
  auto begin=now();
  int rc=syscall(SYS_ioctl,fd,cmd,arg);
  auto end=now();
  if (rc<0) return rc;
  if (cmd==AGNOCAST_PUBLISH_MSG_CMD) record('P',pub->ret_entry_id,begin,end);
  else for (unsigned i=0;i<rx->ret_entry_num;++i) record('R',rx->ret_entry_ids[i],begin,end);
  return rc;
}

extern "C" rcl_ret_t rcl_wait(rcl_wait_set_t *set,int64_t timeout) {
  static auto next = reinterpret_cast<decltype(&rcl_wait)>(dlsym(RTLD_NEXT,"rcl_wait"));
  auto rc=next(set,timeout);
  if (rc==RCL_RET_OK) {
    long stamp=now();
    for (size_t i=0;i<set->size_of_subscriptions;++i) {
      auto sub=set->subscriptions[i];
      if (sub && std::string_view(rcl_subscription_get_topic_name(sub))=="/payload_0")
        record('W',0,stamp,stamp);
    }
  }
  return rc;
}
