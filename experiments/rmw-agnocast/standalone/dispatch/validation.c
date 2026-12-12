// Check the four modified entry points without creating transport endpoints.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#include "rcl/error_handling.h"
#include "rcl/subscription_impl.h"

static void check_error(const char * reason)
{
  assert(rcl_error_is_set());
  assert(strstr(rcl_get_error_string().str, reason));
  rcl_reset_error();
}

static void check_invalid(const rcl_subscription_t * sub, const char * reason)
{
  void * loan = NULL;
  assert(!rcl_subscription_can_loan_messages(sub));
  check_error(reason);
  assert(!rcl_subscription_get_topic_name(sub));
  check_error(reason);
  assert(rcl_take(sub, NULL, NULL, NULL) == RCL_RET_SUBSCRIPTION_INVALID);
  check_error(reason);
  assert(rcl_take_loaned_message(sub, &loan, NULL, NULL) == RCL_RET_SUBSCRIPTION_INVALID);
  check_error(reason);
  assert(!loan);
}

static long long now_ns(void)
{
  struct timespec ts;
  assert(clock_gettime(CLOCK_THREAD_CPUTIME_ID, &ts) == 0);
  return ts.tv_sec * 1000000000LL + ts.tv_nsec;
}

int main(void)
{
  rcl_subscription_t sub = {0};
  struct rcl_subscription_impl_s impl = {0};
  rmw_subscription_t handle = {0};
  check_invalid(NULL, "subscription pointer is invalid");
  check_invalid(&sub, "implementation is invalid");
  sub.impl = &impl;
  check_invalid(&sub, "rmw handle is invalid");
  impl.rmw_handle = &handle;
  handle.topic_name = "/path_latency";
  assert(!rcl_subscription_can_loan_messages(&sub));
  handle.can_loan_messages = true;
  impl.options.disable_loaned_message = true;
  assert(!rcl_subscription_can_loan_messages(&sub));
  impl.options.disable_loaned_message = false;
  assert(rcl_subscription_can_loan_messages(&sub));
  assert(rcl_subscription_get_topic_name(&sub) == handle.topic_name);
  assert(rcl_take(&sub, NULL, NULL, NULL) == RCL_RET_INVALID_ARGUMENT);
  rcl_reset_error();
  assert(rcl_take_loaned_message(&sub, NULL, NULL, NULL) == RCL_RET_INVALID_ARGUMENT);
  rcl_reset_error();
  void * loan = &handle;
  assert(rcl_take_loaned_message(&sub, &loan, NULL, NULL) == RCL_RET_INVALID_ARGUMENT);
  rcl_reset_error();

  // Hot metadata calls only. No take, wait or callback occurs in this loop.
  const int count = 2000000;
  for (int trial = 0; trial < 6; ++trial) {
    int matches = 0;
    long long start = now_ns();
    for (int i = 0; i < count; ++i) {
      matches += rcl_subscription_can_loan_messages(&sub);
      matches += rcl_subscription_get_topic_name(&sub) == handle.topic_name;
    }
    long long elapsed = now_ns() - start;
    assert(matches == count * 2);
    if (trial) {
      printf("%.3f\n", (double)elapsed / count);
    }
  }
}
