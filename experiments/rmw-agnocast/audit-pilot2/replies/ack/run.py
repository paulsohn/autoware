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
for mode in ("resume", "wrong", "gone"):
    for trial in range(5):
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
                assert os.WIFSTOPPED(os.waitpid(client.pid, os.WUNTRACED)[1])
                (Path(tmp) / "send").touch()
                wait("sent")
                if mode == "gone":
                    client.kill()
                else:
                    time.sleep(.8)
                    client.send_signal(signal.SIGCONT)
                assert server.wait(timeout=4) == 0
                assert client.wait(timeout=4) == (-signal.SIGKILL if mode == "gone" else 0)
                flags = [name for name in ("confirmed", "unknown", "taken", "ignored")
                         if (Path(tmp) / name).exists()]
                print(mode, trial, *flags, flush=True)
                assert flags == {"resume": ["confirmed", "taken"],
                                 "wrong": ["unknown", "taken", "ignored"],
                                 "gone": ["unknown"]}[mode]
            finally:
                for child in (client, server):
                    if child.poll() is None:
                        child.kill()
                    child.wait()
