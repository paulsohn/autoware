from pathlib import Path

root = Path('build/early/generic')
d = root/'road-wake-990eb5c'
h = root/'qualify-990eb5c'
s = (root/'compareB/adopt.py').read_text().replace('here = Path(__file__).resolve().parent','here = Path("build/early/generic/compareB").resolve()')
s = s.replace('    cluster_start = cluster_cpu()', '''    def snapshot():
        result = {}
        for task in Path('/proc').glob('[0-9]*/task/[0-9]*'):
            try:
                fields = dict(line.split(':',1) for line in (task/'status').read_text().splitlines())
                runtime, delay, switches = map(int,(task/'schedstat').read_text().split())
                result[task.name] = [fields['Tgid'].strip(), fields['Name'].strip(),runtime,delay,switches,
                    int(fields['voluntary_ctxt_switches']), int(fields['nonvoluntary_ctxt_switches'])]
            except (OSError, ValueError):
                continue
        return result
    before = snapshot()
    cluster_start = cluster_cpu()''')
s = s.replace('    used = cpu()-initial','''    used = cpu()-initial
    after = snapshot()
    (out/'threads.json').write_text(json.dumps([before,after]))''')
(d/'drive.py').write_text(s)
s = (h/'road.sh').read_text().replace('qualify-990eb5c',d.name).replace('compareB/adopt.py',d.name+'/drive.py')
s = s.replace('      exec python3', '''      export BENCH_STATS="/ws/$1/readers.csv"
      exec python3''')
(d/'road.sh').write_text(s)
(d/'road-runtime.sh').write_text((h/'road-runtime.sh').read_text().replace('qualify-990eb5c',d.name))
