"""Count scheduler activity of unrelated waiters when one ordinary reader is busy."""
import os, threading, time
from pathlib import Path
import rclpy
from rclpy.executors import SingleThreadedExecutor, _rclpy
import sys
raw = sys.argv[1] == "raw"
from std_msgs.msg import Int32

rclpy.init()
assert os.environ['PATH_BENCH_EXPECT_RMW'] in Path('/proc/self/maps').read_text()
n=20
nodes=[rclpy.create_node(f'wake_{i}',start_parameter_services=False,enable_rosout=False) for i in range(n)]
events=[threading.Event() for _ in nodes]
counts=[0]*n
def received(i):
    def callback(msg):
        assert counts[i]==msg.data
        counts[i]+=1
        events[i].set()
    return callback
def wait_reader(sub, i):
    ws = _rclpy.WaitSet(1, 0, 0, 0, 0, 0, nodes[i].context.handle)
    for _ in range(502 if i == 0 else 2):
        ws.clear_entities()
        ws.add_subscription(sub.handle)
        ws.wait(10000000000)
        assert sub.handle.pointer in ws.get_ready_entities("subscription")
        received(i)(sub.handle.take_message(Int32, False)[0])

executors=[]
threads=[]
pubs=[]
for i,node in enumerate(nodes):
    sub=node.create_subscription(Int32,f'/wake_{i}',received(i),10)
    pubs.append(node.create_publisher(Int32,f'/wake_{i}',10))
    ex=SingleThreadedExecutor()
    ex.add_node(node)
    executors.append(ex)
    threads.append(threading.Thread(target=wait_reader, args=(sub, i),daemon=True) if raw else threading.Thread(target=ex.spin,daemon=True))
    threads[-1].start()
def send(i):
    events[i].clear()
    pubs[i].publish(Int32(data=counts[i]))
    assert events[i].wait(1), i
def snapshot():
    return [tuple(map(int,Path(f'/proc/self/task/{t.native_id}/schedstat').read_text().split())) for t in threads]
for i in range(n):send(i)
time.sleep(.25)
a=snapshot()
for i in range(500):
    send(0)
    time.sleep(.003)
b=snapshot()
assert counts==[501]+[1]*(n-1)
for i in range(n):send(i)
assert counts==[502]+[2]*(n-1)
print(os.environ['PATH_BENCH_EXPECT_RMW'], 'idle schedules',sum(y[2]-x[2] for x,y in zip(a[1:],b[1:])), 'idle CPU ms',round(sum(y[0]-x[0] for x,y in zip(a[1:],b[1:]))/1e6,2), 'active schedules',b[0][2]-a[0][2],flush=True)
for ex in executors: ex.shutdown()
for t in threads:
    t.join(2)
    assert not t.is_alive()

rclpy.shutdown()
