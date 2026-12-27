"""Coordinate ordinary IPC ports with one subscriber slot and no history."""
import subprocess
import time


def expect(child, reply, command=None):
    if command is not None:
        print(command, file=child.stdin, flush=True)
    actual = child.stdout.readline().strip()
    if actual != reply:
        raise RuntimeError((child.args, command, reply, actual, child.poll()))


def start(role):
    child = subprocess.Popen(["install/loan_replay/bin/port", role],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    expect(child, "ready")
    return child


def stop(child, abrupt=False):
    if abrupt:
        print("exit", file=child.stdin, flush=True)
    child.stdin.close()
    rc = child.wait(timeout=5)
    if rc != (42 if abrupt else 0):
        raise RuntimeError((child.args, rc))


writer = start("writer")
for seq in range(1, 25):
    reader = start("reader")
    expect(writer, "count 1", "count")
    expect(writer, "sent 1", f"send {seq}")
    if seq % 3:
        expect(reader, f"held {seq}", "take")
    if seq % 3 == 1:
        expect(reader, f"released {seq}", "release")
        stop(reader)
        mode = "returned"
    else:
        stop(reader, abrupt=True)
        mode = "held" if seq % 3 else "queued"
        if seq == 2:
            time.sleep(1)
        expect(writer, "refreshed", "refresh")
        expect(writer, "count 1", "count")
        if seq % 6 in (2, 3):
            expect(writer, "clean 1 0", "clean")
            mode += "-explicit"
        else:
            helper = start("node")
            expect(writer, "count 0", "count")
            stop(helper)
            mode += "-new-node"
        expect(writer, "clean 0 0", "clean")
    expect(writer, "count 0", "count")
    # In alternate blocks let the writer discover the replacement directly
    # on send, without observing an empty slot in update_connections().
    if (seq - 1) // 6 % 2 == 0:
        expect(writer, "refreshed", "refresh")
        mode += "-refresh"
    else:
        mode += "-replace"
    print(seq, mode, "passed")

# Replace the sole writer while its previous sample remains in the reader.
reader = start("reader")
expect(writer, "sent 1", "send 25")
expect(reader, "held 25", "take")
stop(writer, abrupt=True)
writer = start("writer")
expect(writer, "sent 1", "send 26")
expect(reader, "both 25 26", "overlap")
expect(reader, "retained 26", "release-old")
# Exercise the new publisher's pool while sample 26 remains borrowed.
for seq in range(27, 43):
    expect(writer, "sent 1", f"send {seq}")
expect(reader, "checked 26", "check")
expect(reader, "held 42", "take")
expect(reader, "released 42", "release")
stop(reader)
stop(writer)
print("writer restart and retained sample passed")
