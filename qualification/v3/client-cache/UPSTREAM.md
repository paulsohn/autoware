# Draft feedback on the client-side type-cache proposal

I tried [c8f54231](https://github.com/sudarshan-sridhar/rclcpp/commit/c8f54231d36b5e8be2d96c7ffb54403abd3138a8)
on Lyrical. I think the lock sites make sense, especially keeping the
guard through the type-description copy. I found three details worth
checking on the client side.

Both overloads of NodeBase::get_shared_rcl_node_handle() alias
shared_from_this(). The resulting pointer points at the rcl node but its
control block belongs to NodeBase. std::get_deleter sees the latter.
On my build two distinct nodes returned the same fallback mutex.
The aliasing code is also present in the proposed Rolling branch.

A small regression check using two live rclcpp::Node objects would be

```cpp
auto a = first->get_node_base_interface();
auto b = second->get_node_base_interface();
auto lock_for = rclcpp::detail::get_rcl_node_mutex;
EXPECT_NE(lock_for(a->get_shared_rcl_node_handle()),
          lock_for(b->get_shared_rcl_node_handle()));
EXPECT_EQ(lock_for(a->get_shared_rcl_node_handle()),
          lock_for(std::as_const(*a).get_shared_rcl_node_handle()));
```

I would preserve the current ownership of the node base. I tested a
registry indexed by the underlying rcl_node_t address and removed the
entry on finalization. That preserves the public handle and the class
layout. It does introduce a short shared lookup, so I would be interested
in a simpler way of associating the state.

There is a separate teardown issue. A static owner can construct the
first node after the owner itself has been initialized. In that order,
the fallback shared pointer is destroyed before the owner releases its
subscription. I kept a weak reference to the mutex and saw it expire
before the subscription destructor ran. I stopped the test at that
point to avoid reading a destroyed static. Keeping the fallback alive
until process exit fixed this check with Cyclone DDS. A per-node registry
also needs to survive the last node deleter.

With the address registry, the unbounded introspection loop could still delay
other operations enough to exceed the test timeout on Cyclone DDS and
Zenoh. Capping both the query and introspection loops at 2,400 iterations
let both runs finish.
For comparison, admitting callers in ticket order let the original
unmodified stress test complete on both backends in four runs each.
There is a tradeoff here since a condition variable with notify_all
can wake several waiters at each release. Is fairness a requirement
for the client library, or should the upstream test bound the work
performed by the introspection thread?

These are observations from a Lyrical backport on one Linux laptop.
I have only inspected the Rolling source.
