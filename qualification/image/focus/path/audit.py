import json
from pathlib import Path
print("study,launches,frames,minimum_available_mib,driver,swapin_delta,swapout_delta")
for folder,count in [('pathstudy/diag25',10),('pathstudy/direct25',20),('pathstudy/recycle25',36),('pathstudy/guard25',36),('scopestudy/pool25',3),('scopestudy/scope25',36),('jointstudy/joint25',36),('receivestudy/receive25',18),('jointstudy/reverse25',36),('dispatchstudy/dispatch25',12)]:
    d=Path(folder)
    assert (d/'COMPLETE').exists()
    events=[l.split() for l in (d/'host').read_text().splitlines() if l[0].isdigit()]
    assert {x[6] for x in events}=={'87B998E64119975CFE16348'}
    assert all(x[4:6]==['True','True'] for x in events)
    launches=list(map(json.loads,(d/'results.jsonl').read_text().splitlines()))
    assert len(launches)==count
    for r in launches:
        name='{probe}-{trial}-{arm}-micro-path-{hz}-{size}'.format(**r)
        p=d/name
        tx=(p/'raw0').read_text().splitlines()
        rx=(p/'raw1').read_text().splitlines()
        assert len(tx)==len(rx)==74
        shared=r['arm'] in ('scope','both','native')
        for a,b in zip(tx,rx):
            assert (a.split()[4]==b.split()[3]) == shared
            assert (a.split()[6]==b.split()[5]) == shared
    print(d.name,count,count*74,min(int(x[1]) for x in events),events[0][6],*(int(events[-1][k])-int(events[0][k]) for k in [2,3]),sep=',')
