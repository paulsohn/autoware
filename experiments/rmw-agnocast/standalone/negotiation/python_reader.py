import pathlib
import time
import rclpy
from visualization_msgs.msg import MarkerArray

rclpy.init()
node = rclpy.create_node('buffer_python')
pub = node.create_publisher(MarkerArray, '/mixed/echo', 4)
seen = []

def receive(batch):
    seq = [1, 2, 2][len(seen)]
    assert len(batch.markers) == seq
    m = batch.markers[-1]
    assert m.id == seq and m.header.frame_id == 'frame_with_non_inline_storage'
    assert len(m.texture.data) == 1048576
    assert m.texture.data[0] == seq and m.texture.data[-1] == 42
    assert list(m.mesh_file.data) == [5, 6, 7]
    seen.append(seq)
    if len(seen) == 2:
        pub.publish(batch)

sub = node.create_subscription(MarkerArray, '/mixed', receive, 4)
pathlib.Path('ready').touch()
end = time.monotonic() + 8
while len(seen) < 3 and time.monotonic() < end:
    rclpy.spin_once(node, timeout_sec=0.1)
assert seen == [1, 2, 2], seen
print('validated C++ to Python, Python to C++, serialized to Python', seen)
pathlib.Path('done').touch()
node.destroy_node()
rclpy.shutdown()
