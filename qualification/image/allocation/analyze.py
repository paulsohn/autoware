"""Check release order, then rescore earlier quiet runs without new launches."""
import csv
import statistics as st
from itertools import groupby
from pathlib import Path

here = Path(__file__).resolve().parent
keys = ('trial', 'depth', 'hold', 'arm')
with (here / 'counts.csv').open() as stream:
    for key, group in groupby(csv.DictReader(stream), lambda r: tuple(r[k] for k in keys)):
        trial, depth, hold, arm = key
        rows = list(group)
        lag = max(int(depth), 1 + int(hold))
        assert [int(r['frame']) for r in rows] == list(range(60))
        assert all(r['released'] == ('' if i < lag else str(i - lag))
                   for i, r in enumerate(rows)), key
        assert all(int(r['live']) == min(i + 1, lag) for i, r in enumerate(rows))
        last = max(i for i, r in enumerate(rows)
                   if sum(int(r[s + '_faults']) for s in ('borrow', 'fill', 'publish')) >= 512)
        print(key, 'live', lag, 'pages', sum(int(r['pages_new']) for r in rows),
              'last large fault burst', last)

with (here / 'sensitivity.csv').open('w') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(['policy', 'hz', 'first_frame', 'pairs', 'delivery50_ratio',
                     'delivery95_ratio', 'prep95_ratio', 'total95_ratio'])
    for policy in ('auto', 'fixed'):
        root = here.parents[2] / 'build/image' / ('traffic-' + policy)
        for hz in (10, 50):
            pairs = []
            for folder in sorted(root.glob(f'*-{hz}-2-1-native')):
                pair = []
                for arm in ('native', 'C'):
                    run = folder.with_name(folder.name.removesuffix('native') + arm)
                    path, = (run / 'sweep').glob('*.csv')
                    with path.open() as f:
                        data = list(csv.DictReader(f))
                    assert [int(r['frame']) for r in data] == list(range(60))
                    pair.append(data)
                pairs.append(pair)
            assert len(pairs) == 3
            for first in (10, 12, 20, 24):
                def metrics(rows):
                    def values(field):
                        return [int(r[field + '_ns']) for r in rows[first:]]
                    return [st.median(values('delivery'))] + [
                        st.quantiles(values(k), n=100, method='inclusive')[94]
                        for k in ('delivery', 'prep', 'total')]
                ratios = [[c / n for c, n in zip(metrics(C), metrics(native))]
                          for native, C in pairs]
                writer.writerow([policy, hz, first, len(pairs),
                                 *(round(st.median(col), 3) for col in zip(*ratios))])
