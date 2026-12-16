#include <agnocast/agnocast_utils.hpp>
#include <rmw/rmw.h>
#include <rmw/error_handling.h>
#include <cstdarg>
#include <cstring>
#include <dlfcn.h>
#include <iostream>

// This fixture alone interposes the first capability query.
static int failure;
static unsigned calls;
extern "C" int ioctl(int fd, unsigned long cmd, ...) noexcept {
  static auto real = reinterpret_cast<decltype(&ioctl)>(dlsym(RTLD_NEXT, "ioctl"));
  if (cmd == AGNOCAST_HAS_DEFERRED_HISTORY_CMD) {
    if (++calls == 1 && failure) {
      errno = failure;
      return -1;
    }
    return real(fd, cmd, 0);
  }
  va_list args;
  va_start(args, cmd);
  auto arg = va_arg(args, void *);
  va_end(args);
  return real(fd, cmd, arg);
}

int main() {
  auto library = dlopen("/lib/librmw_agnocast.so", RTLD_NOW | RTLD_LOCAL);
  if (!library) throw std::runtime_error(dlerror());
#define API(name) reinterpret_cast<decltype(&name)>(dlsym(library,#name))
  rmw_init_options_t options{};
  if (API(rmw_init_options_init)(&options,rcutils_get_default_allocator())) return 1;
  options.enclave = strdup("/");
  for (int code : {EIO, EINTR, ENOTTY, EINVAL, 0}) {
    failure = code;
    calls = 0;
    rmw_context_t ctx{};
    auto rc = API(rmw_init)(&options,&ctx);
    std::cout << "errno=" << code << " calls=" << calls << " result=" << rc << std::endl;
    if (calls != (code == EINTR ? 2u : 1u)) return 2;
    if (code == EIO) {
      if (rc != RMW_RET_ERROR || ctx.impl || !rmw_error_is_set()) return 3;
      std::cout << rmw_get_error_string().str << std::endl;
      rmw_reset_error();
      if (API(rmw_init)(&options,&ctx)) return 4;
    } else if (rc) return 5;
    if (API(rmw_shutdown)(&ctx) || API(rmw_context_fini)(&ctx)) return 6;
  }
  return API(rmw_init_options_fini)(&options);
}
