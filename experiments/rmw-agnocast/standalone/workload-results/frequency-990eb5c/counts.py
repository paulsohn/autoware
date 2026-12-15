import csv
import json
from pathlib import Path

def frames(p):
    shift=int((p/'shift').read_text())
    return {int(k)-shift:v for k,v in json.loads((p/'result.json').read_text())['frames'].items()}

ref=frames(Path('road/cpp-coarse-pinAutoBase1'))
with open('counts.csv','w') as out:
    w=csv.writer(out,lineterminator='\n')
    w.writerow('tag crc_changes width_changes cluster_changes tracker_changes objects'.split())
    for marker in sorted(Path('road').glob('*.ok')):
        data=frames(marker.with_suffix(''))
        assert ref.keys()==data.keys()
        w.writerow([marker.stem,*[sum(v[i]!=ref[k][i] for k,v in data.items()) for i in (2,1,4,6)],sum(v[6] for v in data.values())])
        for j,k in enumerate(sorted(data)):
            if data[k][4::2]!=ref[k][4::2]:
                print(marker.stem,j,ref[k][2::2],data[k][2::2])
