"""Build separate transport libraries with controlled failures at final release."""
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[4]
out = root / "build/composition/release"
lib = root / "src/core/agnocast/src/agnocastlib"
rmw = root / "src/rmw_agnocast"
call = "ioctl(agnocast_fd, AGNOCAST_RELEASE_SUB_REF_CMD, &entry_args)"
for arm in sys.argv[1:]:
    dest = out / arm / "agnocastlib"
    shutil.copytree(lib, dest, dirs_exist_ok=True)
    p = dest / "src/agnocast_smart_pointer.cpp"
    s = p.read_text()
    if arm in ("stop", "clean"):
        shutil.copytree(rmw, dest.parent / "rmw_agnocast", dirs_exist_ok=True)
        subprocess.run(
            ["git", "apply", "-p5", "--directory", str(dest.parent.relative_to(root)),
             str(Path(__file__).with_name("stop.patch").resolve())],
            cwd=root, check=True,
        )
        s = p.read_text()
    elif arm != "original":
        retry = arm != "log"
        new = "  if (" + call + " < 0) {\n"
        if retry:
            new += "    if (errno == EFAULT && " + call + " == 0) return;\n"
        new += "    const int error = errno;\n"
        new += """    RCUTILS_LOG_ERROR_NAMED(logger, "subscriber release failed: %s", strerror(error));
  }
}

}  // namespace agnocast
"""
        s = s[:s.index("  if (" + call)] + new
    if arm != "clean":
        s = s.replace(call, "release()")
        s = s.replace("void release_subscriber_reference(", """static thread_local int remaining;
extern "C" void audit_release_error(int count) { remaining = count; }

void release_subscriber_reference(""")
        s = s.replace("  if (release()", """  auto release = [&]() {
    if (remaining != 0) {
      errno = remaining > 0 ? EFAULT : EINVAL;
      --remaining;
      return -1;
    }
    return """ + call + """;
  };
  if (release()""")
    p.write_text(s)
