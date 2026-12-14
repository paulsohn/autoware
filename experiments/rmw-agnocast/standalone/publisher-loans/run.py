import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile

binary = Path(__file__).with_name('benchmark').resolve()
env = dict(os.environ, LD_PRELOAD=os.environ['AGNOCAST_HOOK'], ROS_DISABLE_LOANED_MESSAGES='0')
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['round', 'stream', 'mode', 'frame', 'bytes', 'transfer', 'prepare_ns',
              'publish_call_ns', 'delivery_ns', 'total_ns'])
cases = [('fixed', 'copy'), ('fixed', 'loan'), ('variable', 'copy'), ('variable', 'loan')]
for r in range(4):
    for pos, (stream, mode) in enumerate(cases[r:] + cases[:r]):
        args = [stream, mode, f'/image_{r}_{pos}']
        sink = tempfile.TemporaryFile(mode="w+")
        reader = subprocess.Popen([binary, 'reader', *args], env=env, stdout=sink,
                                  text=True)
        try:
            writer = subprocess.run([binary, 'writer', *args], text=True, stdout=subprocess.PIPE,
                                    env=dict(env, ROS_DISABLE_LOANED_MESSAGES=str(int(mode == 'copy'))),
                                    check=True, timeout=12)
            reader.wait(timeout=10)
            sink.seek(0)
            result = sink.read()
            assert reader.returncode == 0
        finally:
            if reader.poll() is None:
                reader.kill()
                reader.wait()
            sink.close()
        sent = [line.split() for line in writer.stdout.splitlines() if line.startswith('W ')]
        received = [line.split() for line in result.splitlines() if line.startswith('R ')]
        assert len(sent) == len(received) == 240
        previous = 0
        for i, (w, s) in enumerate(zip(sent, received)):
            seq, src, before, ready, end = map(int, w[1:])
            index, dst, entered = map(int, s[1:])
            size = (512 if stream == 'fixed' else [512, 512, 256, 512, 64, 64][i % 6]) * 1024
            expected = mode == 'loan' and size <= previous <= 2 * size
            assert seq == i == index and entered >= ready
            assert (src == dst) == expected, (args, i, src, dst)
            out.writerow([r + 1, stream, mode, i, size, int(expected), ready - before,
                          end - ready, entered - ready, entered - before])
            previous = size
        sys.stdout.flush()
