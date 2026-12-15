"""Trigger a real SIGINT between the executor's context check and wait-set construction."""
import os
import signal
import sys
import time

import rclpy
from rclpy.executors import _rclpy, ExternalShutdownException
from rclpy.signals import SignalHandlerOptions
from rclpy.utilities import get_rmw_implementation_identifier
from std_srvs.srv import SetBool

mode = sys.argv[1]
# Match a background job started by non-interactive bash.
signal.signal(signal.SIGINT, signal.SIG_IGN)
stop = False
def request_stop(*_):
    global stop
    stop = True

if mode == "ordered":
    signal.signal(signal.SIGINT, request_stop)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
else:
    rclpy.init()
node = rclpy.create_node("service_probe")
assert get_rmw_implementation_identifier() == os.environ["RMW_IMPLEMENTATION"]
def reply(req, res):
    res.success = req.data
    res.message = 'x' * 8192
    return res

server = node.create_service(SetBool, '/bench', reply)
if len(sys.argv) == 3:
    original = _rclpy.WaitSet
    def overlap(*args):
        _rclpy.WaitSet = original
        os.kill(os.getpid(), signal.SIGINT)
        time.sleep(.05)
        print("context before WaitSet", rclpy.ok(), "stop", stop, flush=True)
        return original(*args)
    _rclpy.WaitSet = overlap
try:
    if mode == 'ordered':
        while not stop:
            rclpy.spin_once(node, timeout_sec=.1)
    else:
        rclpy.spin(node)
except (KeyboardInterrupt, ExternalShutdownException):
    pass
finally:
    node.destroy_node()
    rclpy.try_shutdown()
