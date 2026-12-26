"""Reuse the frozen 60-frame payload validator with just Path and Image selected."""
import sys
from pathlib import Path
mode, name = sys.argv[1:]
logs = Path('/out') / name
logs.mkdir()
source = Path('/probe/measure.py').read_text()
marker = 'if mode=="smoke" and arm in ("base", "route"):'
assert source.count(marker) == 1
source = source.split(marker)[0].replace('/logs/', str(logs)+'/')
sys.argv[1:] = ['route' if mode == 'pilot' else 'cyclone','measure']
exec(compile(source, '/probe/measure.py', 'exec'))
traffic = Path('/sys/class/net/lo/statistics/tx_bytes')
for kind, size, option in [('path',512,''), ('image',4194304,''), ('image',4194304,'View')]:
    if option and arm != 'route':
        continue
    begin = int(traffic.read_text())
    run(kind, size, 50, option)
    delta = int(traffic.read_text()) - begin
    case = f'{kind}{option}-{size}-50'
    assert 'PSMX ' not in (logs/(case+'.log')).read_text()
    with (logs/'network.csv').open('a') as network:
        print(case,delta,sep=',',file=network)
    amount = 60 * (77852 if kind=='path' else 4194352)
    if arm == 'cyclone':
        assert (delta < .30 * amount if name.endswith('-iox') else delta >= amount), (case,delta)
