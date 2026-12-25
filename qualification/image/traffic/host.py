"""Report boundary samples. cpufreq snapshots are not per-frame effective clocks."""
from pathlib import Path
import csv,json,statistics,sys
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['run','cpu','samples','min_mhz','median_mhz','max_mhz','within_2pct_3200','min_available_mib'])
for arg in sys.argv[1:]:
    root=Path(arg)
    lines=(root/'host').read_text().splitlines()
    samples=[json.loads(line) for line in lines if line.startswith('{')]
    memory=min(int(line.split()[1]) for line in lines if not line.startswith('{'))
    for cpu in (4,20):
        mhz=[s['kHz'][f'policy{cpu}']/1000 for s in samples]
        out.writerow([arg,cpu,len(mhz),min(mhz),statistics.median(mhz),max(mhz),
                      sum(abs(x/3200-1)<0.02 for x in mhz),memory])
