"""Resume the client at a controlled point relative to service teardown."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

exe = Path(sys.argv[1]).resolve()
env = dict(os.environ, LD_PRELOAD="/hook/libagnocast_heaphook.so")
for mode, delay in (("admitted", 0), ("removed", 0), ("removed", 200),
                    ("removed", 800), ("exit", 0)):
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
                _, status = os.waitpid(client.pid, os.WUNTRACED)
                assert os.WIFSTOPPED(status)
                (Path(tmp) / "send").touch()
                wait("sent" if mode == "admitted" else "removed")
                if mode == "exit":
                    assert server.wait(timeout=3) == 0
                time.sleep(delay / 1000)
                client.send_signal(signal.SIGCONT)
                rc = client.wait(timeout=5)
                wait("removed")
                (Path(tmp) / "done").touch()
                assert server.wait(timeout=3) == 0
                notified = (Path(tmp) / "notification").exists()
                print(env["REPLY_ARM"], mode, delay, trial, "client", rc, "notified", notified, flush=True)
                assert (rc == 0 and notified) or (mode != "admitted" and rc == 4 and not notified)
            finally:
                for child in (client, server):
                    if child.poll() is None:
                        child.kill()
                    child.wait()
