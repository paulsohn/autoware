// Measure the public API return boundaries on the same monotonic clock as stack-hooks.
#include <dlfcn.h>
#include <rcl/wait.h>
#include <rmw/rmw.h>
#include <stdlib.h>

void path_mark(const char *, int64_t, uintptr_t);

rmw_ret_t rmw_wait(
  rmw_subscriptions_t *subs, rmw_guard_conditions_t *guards, rmw_services_t *services,
  rmw_clients_t *clients, rmw_events_t *events, rmw_wait_set_t *set, const rmw_time_t *timeout)
{
  static _Thread_local __typeof__(&rmw_wait) next;
  if (!next) next = dlsym(RTLD_NEXT, "rmw_wait");
  if (!next) abort();
  rmw_ret_t ret = next(subs, guards, services, clients, events, set, timeout);
  if (ret == RMW_RET_OK) path_mark("rmw", 0, 0);
  return ret;
}

rcl_ret_t rcl_wait(rcl_wait_set_t *set, int64_t timeout)
{
  static _Thread_local __typeof__(&rcl_wait) next;
  if (!next) next = dlsym(RTLD_NEXT, "rcl_wait");
  if (!next) abort();
  rcl_ret_t ret = next(set, timeout);
  if (ret == RCL_RET_OK) path_mark("rcl", 0, 0);
  return ret;
}
