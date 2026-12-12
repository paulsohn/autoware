    // Both ages use the source group stamp and the same ROS clock. Do not
    // allocate log entries or inspect the payload between these timestamps.
    const auto readable = node->now().nanoseconds();
    auto local = std::make_shared<Cloud>(*c);
    const auto ready = node->now().nanoseconds();
    check(ready > readable && readable > stamp, "invalid copy timestamps");
    arrival[stamp] = readable - stamp;
    copied[stamp] = ready - stamp;

    // Verify the copy after both timestamps while the view is still alive.
    check(local->data.get_backend_type() == "cpu", "copy did not materialize");
    const auto & src = dynamic_cast<const rmw_agnocast::HostCloudView &>(*c->data.get_impl()).bytes();
    const auto & dst = static_cast<const std::vector<uint8_t> &>(local->data);
    check(dst.data() != src.data() && dst == src, "aliased or incorrect copy");
    check(local->header == c->header && local->fields == c->fields &&
      local->width == c->width && local->height == c->height &&
      local->row_step == c->row_step && local->point_step == c->point_step &&
      local->is_bigendian == c->is_bigendian && local->is_dense == c->is_dense,
      "copied metadata mismatch");
