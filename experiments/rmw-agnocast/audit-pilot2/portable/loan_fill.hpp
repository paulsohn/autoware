#pragma once

#include <rmw/types.h>
#ifdef __linux__
#include <dlfcn.h>
#endif

namespace rclcpp::detail
{
using EndFill = void (*)() noexcept;
using BeginFill = EndFill (*)(const rmw_publisher_t *, const void *);

// Experimental Linux adapter for an optional RMW operation. Only look in
// the already loaded provider. Unsupported layouts use ordinary filling.
inline EndFill begin_fill(const rmw_publisher_t * publisher, const void * message)
{
#ifdef __linux__
  if (!publisher || !publisher->implementation_identifier) return nullptr;
  struct Provider
  {
    const char * id;
    void * handle{};
    BeginFill begin{};

    explicit Provider(const char * identifier) : id(identifier)
    {
      Dl_info info{};
      if (!dladdr(id, &info) || !info.dli_fname) return;
      handle = dlopen(info.dli_fname, RTLD_NOW | RTLD_NOLOAD);
      if (handle) begin = reinterpret_cast<BeginFill>(dlsym(handle, "rmw_begin_loan_fill_v1"));
    }
    ~Provider() { if (handle) dlclose(handle); }
  };
  static const Provider provider(publisher->implementation_identifier);
  if (provider.begin && provider.id == publisher->implementation_identifier)
    return provider.begin(publisher, message);
#else
  (void)publisher;
  (void)message;
#endif
  return nullptr;
}
}  // namespace rclcpp::detail
