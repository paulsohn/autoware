"""Prepare private colcon inputs. Leave both checked-out implementations untouched."""
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[4]
out = root / "build/composition/recovery"
audit = Path(__file__).resolve().parent
lib = root / "src/core/agnocast/src/agnocastlib"
rmw = root / "src/rmw_agnocast"
cpp = Path("src/agnocast_publisher.cpp")
submit = "ioctl(agnocast_fd, AGNOCAST_PUBLISH_MSG_CMD, &publish_msg_args)"


def change(path, old, new):
    text = path.read_text()
    assert text.count(old) == 1, old
    path.write_text(text.replace(old, new))


patch = (audit / "report.patch").read_text()
split = patch.index("--- a/src/rmw_agnocast/")
for arm in sys.argv[1:]:
    target = out / arm / "agnocastlib"
    shutil.copytree(lib, target, dirs_exist_ok=True)
    if arm != "original":
        subprocess.run(["patch", "--batch", "-p5"], input=patch[:split],
                       cwd=target.parent, text=True, check=True)
        if arm != "retry":
            shutil.copytree(rmw, target.parent / "rmw_agnocast", dirs_exist_ok=True)
            subprocess.run(["patch", "--batch", "-p2"], input=patch[split:],
                           cwd=target.parent, text=True, check=True)
    if arm == "clean":
        continue
    # Simulate the transport outcome at the submission boundary only.
    change(target / cpp, "  if (" + submit, """  auto submit = [&]() {
    if (fail_count > 0) {
      --fail_count;
      errno = ENOMEM;
      return -1;
    }
    int rc = """ + submit + """;
    if (rc == 0 && fail_count == -1) {
      fail_count = 0;
      errno = EFAULT;
      return -1;
    }
    return rc;
  };
  if (submit()""")
    if arm == "retry":
        change(target / cpp, "if (submit() < 0)",
               "if (submit() < 0 && (errno != ENOMEM || submit() < 0))")
    change(target / cpp, "ioctl_publish_msg_args TypeErasedPublisher::publish_core", """static thread_local int fail_count;
extern "C" void audit_fail_next(int count) { fail_count = count; }

ioctl_publish_msg_args TypeErasedPublisher::publish_core""")
