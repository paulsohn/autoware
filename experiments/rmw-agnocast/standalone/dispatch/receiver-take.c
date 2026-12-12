#include <dlfcn.h>
#include <rcl/subscription.h>
#include <stdlib.h>
#include <string.h>

void path_mark(const char *, int64_t, uintptr_t);

rcl_ret_t rcl_take(
  const rcl_subscription_t * sub, void * message, rmw_message_info_t * info,
  rmw_subscription_allocation_t * allocation)
{
  static _Thread_local __typeof__(&rcl_take) next;
  if (!next) next = dlsym(RTLD_NEXT, "rcl_take");
  if (!next) abort();
  path_mark("take_in", 0, 0);
  rcl_ret_t ret = next(sub, message, info, allocation);
  path_mark(ret == RCL_RET_OK ? "take_out" : "take_failed", 0, 0);
  if (ret == RCL_RET_OK && !strcmp(rcl_subscription_get_topic_name(sub), "/output"))
    path_mark("cloud_take", 0, 0);
  return ret;
}
