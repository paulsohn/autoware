"""Kill only a child holding an active endpoint and verify its peer's cleanup."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

exe = Path("disclosure/install/exit_audit/bin/exit_probe").resolve()
env = dict(os.environ, LD_PRELOAD=os.environ["TEST_HEAPHOOK"])
for role in ("reader", "writer"):
    for i in range(20):
        root = Path(sys.argv[1]) / f"{role}-{i}"
        root.mkdir()
        pair = {}
        try:
            for child in ("reader", "writer"):
                pair[child] = subprocess.Popen([exe, child, role, str(i+1)], env=env, cwd=root)
            end = time.monotonic()+6
            while not (root/"kill").exists():
                assert all(p.poll() is None for p in pair.values()), pair
                assert time.monotonic()<end
                time.sleep(.005)
            victim = pair[role]
            victim.kill()
            assert victim.wait(timeout=2) == -signal.SIGKILL
            (root/"dead").touch()
            survivor = pair["writer" if role == "reader" else "reader"]
            assert survivor.wait(timeout=7) == 0, survivor.returncode
            assert (root/"clean").exists()
            print(role, i+1, "clean", flush=True)
        finally:
            for p in pair.values():
                if p.poll() is None:
                    p.kill()
                p.wait()
