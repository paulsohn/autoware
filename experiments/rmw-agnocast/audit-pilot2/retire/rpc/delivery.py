"""Hold the client before the server sends, then vary the point of service destruction."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

exe = Path(sys.argv[1]).resolve()
env = dict(os.environ, ROS_DOMAIN_ID="89", RMW_IMPLEMENTATION="rmw_agnocast",
           LD_PRELOAD="/hook/libagnocast_heaphook.so")
for mode in ("retained", "admitted", "removed", "delayed"):
    for trial in range(10):
        with tempfile.TemporaryDirectory() as tmp:
            def wait(name):
                deadline = time.monotonic() + 4
                while not (Path(tmp) / name).exists():
                    if time.monotonic() > deadline:
                        raise TimeoutError((name, server.poll(), client.poll()))
                    time.sleep(.001)

            server, client = [subprocess.Popen([exe, role, mode], env=env, cwd=tmp)
                              for role in ("sender", "receiver")]
            try:
                wait("request")
                client.send_signal(signal.SIGSTOP)
                _, status = os.waitpid(client.pid, os.WUNTRACED)
                assert os.WIFSTOPPED(status)
                (Path(tmp) / "send").touch()
                wait("removed" if mode in ("removed", "delayed") else "sent")
                client.send_signal(signal.SIGCONT)
                rc = client.wait(timeout=5)
                wait("removed")
                (Path(tmp) / "done").touch()
                assert server.wait(timeout=3) == 0
                notified = (Path(tmp) / "notification").exists()
                print(mode, trial, "client", rc, "notified", notified, flush=True)
                assert rc == 0 or (mode in ("removed", "delayed") and rc == 4 and not notified)
            finally:
                for child in (client, server):
                    if child.poll() is None:
                        child.kill()
                    child.wait()
