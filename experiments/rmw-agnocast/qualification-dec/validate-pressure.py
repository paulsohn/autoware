"""Quarantine preflight attempts with no injected workload, retaining all raw evidence."""
from pathlib import Path
import shutil
p=Path('../autoware-buffer-clean/build/early/generic/dec18')
dest=p/'invalid'/'missing-workload'
dest.mkdir(parents=True,exist_ok=True)
for log in sorted((p/'logs').glob('*.log')):
    tag=log.stem
    if tag.startswith(('saturation','slow','busy','depth-','fresh-')):
        data=log.read_text()
        if 'near_stall_start_ns=' in data and 'near_stall_end_ns=' in data:continue
        print(tag)
    elif tag not in ('churn-candidate-1','sustained-candidate-1') or 'Unexpected bundled CIE' not in log.read_text():continue
    for f in [log,*p.glob(tag+'.*')]:
        shutil.move(f,dest/f.name)
