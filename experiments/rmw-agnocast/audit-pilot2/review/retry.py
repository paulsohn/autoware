"""Exercise the real reconciliation closure with virtual time and no subprocesses."""
import contextlib
import importlib.util
import inspect
import io
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import rclpy

src = Path(os.environ["TEST_GATEWAY_EXECUTABLE"]).with_name("gateway_discovery.py")
sys.path.insert(0, str(src.parent))
class Node:
    def create_publisher(self,*args): pass
    def create_subscription(self,*args,**kwargs): pass
    def create_timer(self,period,cb): self.step = cb


class Channel:
    def recv(self,size): raise BlockingIOError()


class Worker:
    def __init__(self,argv): started.append(argv[4])
    def poll(self): return None
    def terminate(self): pass
    def wait(self,timeout): pass


def run(node):
    global now
    for i in range(500):
        now = 2*i
        wanted[f"/temp{i}"] = ("export","std_msgs/msg/Int32","reliable")
        node.step()
        now += .5
        wanted.clear()
        node.step()
    now += 2
    node.step()
    state = inspect.getclosurevars(node.step).nonlocals
    assert not state["active"] and len(started)==500
    remaining.append(len(state["retry"]))
    wanted["/again"] = ("export","std_msgs/msg/Int32","reliable")
    node.step()
    wanted.clear()
    node.step()
    wanted["/again"] = ("export","std_msgs/msg/Int32","reliable")
    now += .5
    node.step()
    assert len(started)==501
    now += .5
    node.step()
    assert len(started)==502


spec = importlib.util.spec_from_file_location("discovery", src)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
started,remaining,wanted = [],[],{}
mod.time = SimpleNamespace(monotonic=lambda:now)
mod.subprocess = SimpleNamespace(Popen=Worker)
mod.snapshot = lambda *_: []
mod.wanted_routes = lambda *_: wanted
with patch.object(rclpy,"spin",run), open(os.devnull,"wb") as ready, contextlib.redirect_stdout(io.StringIO()):
    mod.network_loop(Node(),Channel(),dict(fixed=[],network_rmw="rmw_cyclonedds_cpp",heaphook="/hook"),
                     "gateway",ready.fileno())
assert remaining==[0]
print(src.name,"expired retry keys",remaining[0],"relaunch at 0.5s suppressed, at 1s accepted")
