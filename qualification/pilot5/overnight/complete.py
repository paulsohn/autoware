"""Run from the frozen stage9 directory with the original campaign and a new output path."""
from pathlib import Path
import os
import sys

sys.path.insert(0, str(Path.cwd()))
import stage9 as s

original, out = map(Path, sys.argv[1:])
monitor = s.Monitor(True)


def trial(folder, arm, case, timeout=None):
    if (out/'STOP').exists():
        raise InterruptedError
    monitor.check(host)
    print(s.time.strftime('%FT%T'), folder, arm, timeout, flush=True)
    command = 'container'
    if timeout and timeout != 50:
        command = str(out/f'container-{timeout}')
    with (folder/f'{arm}.log').open('w') as log:
        child = s.subprocess.Popen(['bash', command, arm, case, str(folder/arm), '60'],
                                   stdout=log, stderr=s.subprocess.STDOUT)
        try:
            while child.poll() is None:
                try:
                    child.wait(3)
                except s.subprocess.TimeoutExpired:
                    monitor.check(host)
        finally:
            child.wait()
    monitor.check(host)
    s.require(s.read('/sys/module/agnocast/refcnt') == '0', 'driver busy')
    try:
        s.require(child.returncode == 0, log.name)
        record = s.metrics(folder/arm, arm, case, 60)
    except (RuntimeError, ValueError, KeyError, IndexError, OSError) as error:
        print('FAILED', log.name, error, flush=True)
        (folder/f'{arm}.failure').write_text(str(error))
        return None
    for bag in (folder/arm).rglob('*.mcap'):
        bag.unlink()
    return record


def experiment():
    s.verify()
    s.require((original/'inputs.sha256').read_bytes() == Path('inputs.sha256').read_bytes(), 'manifest')
    failed = sorted(p.parent.name for p in original.glob('*/failure'))
    passed = list(original.glob('*/validated.json'))
    s.require(len(failed)==15 and len(passed)==171, 'unexpected campaign')
    for ms in (1,10):
        bench = out/f'bench-{ms}'
        s.shutil.copytree('bench', bench)
        path = bench/'compose.py'
        source = path.read_text()
        marker = "[program, '--ros-args',"
        s.require(source.count(marker)==1, 'unexpected compose fixture')
        path.write_text(source.replace(marker, marker+f" '-p', 'get_next_timeout_ms:={ms}',"))
        (out/f'container-{ms}').write_text(
            Path('container').read_text().replace('$PWD/bench:', f'$PWD/{bench}:'))
    samples = {1:[],10:[]}
    for i, order in enumerate(((10,1,50),(50,1,10),(1,10),(10,1))):
        for ms in order:
            folder = out/f'probe-{i}-{ms}'
            folder.mkdir()
            result = trial(folder, 'native', 'cloud-single-50-plain', ms)
            source = folder/'native/cloud/separate/source.csv'
            if source.exists():
                rows = s.rows(source)
                if len(rows)==60:
                    hz = 49e9/(int(rows[-1]['ready_ns'])-int(rows[10]['ready_ns']))
                    print('timeout_ms',ms,'Hz',round(hz,3),flush=True)
            if result:
                (folder/'probe.json').write_text(s.json.dumps(result))
                if ms in samples:
                    samples[ms].append(result['metrics']['separate/reader/ready'][2])
    valid = [ms for ms, values in samples.items() if len(values)==4]
    s.require(valid, 'no qualifying timeout')
    best = min(s.st.median(samples[ms]) for ms in valid)
    chosen = max(ms for ms in valid if s.st.median(samples[ms]) <= best*1.20)
    print('Selected native timeout (ms)',chosen,samples,flush=True)
    (out/'timeout_ms').write_text(str(chosen))
    for source in passed:
        folder = out/source.parent.name
        folder.mkdir()
        s.shutil.copyfile(source, folder/'validated.json')
    misses = []
    for name in failed:
        index, case = name.split('-',1)
        folder = out/name
        folder.mkdir()
        results = {}
        for arm in s.ORDERS[int(index)]:
            if arm=='native' and case.startswith('road'):
                continue
            ms = chosen if arm=='native' else None
            result = trial(folder, arm, case, ms)
            if result:
                results[arm] = result
            else:
                misses.append((name, arm))
        data = dict(case=case, round=int(index), results=results,
                    native_timeout_ms=chosen if case.startswith('cloud') else None)
        (folder/'attempt.json').write_text(s.json.dumps(data))
        if len(results)==(4 if case.startswith('road') else 5):
            (folder/'validated.json').write_text(s.json.dumps(data))
    s.verify()
    s.summarize(out)
    print('Validated blocks',len(list(out.glob('*/validated.json'))),'misses',misses)
    return 'INCOMPLETE' if misses else 'COMPLETE'


with open('../qualification.lock','a') as lock, (out/'host').open('a') as host:
    s.fcntl.flock(lock,s.fcntl.LOCK_EX|s.fcntl.LOCK_NB)
    status = out/'status'
    status.write_text('RUNNING')
    try:
        final = experiment()
    except BaseException:
        status.write_text('INTERRUPTED')
        raise
    status.write_text(final)
