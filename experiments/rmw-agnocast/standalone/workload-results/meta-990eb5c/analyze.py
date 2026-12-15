"""Split matched delivery intervals without counting the tap as a fourth hop."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median


def load(path, role):
    with path.with_suffix('.' + role).open() as stream:
        return sorted((int(t), label, int(tid)) for t, label, _, tid, _ in csv.reader(stream))


def matches(rows, name):
    hits = [e for e in rows if e[1] == name]
    assert len(hits) == 60, (name, len(hits))
    return hits


def preceding(rows, event, name):
    return next(x for x in reversed(rows)
                if x[0] <= event[0] and x[1] == name and x[2] == event[2])


def following(rows, event, name):
    return next(x for x in rows
                if x[0] >= event[0] and x[1] == name and x[2] == event[2])


def accumulate(times, index, events):
    for start, end in zip(events, events[1:]):
        delta = (end[0] - start[0]) / 1000
        assert delta >= 0, (start, end)
        times[start[1]][index] += delta


def summarize(path):
    times = defaultdict(lambda: [0.] * 60)
    transfers = []
    for role in ['pub', 'filter', 'filter2', 'sub']:
        rows = load(path, role)
        if role != 'sub':
            moved = sum(e[1] == 'transfer' for e in rows)
            assert moved + sum(e[1] == 'copy_bytes' for e in rows) == 60
            transfers.append(moved)
            for i, start in enumerate(matches(rows, 'metadata')):
                marks = ('encode', 'encoded', 'framing', 'tx')
                accumulate(times, i, [start] + [following(rows, start, n) for n in marks])
        if role != 'pub':
            # Fixed, ordered stream with a single cloud subscription at each hop.
            for i, (rx, take) in enumerate(zip(matches(rows, 'received'), matches(rows, 'take'))):
                worker = [following(rows, rx, n) for n in ('admit', 'notify')]
                wait = [preceding(rows, take, n) for n in ('resumed', 'rmw_ready', 'ready')]
                marks = ('restore', 'decode', 'decoded', 'retain', 'attach', 'taken')
                reader = [following(rows, take, n) for n in marks]
                accumulate(times, i, [rx, *worker, *wait, take, *reader])
    return transfers, {k: round(median(v[10:]), 2) for k, v in times.items()}


with open('split.csv', 'w') as stream:
    writer = csv.writer(stream, lineterminator='\n')
    for index, path in enumerate(sorted(Path('traces').glob('*.ok'))):
        counts, stages = summarize(path)
        if index == 0:
            writer.writerow(['run', 'source_transfers', 'crop1_transfers', 'crop2_transfers', *stages])
        writer.writerow([path.stem, *counts, *stages.values()])
