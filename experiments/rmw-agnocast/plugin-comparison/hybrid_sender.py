"""Experimental export sender. One active frame and one replaceable waiting frame."""
import socket
import threading
import time


class HybridSender:
    def __init__(self, channel, header, stopping, on_error):
        self.channel = channel
        self.header = header
        self.stopping = stopping
        self.on_error = on_error
        self.changed = threading.Condition()
        self.active = None
        self.pending = None
        self.dropped = self.full = self.partial = self.blocked = 0
        self.sends = []
        self.bytes = 0
        self.attempt_ns = []

    def submit(self, data, sequence):
        with self.changed:
            if self.active is not None:
                self.dropped += self.pending is not None
                self.pending = (data, sequence)
                return
            before = time.monotonic_ns()
            header = self.header.pack(len(data))
            try:
                sent = self.channel.sendmsg([header, data], [], socket.MSG_DONTWAIT)
            except BlockingIOError:
                sent = 0
            elapsed = time.monotonic_ns() - before
            self.attempt_ns.append(elapsed)
            if sent == len(header) + len(data):
                self.full += 1
                self.sends.append((sequence, elapsed))
                self.bytes += len(data)
                return
            self.partial += sent > 0
            self.blocked += sent == 0
            self.active = (data, sequence, sent, before)
            self.changed.notify()

    def run(self):
        try:
            while True:
                with self.changed:
                    self.changed.wait_for(lambda: self.active is not None or self.stopping.is_set())
                    if self.stopping.is_set():
                        return
                    data, sequence, offset, before = self.active
                header = self.header.pack(len(data))
                if offset < len(header):
                    self.channel.sendall(header[offset:])
                self.channel.sendall(memoryview(data)[max(0, offset - len(header)):])
                with self.changed:
                    self.sends.append((sequence, time.monotonic_ns() - before))
                    self.bytes += len(data)
                    if self.pending is None:
                        self.active = None
                    else:
                        data, sequence = self.pending
                        self.pending = None
                        self.active = (data, sequence, 0, time.monotonic_ns())
        except OSError as exc:
            if not self.stopping.is_set():
                self.on_error(exc)
