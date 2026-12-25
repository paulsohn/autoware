"""Supplement the complete-block CSV with matched pairs from validated arms."""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

root = Path(sys.argv[1])
pairs = defaultdict(list)
seen = set()
for folder in sorted(root.iterdir()):
    path = folder / 'validated.json'
    if not path.exists():
        path = folder / 'attempt.json'
        if not path.exists():
            continue
    block = json.loads(path.read_text())
    case, i, results = block['case'], block['round'], block['results']
    if (case, i) in seen or any((folder/f'{arm}.failure').exists() for arm in results):
        raise ValueError(folder)
    seen.add((case, i))
    for ref in ('p4', 'native', 'zenoh', 'cyclone'):
        if ref not in results or 'p5' not in results:
            continue
        a, b = results['p5'], results[ref]
        if a['metrics'].keys() != b['metrics'].keys():
            raise ValueError(folder)
        timeout = block.get('native_timeout_ms') if ref == 'native' else None
        for key, (count, mid, tail) in a['metrics'].items():
            n, base, high = b['metrics'][key]
            if count != n:
                raise ValueError((folder, key))
            pairs[case, key, ref, timeout].append((
                mid, base, mid/base, mid-base, tail, high, tail/high, tail-high,
                a['cpu_s']/b['cpu_s'], a['peak_child_kib']/b['peak_child_kib']))
with (root/'pairwise.csv').open('w') as f:
    writer = csv.writer(f)
    writer.writerow('case endpoint reference native_timeout_ms pairs p5_p50_us ref_p50_us ratio50 delta50_us p5_p95_us ref_p95_us ratio95 delta95_us cpu_ratio rss_ratio'.split())
    for (case, key, ref, timeout), data in sorted(pairs.items()):
        writer.writerow([case, key, ref, timeout, len(data), *map(median, zip(*data))])
print(len(seen), 'blocks with results')
