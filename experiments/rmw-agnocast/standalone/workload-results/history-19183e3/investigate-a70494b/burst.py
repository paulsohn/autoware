"""Send two groups in per-sensor order. Encode sensor and group in width and x."""
import struct
import time
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2, PointField

rclpy.init()
node = rclpy.create_node("burst_source")
received = []


def consume(msg):
    tags = sorted(set(int(x[0]) for x in struct.iter_unpack("<fffBBH", msg.data)))
    received.append((msg.header.stamp.sec*10**9+msg.header.stamp.nanosec, tags))


sub = node.create_subscription(PointCloud2, "/output", consume, qos_profile_sensor_data)
pubs = [node.create_publisher(PointCloud2, "/sync/"+name, qos_profile_sensor_data)
        for name in ("left", "right", "top")]
deadline = time.monotonic()+5
while not (sub.get_publisher_count() and all(p.get_subscription_count() for p in pubs)):
    assert time.monotonic()<deadline, "matching"
    rclpy.spin_once(node, timeout_sec=.01)
time.sleep(.25)
fields = [PointField(name=k, offset=o, datatype=t, count=1) for k,o,t in
          (("x",0,7),("y",4,7),("z",8,7),("intensity",12,2),("return_type",13,2),("channel",14,4))]
for case, order in [("ordered",[0,1,2,3,4,5]), ("overlap",[0,3,1,2,4,5])]:
    for trial in range(10):
        received.clear()
        origin = time.time_ns()-100000000
        stamps = [origin, origin+88540270]
        for index in order:
            msg = PointCloud2(height=1,width=1,point_step=16,row_step=16,is_dense=True,fields=fields)
            msg.header.frame_id = "base_link"
            msg.header.stamp.sec, msg.header.stamp.nanosec = divmod(stamps[index//3],10**9)
            msg.data = struct.pack("<fffBBH",index+1,1.,1.,0,1,1)
            pubs[index%3].publish(msg)
            time.sleep(.004)
        until = time.monotonic()+.15
        while len(received)<2 and time.monotonic()<until:
            rclpy.spin_once(node,timeout_sec=.01)
        assert len(received)==2, received
        result = [(stamps.index(t),v) for t,v in received]
        assert sorted(v for _,tags in result for v in tags)==list(range(1,7)), result
        print(case,trial,result,flush=True)
        time.sleep(.085)
node.destroy_node()
rclpy.shutdown()
