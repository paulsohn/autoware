"""Stage the two review patches in isolated colcon trees."""
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parents[4]
base = root / "src/core/agnocast/src/agnocastlib"
for arm in ("stop", "isolate"):
    dest = root / "build/composition/mapping" / arm / "agnocastlib"
    shutil.copytree(base, dest, dirs_exist_ok=True)
    patch = Path(__file__).with_name(arm + ".patch")
    subprocess.run(["patch", "--batch", "-p5"], input=patch.read_bytes(),
                   cwd=dest.parent, check=True)
