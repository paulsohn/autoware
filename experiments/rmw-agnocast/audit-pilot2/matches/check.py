import os
import subprocess
import sys

arm = sys.argv[1]
prefix = "candidate" if arm == "candidate" else "match-retry"
for role in ["normal"] + ["limited"] * 5:
    env = dict(os.environ, LD_PRELOAD="/hook/libagnocast_heaphook.so")

    def start(mode):
        child = subprocess.Popen(["matches/install/matches_audit/bin/matches_check", prefix, mode],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
        assert child.stdout.readline().strip() == "ready"
        return child

    def step(child):
        print(1, file=child.stdin, flush=True)
        return child.stdout.readline().strip()

    peer = start("peer")
    observer = start(role)
    assert step(peer) == "joined"
    first = step(observer)
    assert step(peer) == "changed"
    second = step(observer)
    print(0, file=peer.stdin, flush=True)
    assert observer.wait(timeout=5) == 0 and peer.wait(timeout=5) == 0
    print(arm, role, "before", first, "after", second, flush=True)
    assert second == "1 1"
    assert first == ("1 0" if role == "limited" and arm in ("original", "once") else "1 1")
