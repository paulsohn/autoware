"""Exercise orderly stream close and invalid frames independently of graph discovery."""
import os
from pathlib import Path
import select
import socket
import struct
import subprocess

worker = Path(os.environ.get("BENCH_DESTINATION_WORKER", "/ws/build/plugin-comparison/export_destination"))
for name, frame, expected in (
        ("boundary close", b"", 0), ("partial header", b"\x00\x01", 1),
        ("zero length", struct.pack("!I", 0), 1),
        ("oversize", struct.pack("!I", 64*1024*1024 + 1), 1),
        ("partial payload", struct.pack("!I", 128) + b"123", 1)):
    r, w = os.pipe()
    local, peer = socket.socketpair()
    with local, peer:
        process = subprocess.Popen([worker, "sensor_msgs/msg/LaserScan", "/frame_check", "10",
                                    "reliable", "always"], stdin=peer, pass_fds=(w,),
                                   env=dict(os.environ, RMW_AGNOCAST_ENDPOINT_READY_FD=str(w),
                                            RMW_IMPLEMENTATION="rmw_cyclonedds_cpp"))
        os.close(w)
        try:
            assert select.select([r],[],[],5)[0] and os.read(r,1)==b"+", name
            local.sendall(frame)
            local.shutdown(socket.SHUT_WR)
            assert process.wait(timeout=5)==expected, name
        finally:
            os.close(r)
            if process.poll() is None:
                process.kill()
                process.wait()
    print("verified", name)
