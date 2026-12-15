"""Keep failed launches and separate diagnostic runs from the CPU comparison."""
import json
import sys
from pathlib import Path

def load(directory):
    r = json.loads((directory/'load.json').read_text())
    maps = (directory/'maps').read_text().splitlines()
    libs = {Path(line.split()[-1]).parent.name for line in maps if line.endswith('/librmw_agnocast.so')}
    assert libs == ({'base'} if directory.name.startswith('a') else {'candidate'})
    streams = r['streams']
    def p95(topic):
        age = streams.get(topic, {}).get('p95_age_ms')
        return round(age, 2) if age is not None else None
    failures = [line.split(']: process has died')[0].split('[')[-1] for line in (directory/'product.log').read_text().splitlines()
                if ']: process has died' in line]
    return dict(trial=directory.name, diagnostic=any('liblength_trace.so' in s for s in maps),
                functional=r['functional_passed'], failures=failures, violations=r['violations'],
                raw=sum(s['observed'] for s in r['input_delivery'].values()),
                coverage=r['ndt_stamp_coverage'],
                product_cores=round(r['resources']['mean_cpu_cores'],3),
                cloud_ms=p95('/sensing/lidar/concatenated/pointcloud'),
                pose_ms=p95('/localization/pose_estimator/pose_with_covariance'),
                memory_events=(directory/'events').read_text().splitlines(),
                available_mib=min(int(l.split()[0]) for l in (directory/'mem').read_text().splitlines())//1024)

if __name__=='__main__':
    print(json.dumps([load(Path(d)) for d in sys.argv[1:]], indent=2))
