"""Relink the benchmark overlay with one changed translation unit, in a private directory."""
from pathlib import Path
import shlex
import subprocess

base = Path("/ws/build/gateway-index-lookup")
build = base/"build/rmw_agnocast"
target = build/"CMakeFiles/rmw_agnocast.dir"
src = base/"src/rmw_agnocast"
out = Path("/ws/build/plugin-comparison/bulk")
out.mkdir(exist_ok=True)
s = (src/"rmw.cpp").read_text()
loop = "      for (size_t j = 0; j < n; ++j) {"
assert s.count(loop) == 1
s = s.replace(loop, """      // Generated C++ float arrays and sequences store contiguous float elements.
      if (f.type_id_ == ROS_TYPE_FLOAT && f.get_function && f.get_const_function) {
        if (n) std::memcpy(f.get_function(dst, 0), f.get_const_function(src, 0), n * sizeof(float));
        continue;
      }
""" + loop)
(out/"rmw.cpp").write_text(s)
flags = {}
for line in (target/"flags.make").read_text().splitlines():
    if " = " in line:
        name, value = line.split(" = ", 1)
        flags[name] = shlex.split(value)
link = shlex.split((target/"link.txt").read_text())
obj = out/"rmw.cpp.o"
subprocess.run([link[0], *flags["CXX_DEFINES"], *flags["CXX_INCLUDES"], *flags["CXX_FLAGS"],
                "-I", src, "-c", out/"rmw.cpp", "-o", obj], cwd=build, check=True)
link[link.index("CMakeFiles/rmw_agnocast.dir/rmw.cpp.o")] = str(obj)
link[link.index("-o")+1] = str(out/"librmw_agnocast.so")
link[link.index("--dependency-file=CMakeFiles/rmw_agnocast.dir/link.d")] = "--dependency-file=" + str(out/"link.d")
subprocess.run(link, cwd=build, check=True)
