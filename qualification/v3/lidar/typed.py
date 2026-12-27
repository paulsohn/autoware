"""Stage the projection-only diagnostic from the frozen drive and container."""
from pathlib import Path
import shutil

p = Path("scripts/drive.py")
s = p.read_text()
start = s.index("def cloud(msg):")
end = s.index("    xyz = ", start)
s = s[:start]+'''import ctypes as ct

lib = ct.CDLL("/projection/lib/libprojection.so")
callback = ct.CFUNCTYPE(None, ct.c_int64, ct.c_uint32, ct.c_uint32, ct.c_void_p)
lib.start_projection.argtypes = [callback]
lib.start_projection.restype = None
lib.stop_projection.restype = None
lib.projection_matched.restype = ct.c_bool
lib.publish_xyz.argtypes = [ct.c_int64, ct.c_uint32, ct.c_void_p]
lib.publish_xyz.restype = None


@callback
def cloud(key, width, step, address):
    t = time.time_ns()
    data = (ct.c_ubyte * (width * step)).from_address(address)
    assert key not in frames and width
    frames[key] = [t, width, zlib.crc32(data)]
''' + s[end:]
s = s.replace("(msg.width, 3), \"<f4\", msg.data, strides=(msg.point_step, 4)", "(width, 3), \"<f4\", data, strides=(step, 4)")
s = s[:s.index("    projected =")] + """    projected = np.ascontiguousarray(points[idx])
    assert projected.dtype == np.float32
    lib.publish_xyz(key, len(idx), projected.ctypes.data)
""" + s[s.index('    stats["cloud"]'):]
s = s.replace('cluster = node.create_publisher(PointCloud2, "/input", qos_profile_sensor_data)', '''
if mode == "paired" and not os.getenv("CPU_DIAGNOSTIC"):
    os.environ["PROJECTION_VIEW"] = "1"
lib.start_projection(cloud)''')
s = s.replace("pubs = [cluster, ", "pubs = [")
s = s.replace('    (PointCloud2, topic_name, cloud, qos_profile_sensor_data),', '')
s = s.replace('and all(p.get_subscription_count() for p in pubs)', 'and lib.projection_matched() and all(p.get_subscription_count() for p in pubs)')
s = s.replace("    node.destroy_node()", "    lib.stop_projection()\n    node.destroy_node()")
s = s.replace('start("cluster", "build/perception-replay/install/universe_detection_replay/', 'start("cluster", "/projection/')
assert "projection_matched() and" in s and "data, strides=(step" in s
p.write_text(s)
p = Path("container")
p.write_text(p.read_text().replace('-e SYNC_AUDIT', '-v "$PWD/../cluster/install/universe_detection_replay:/projection:ro" -e CPU_DIAGNOSTIC -e SYNC_AUDIT'))
p = Path("bench/road")
p.write_text(p.read_text().replace("export LD_LIBRARY_PATH=", "export LD_LIBRARY_PATH=/projection/lib:"))
p = Path("graph.py")
p.write_text(p.read_text().replace("        counts = re.findall", '''        cluster = (folder/"road/cluster.log").read_text()
        witness = "views=120 cpu=0" if arm=="p5" and not os.getenv("CPU_DIAGNOSTIC") else "views=0 cpu=120"
        require("cluster_input " + witness in cluster, "cluster storage")
        require("projection_input " + witness in folder.with_suffix(".log").read_text(), "projection storage")
        counts = re.findall'''))
