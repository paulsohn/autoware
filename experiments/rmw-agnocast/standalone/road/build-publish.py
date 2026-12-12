"""Build private publishing variants against the verified -O3 dispatch objects."""
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

base = Path("/ws/build/dispatch/pending/baseline")
source = base  # Frozen pre-change sources alongside the baseline library.
build = Path("/ws/build/float-copy-adoption/experiment/build/rmw_agnocast")
target = Path("CMakeFiles/rmw_agnocast.dir")
arm = sys.argv[1]
if arm not in ("trace", "direct", "clean-direct"):
    raise ValueError(arm)
out = Path("/ws/build/road") / arm
out.mkdir(exist_ok=True)
for f in [*source.glob("*.hpp"), *source.glob("*.cpp")]:
    shutil.copyfile(f, out/f.name)


def replace(name, before, after):
    p = out/name
    s = p.read_text()
    assert s.count(before) == 1, before
    p.write_text(s.replace(before, after))


if arm != "clean-direct":
    for name in ("endpoints.cpp", "rmw.cpp"):
        p = out/name
        p.write_text('extern "C" void road_mark(int);\n'+p.read_text())
    replace("rmw.cpp", "Cloud cloud;\n        auto ret = rmw_serialize",
            "Cloud cloud;\n        road_mark(0);\n        auto ret = rmw_serialize")
    replace("rmw.cpp", "if (ret == RMW_RET_OK) ret = rmw_deserialize(&bytes, w.native_ts, &cloud);",
            "road_mark(1); if (ret == RMW_RET_OK) ret = rmw_deserialize(&bytes, w.native_ts, &cloud); road_mark(2);")
    replace("endpoints.cpp", "auto wire = new (loan.get()) HostCloud(cloud);",
            "road_mark(3); auto wire = new (loan.get()) HostCloud(cloud); road_mark(4);")
    replace("endpoints.cpp", "send(std::move(loan));\n}\n\nvoid Writer::destroy",
            "send(std::move(loan)); road_mark(5);\n}\n\nvoid Writer::destroy")
else:
    p = out/"rmw.cpp"
    p.write_text("static inline void road_mark(int) {}\n"+p.read_text())

if arm != "trace":
    replace("rmw.cpp", '#include "host_cloud_view.hpp"',
            '#include "host_cloud_view.hpp"\n' + Path(__file__).with_name("direct.inc").read_text())
    replace("rmw.cpp", "w.publish_cloud(*static_cast<const Cloud *>(msg));",
            """w.publish_cloud(*static_cast<const Cloud *>(msg));
      else if (!static_cast<const sensor_msgs__msg__PointCloud2 *>(msg)->data.is_rosidl_buffer)
        publish_c_cloud(w, *static_cast<const sensor_msgs__msg__PointCloud2 *>(msg));""")

flags = dict(line.split(" = ", 1) for line in (build/target/"flags.make").read_text().splitlines()
             if " = " in line)
args = shlex.split(" ".join(flags[k] for k in ("CXX_DEFINES", "CXX_INCLUDES", "CXX_FLAGS")))
assert "-O3" in args and "-DNDEBUG" in args
link = shlex.split((build/target/"link.txt").read_text())
for i, entry in enumerate(link):
    if entry.endswith(".cpp.o"):
        obj = base/Path(entry).name
        if obj.name in ("rmw.cpp.o", "endpoints.cpp.o"):
            obj = out/obj.name
            subprocess.run([link[0], *args, "-c", obj.with_suffix(""), "-o", obj], cwd=build, check=True)
        link[i] = str(obj)
link = [arg.replace(f"={target}/link.d", f"={out}/link.d") for arg in link]
link[link.index("-o")+1] = str(out/"librmw_agnocast.so")
subprocess.run(link, cwd=build, check=True)
