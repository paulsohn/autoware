// Private DynamicStorage probe. Inspect existing owners once before blocking.
// Never lock another weak reference or keep an owner beyond this scope.
static thread_local bool reported = false;
if (!reported && !shared_subscriptions_.empty()) {
  reported = true;
  std::set<std::weak_ptr<void>, std::owner_less<void>> owners;
  size_t live = 0, associated = 0, events = 0;
  auto count = [&](const auto & ptr) {
    if (ptr.use_count()) {
      ++live;
      owners.emplace(ptr);
    }
  };
  for (const auto & entry : shared_subscriptions_) count(entry.subscription);
  for (const auto & guard : shared_guard_conditions_) count(guard);
  for (const auto & timer : shared_timers_) count(timer);
  for (const auto & client : shared_clients_) count(client);
  for (const auto & service : shared_services_) count(service);
  for (const auto & entry : shared_waitables_) {
    count(entry.waitable);
    count(entry.associated_entity);
    if (entry.associated_entity.use_count()) ++associated;
    if (dynamic_cast<rclcpp::EventHandlerBase *>(entry.waitable.get())) ++events;
  }
  std::fprintf(stderr,
    "ownership subs=%zu waitables=%zu events=%zu associated=%zu live=%zu unique=%zu\n",
    shared_subscriptions_.size(), shared_waitables_.size(), events, associated, live, owners.size());
}
