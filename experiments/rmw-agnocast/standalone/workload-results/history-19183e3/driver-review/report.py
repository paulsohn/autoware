from pathlib import Path
from statistics import median

root = Path(__file__).parent
drivers = ['stockvm', 'vm', 'id-vm']
rows = {}
for driver in drivers:
    for block in range(1, 7):
        lines = (root / f'{block}-{driver}.txt').read_text().splitlines()
        assert len(lines) == 8 and lines[6] == 'END 0'
        values = {}
        for line in lines[:6]:
            _, mode, count, *fields = line.split()
            assert count == ('n=30000' if mode.startswith('loop') else 'n=1500')
            for field in fields:
                key, numbers = field.split('=')
                for label, number in zip(['50','95'] if key != 'cpu' else [''], numbers.split(',')):
                    values[mode+'_'+key+label] = int(number)
        for n in ['1', '4']:
            values['ipc'+n+'_cpu'] = values['sink'+n+'_cpu'] + values['source'+n+'_cpu']
        for k, v in values.items():
            rows.setdefault(k, {}).setdefault(driver, []).append(v)
print('metric stock history recycled paired_delta_ns(history-stock,recycled-history,recycled-stock) positive_blocks')
for key, row in sorted(rows.items()):
    samples = [row[d] for d in drivers]
    diff = [[b-a for a,b in zip(xs,ys)] for xs,ys in ( (samples[0], samples[1]), (samples[1], samples[2]), (samples[0], samples[2]) )]
    print(key, *map(median,samples), *map(median,diff),
          *(sum(x>0 for x in column) for column in diff))
