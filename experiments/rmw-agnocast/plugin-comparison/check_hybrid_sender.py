"""Force every first-write boundary, then overwrite a waiting frame."""
import socket
import struct
import threading
import time

from hybrid_sender import HybridSender

header = struct.Struct("!I")
messages = [b"one", b"replace me", b"latest"]

class SplitWrite:
    def __init__(self, limit):
        self.limit = limit
        self.stream = bytearray()
        self.resume = threading.Event()

    def sendmsg(self, parts, ancillary, flags):
        assert flags == socket.MSG_DONTWAIT
        if self.limit == 0:
            raise BlockingIOError()
        chunk = b"".join(parts)[:self.limit]
        self.stream.extend(chunk)
        return len(chunk)

    def sendall(self, data):
        assert self.resume.wait(1)
        self.stream.extend(data)

for offset in range(8):
    channel = SplitWrite(offset)
    stopped = threading.Event()
    errors = []
    sender = HybridSender(channel, header, stopped, errors.append)
    thread = threading.Thread(target=sender.run)
    thread.start()
    try:
        sender.submit(messages[0], 0)
        if offset < 7:
            sender.submit(messages[1], 1)
            sender.submit(messages[2], 2)
            expected = [messages[0], messages[2]]
        else:
            expected = [messages[0]]
        channel.resume.set()
        limit = time.monotonic() + 1
        while len(sender.sends) < len(expected) and time.monotonic() < limit:
            time.sleep(.001)
        assert not errors
        assert bytes(channel.stream) == b"".join(header.pack(len(m))+m for m in expected)
        assert sender.dropped == (offset < 7)
    finally:
        with sender.changed:
            stopped.set()
            sender.changed.notify()
        thread.join(1)
        assert not thread.is_alive()
print("Verified EAGAIN, offsets 1–6 and full frame; latest waiting payload survives.")
