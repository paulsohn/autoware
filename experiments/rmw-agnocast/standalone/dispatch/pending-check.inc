// Extend the KeepAll burst before consuming its 16 coalesced loss notifications.
auto ctx = rcl_context_get_rmw_context(node.get_node_base_interface()->get_context()->get_rcl_context().get());
auto first = rmw_create_wait_set(ctx, 6);
auto second = rmw_create_wait_set(ctx, 3);
require(first && second, "two wait sets");
auto check_count = [&](size_t expected) {
  if (std::getenv("CHECK_PENDING_COUNT")) {
    auto context = reinterpret_cast<standalone::Context *>(ctx->impl);
    require(context->pending_events.load() == expected, "pending event count");
  }
};
auto other = node.create_subscription<Msg>("/silent_loss", 1, [](Msg::ConstSharedPtr) {});
rmw_event_t silent = rmw_get_zero_initialized_event();
require(rmw_subscription_event_init(&silent, rcl_subscription_get_rmw_handle(
  other->get_subscription_handle().get()), RMW_EVENT_MESSAGE_LOST) == RMW_RET_OK, "silent event");
auto check_wait = [&](rmw_wait_set_t * set, bool data, bool include_loss, bool expect_loss) {
  rmw_time_t immediate{};
  void * slots[] = {&silent, include_loss ? &event : nullptr};
  rmw_events_t events{2, slots};
  void * reader = handle->data;
  rmw_subscriptions_t subs{1, &reader};
  auto result = rmw_wait(data ? &subs : nullptr, nullptr, nullptr, nullptr, &events, set, &immediate);
  require(result == (data || expect_loss ? RMW_RET_OK : RMW_RET_TIMEOUT), "wrong wakeup");
  require(!slots[0] && slots[1] == (expect_loss ? &event : nullptr), "wrong event mask");
  if (data) require(reader == handle->data, "lost simultaneous data");
};
check_count(1);
check_wait(first, true, true, true);
check_wait(second, false, false, false);
check_wait(second, false, true, true);
check_count(1);

// A graph change must wake a different wait set even with unread loss.
rmw_event_t match = rmw_get_zero_initialized_event();
require(rmw_subscription_event_init(&match, rcl_subscription_get_rmw_handle(
  other->get_subscription_handle().get()), RMW_EVENT_SUBSCRIPTION_MATCHED) == RMW_RET_OK,
  "match event");
auto await_event = [&](rmw_wait_set_t * set, rmw_event_t * expected) {
  rmw_time_t deadline{3, 0};
  void * slots[] = {&silent, expected};
  rmw_events_t events{2, slots};
  return rmw_wait(nullptr, nullptr, nullptr, nullptr, &events, set, &deadline) == RMW_RET_OK &&
         !slots[0] && slots[1] == expected;
};
auto waiter = std::async(std::launch::async, await_event, second, &match);
require(waiter.wait_for(30ms) == std::future_status::timeout, "unrelated loss woke match");
auto peer = node.create_publisher<Msg>("/silent_loss", 4);
require(waiter.get(), "match wait");
check_count(2);
// Reuse the same set with different membership, including two handles
// backed by the same unread status. A guard may short-circuit active().
auto guard = rmw_create_guard_condition(ctx);
auto alias = rmw_get_zero_initialized_event();
require(guard && rmw_subscription_event_init(&alias, handle, RMW_EVENT_MESSAGE_LOST) ==
        RMW_RET_OK, "second loss handle");
for (bool trigger : {false, true}) {
  if (trigger) require(rmw_trigger_guard_condition(guard) == RMW_RET_OK, "trigger guard");
  void * g = guard->data;
  rmw_guard_conditions_t guards{1, &g};
  void * slots[] = {&event, &silent, &alias, &match, nullptr};
  if (trigger) std::swap(slots[0], slots[1]);
  rmw_events_t events{5, slots};
  rmw_time_t zero{};
  require(rmw_wait(nullptr, &guards, nullptr, nullptr, &events, first, &zero) ==
          RMW_RET_OK, "reordered event wait");
  require((g != nullptr) == trigger && slots[trigger] == &event && !slots[!trigger] &&
          slots[2] == &alias && slots[3] == &match && !slots[4], "reordered mask");
}
require(rmw_event_fini(&alias) == RMW_RET_OK &&
        rmw_destroy_guard_condition(guard) == RMW_RET_OK, "alias cleanup");
check_count(2);
rmw_matched_status_t matched{};
require(rmw_take_event(&match, &matched, &taken) == RMW_RET_OK && taken &&
        matched.current_count == 1, "match take");
check_count(1);
check_wait(first, true, true, true);
require(rmw_event_fini(&match) == RMW_RET_OK, "match cleanup");
