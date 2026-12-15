"""Linux x86-64 guest, AWF ea72f8c9 ioctl ABI. Exercise both command wrappers."""
import ctypes
import errno
import fcntl
import os
from pathlib import Path
from statistics import median
from struct import pack, unpack_from
import time
import subprocess
import sys

assert os.uname().nodename == "agnoguest"
fd = os.open("/dev/agnocast", os.O_RDWR)
sizes = {2: 24, 3: 48, 4: 40, 7: 40, 8: 176, 9: 40}


def call(n, data):
    size = sizes[n]
    assert len(data) <= size
    return fcntl.ioctl(fd, 0xC000A600 | (size << 16) | n, data.ljust(size, b"\0"))


def expect(n, data, code):
    try:
        call(n, data)
    except OSError as exc:
        assert exc.errno == code, exc
    else:
        raise AssertionError(code)


def name(buf):
    return pack("QQ", ctypes.addressof(buf), len(buf.value))


base, = unpack_from("Q", call(2, pack("II", 0, 173)))
node = ctypes.create_string_buffer(b"/probe")
maps = ctypes.create_string_buffer(1024 * 24)
fault = Path("/sys/module/agnocast/parameters/fail_mapping")
if len(sys.argv) > 1:
    topic = ctypes.create_string_buffer(sys.argv[1].encode())
    topic_name = name(topic)
    names = topic_name + name(node)
    pid, = unpack_from("i", call(4, names + pack("I??", 4, False, False)))
    for line in sys.stdin:
        address = base + int(line) * 64
        call(7, topic_name + pack("i4xQ", pid, address))
        print(address, flush=True)
    sys.exit(0)

for op in (8, 9):
    topic = ctypes.create_string_buffer(f"/probe{op}".encode())
    topic_name = name(topic)
    names = topic_name + name(node)
    event = os.eventfd(0)
    sid, = unpack_from("i", call(3, names + pack("I?????i", 4, False, True, op == 9, False, False, event)))
    writer = subprocess.Popen([sys.executable, __file__, topic.value.decode()],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    req = topic_name + pack("i4xQ", sid, ctypes.addressof(maps))
    full = req + pack("I", 1024)
    for i in range(2):
        print(i+1, file=writer.stdin, flush=True)
        address = int(writer.stdout.readline())
        expect(op, req + pack("I", 1025), errno.EINVAL)
        if fault.exists():
            fault.write_text("1")
            if i == 0:
                expect(op, full, errno.ENOMEM)
                fault.write_text("0")
        reply = call(op, full)
        assert unpack_from("Q", reply, 88 if op == 8 else 0)[0] == address
        assert unpack_from("I", reply, 168 if op == 8 else 16)[0] == 1 - i
        if not i:
            assert unpack_from("i", maps.raw)[0] == writer.pid
        assert unpack_from("H" if op == 8 else "Q", call(op, full))[0] == 0
        if fault.exists():
            fault.write_text("0")
    print("probe", op, "fault", fault.exists(), "passed", flush=True)
    if not fault.exists():
        timings = []
        for _ in range(11):
            start = time.perf_counter_ns()
            for _ in range(5000):
                call(op, full)
            timings.append((time.perf_counter_ns() - start) / 5000)
        print("empty", op, "ns", median(timings), timings, flush=True)
    writer.stdin.close()
    assert writer.wait(timeout=3) == 0
