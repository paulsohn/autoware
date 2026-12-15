#include <dlfcn.h>
#include <cstdio>
#include <unistd.h>
#include <time.h>
#include <sys/syscall.h>
#define SYMBOL "_ZN6rclcpp9executors17EventsCBGExecutor8shutdownEv"
static long now() {
  timespec t{};
  clock_gettime(CLOCK_MONOTONIC,&t);
  return t.tv_sec*1000000000L+t.tv_nsec;
}
extern "C" void observe(void *exec) asm(SYMBOL);
extern "C" void observe(void *exec) {
  const long start=now();
  auto shutdown = reinterpret_cast<void(*)(void*)>(dlsym(RTLD_NEXT,SYMBOL));
  shutdown(exec);
  const long end=now();
  Dl_info caller{};
  dladdr(__builtin_return_address(0),&caller);
  std::fprintf(stderr,"shutdown this=%p tid=%ld start=%ld end=%ld caller=%s offset=%lx\n",exec,
    syscall(SYS_gettid),start,end,caller.dli_sname ? caller.dli_sname : "internal",
    (unsigned long)__builtin_return_address(0)-(unsigned long)caller.dli_fbase);
}
