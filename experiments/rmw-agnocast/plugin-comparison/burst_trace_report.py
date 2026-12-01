"""Use recorded header stamps to match each observed callback to the destination publication."""
import csv
import json
from pathlib import Path
import sys

root, label=Path(sys.argv[1]),sys.argv[2]
out=csv.writer(sys.stdout,lineterminator="\n")
out.writerow(["backend","arm","lane","id","callback_us","to_dest_receive_us","publish_call_us","publish_return_to_callback_us"])
for p in sorted(root.glob(label+"-*/verified.json")):
    backend,_,_,_,arm=p.parent.name[len(label)+1:].split("-")
    for i,row in enumerate(json.loads(p.read_text())):
        spans={}
        for line in (p.parent/f"bridge{i}").read_text().splitlines():
            if line.startswith("trace destination "):
                stamp,rx,tx=map(int,line.split()[2:])
                assert stamp<=rx<=tx and stamp not in spans
                spans[stamp]=(rx,tx)
        assert spans, p.parent
        for seq,age in row["network"].items():
            if seq not in row["bag"] or int(seq)<10: continue
            stamp=row["bag"][seq]
            rx,tx=spans[stamp]
            assert stamp+age>=rx
            out.writerow([backend,arm,i,seq,age/1000,(rx-stamp)/1000,(tx-rx)/1000,(stamp+age-tx)/1000])
