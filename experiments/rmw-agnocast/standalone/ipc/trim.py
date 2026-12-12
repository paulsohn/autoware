"""Trim a disposable copy of the pre-extraction sources for the build-only comparison."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
if not root.resolve().is_relative_to(Path("build/ipc-stage/A").resolve()):
    raise ValueError("expected an isolated Stage A source tree")

dependencies = {
    "rclcpp_components", "glog", "message_filters", "tf2", "tf2_ros", "tf2_msgs",
    "geometry_msgs", "diagnostic_msgs", "diagnostic_updater",
}
cmake = root / "CMakeLists.txt"
text = cmake.read_text()
# The frozen revision also defines native containers and native-only tests.
text = text[:text.index("add_executable(agnocast_component_container ")] + text[text.index("install(TARGETS agnocast\n"):]
text = text[:text.index("if(BUILD_TESTING)")] + text[text.index("ament_export_targets"):]
text = text.replace(" message_filters tf2 tf2_ros tf2_msgs geometry_msgs diagnostic_msgs diagnostic_updater)", ")")
skip = {f"find_package({dep} REQUIRED)" for dep in dependencies}
skip.update("${" + dep + "_TARGETS}" for dep in dependencies)
cmake.write_text("".join(
    line for line in text.splitlines(True)
    if not line.startswith(("  src/node/tf2/", "  src/node/diagnostic_updater/"))
    and line.strip() not in skip
))
manifest = root / "package.xml"
manifest.write_text("".join(
    line for line in manifest.read_text().splitlines(True)
    if not any(f">{dep}<" in line for dep in dependencies | {"libgoogle-glog-dev"})
))
header = root / "include/agnocast/agnocast.hpp"
header.write_text("".join(
    line for line in header.read_text().splitlines(True) if "message_filters/" not in line
))
