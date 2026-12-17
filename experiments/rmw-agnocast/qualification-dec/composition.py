"""Summarize each reader independently. Exclude the ten startup samples."""
import csv,json,sys
from pathlib import Path
import numpy as np
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow('hz round arm topology reader frames ready_us p95_us private_us private95_us shared_payloads child_cpu_s maxrss_kb'.split())
for result in sorted(Path('build/composition/dec').glob('*/resources.json')):
    _,hz,r,arm=result.parent.name.split('-')
    if r=='0': continue
    for source in sorted(result.parent.glob('*/source.csv')):
        for reader in sorted(source.parent.glob('*.csv')):
            if reader==source:continue
            def load(f):
                with f.open() as s:return list(csv.DictReader(s))[10:]
            rows=list(zip(load(source),load(reader),strict=True))
            def quantiles(col):
                dt=[int(b[col])-int(a['ready_ns']) for a,b in rows]
                return np.round(np.percentile(dt,[50,95])/1000,2)
            out.writerow([hz,r,arm,source.parent.name,reader.stem,len(rows),*quantiles('ready_ns'),*quantiles('copy_ns'),sum(a['payload']==b['payload'] for a,b in rows),*json.loads(result.read_text())])
