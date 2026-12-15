# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""A blocked worker-backed reader must still wake for a guard at the fd limit."""
import os
import resource
from threading import Timer

import rclpy
from rclpy.impl.implementation_singleton import rclpy_implementation as _rclpy
from rclpy.utilities import get_rmw_implementation_identifier
from std_msgs.msg import Int32


def main():
    os.environ.pop('AGNOCAST_RMW_POLL_TOPIC', None)
    with rclpy.init():
        assert get_rmw_implementation_identifier() == 'rmw_agnocast'
        node = rclpy.create_node('wait_descriptor_limit')
        try:
            sub = node.create_subscription(Int32, 'idle', lambda _: None, 1)
            guard = node.create_guard_condition(lambda: None)
            limits = resource.getrlimit(resource.RLIMIT_NOFILE)
            with node.context.handle, sub.handle, guard.handle:
                wait_set = _rclpy.WaitSet(1, 1, 0, 0, 0, 0, node.context.handle)
                for soft_limit in (0, limits[0]):
                    wait_set.clear_entities()
                    sub_index = wait_set.add_subscription(sub.handle)
                    guard_index = wait_set.add_guard_condition(guard.handle)
                    wake = Timer(0.025, guard.trigger)
                    wake.start()
                    try:
                        resource.setrlimit(resource.RLIMIT_NOFILE, (soft_limit, limits[1]))
                        wait_set.wait(1_000_000_000)
                    finally:
                        resource.setrlimit(resource.RLIMIT_NOFILE, limits)
                        wake.join()
                    assert wait_set.is_ready('guard_condition', guard_index)
                    assert not wait_set.is_ready('subscription', sub_index)
        finally:
            node.destroy_node()


if __name__ == '__main__':
    main()
