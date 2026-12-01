"""Trace blocked socket writes. The inline variant performs the same send in the source callback."""
from pathlib import Path
import shutil
import sys
b=Path(sys.argv[1])
src=b/"cpp-destination"
for arm in ("queued","inline","hybrid","gather"):
    dest=b/("recorder-"+arm)
    dest.mkdir(exist_ok=True)
    s=(src/"topic_gateway").read_text()
    def change(old,new):
        global s
        assert s.count(old)==1
        s=s.replace(old,new)
    change("        channel.sendall(HEADER.pack(len(data)))","        before = time.monotonic_ns()\n        channel.sendall(HEADER.pack(len(data)))")
    change("        byte_count += len(data)","        sends.append((taken, time.monotonic_ns()-before))\n        byte_count += len(data)")
    change("    pending = None\n","    sends = []\n    pending = None\n")
    change('            print(f"export overwritten=', '            print("socket_writes_ns", sends, flush=True)\n            print(f"export overwritten=')
    if arm=="gather":
        change("        channel.sendall(HEADER.pack(len(data)))\n        channel.sendall(data)", """        header = HEADER.pack(len(data))
        sent = channel.sendmsg([header, data])
        if sent < len(header):
            channel.sendall(header[sent:])
        if sent < len(header) + len(data):
            channel.sendall(memoryview(data)[max(0, sent - len(header)):])""")
    if arm=="inline":
        change("        if not exporting:\n            transmit(data)", "        if True:\n            transmit(data)")
        change("                thread = threading.Thread(target=send_pending)\n                thread.start()", "                # Inline experiment uses the subscription callback for socket writes.")
    if arm=="hybrid":
        shutil.copyfile(Path(__file__).with_name("hybrid_sender.py"), dest/"hybrid_sender.py")
        begin=s.index("        # Keep the most recent waiting cloud")
        end=s.index("    def activate(",begin)
        s=s[:begin]+"""        sender.submit(data, taken)

    def socket_error(exc):
        errors.append(exc)
        guard.trigger()

    from hybrid_sender import HybridSender
    sender = HybridSender(channel, HEADER, stopping, socket_error)

"""+s[end:]
        change("target=send_pending", "target=sender.run")
        change("        channel.shutdown", "        with sender.changed:\n            sender.changed.notify_all()\n        channel.shutdown")
        change('        print(f"stats role=', """        if exporting:
            sends, dropped = sender.sends, sender.dropped
            count, byte_count = len(sends), sender.bytes
            print("fast_send",sender.full,sender.partial,sender.blocked,"max_attempt_ns",max(sender.attempt_ns,default=0),flush=True)
        print(f"stats role=""")
    exe=dest/"topic_gateway"
    exe.write_text(s)
    exe.chmod(0o755)
    for module in ("gateway_config.py","gateway_discovery.py"): shutil.copyfile(src/module,dest/module)
