#include <atomic>
#include <cstdarg>
#include <sys/ioctl.h>

// Test process only. Arm immediately before destroying the selected publisher.
static std::atomic<int> starts{}, returns{}, injected{};
extern "C" int pthread_create(pthread_t * t, const pthread_attr_t * a,
  void * (*entry)(void *), void * arg) noexcept
{
  static auto real = reinterpret_cast<decltype(&pthread_create)>(dlsym(RTLD_NEXT, "pthread_create"));
  if (starts.load() > 0 && starts.fetch_sub(1) > 0) {
    ++injected;
    return EAGAIN;
  }
  return real(t, a, entry, arg);
}

extern "C" int ioctl(int fd, unsigned long cmd, ...) noexcept
{
  static auto real = reinterpret_cast<decltype(&ioctl)>(dlsym(RTLD_NEXT, "ioctl"));
  if (_IOC_TYPE(cmd) == 0xa6 && _IOC_NR(cmd) == 35 && returns.load() > 0 &&
    returns.fetch_sub(1) == 1) {
    ++injected;
    errno = EINTR;
    return -1;
  }
  va_list args;
  va_start(args, cmd);
  auto arg = va_arg(args, void *);
  va_end(args);
  return real(fd, cmd, arg);
}
