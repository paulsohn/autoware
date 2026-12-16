import csv
import re
from collections import defaultdict
from pathlib import Path
from statistics import median, quantiles

root = Path(__file__).resolve().parent
work = Path.home()/"workspace/autoware-buffer-clean/build/early/generic/investigate-a70494b"


def save(name, header, rows):
    with (root/name).open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header.split())
        w.writerows(rows)


def sync():
    rows = []
    old = work.parent/"qual-f174074/sync"
    for p in sorted(old.glob("[bc]*.log")) + sorted(work.glob("*-*-?.log")):
        s = p.read_text()
        assert "verified 24 synchronized clouds and metadata" in s and "views=60 copies=0" in s
        cpu = sum(map(float,re.search(r"graph_cpu (.*)",s)[1].split()))
        t = list(map(float,re.findall(r"\[(179\d+\.\d+)\]",s)))
        load = max(float(v) for v in re.findall(r"^\[component_container-2\].*?\[(179\d+\.\d+)\].*Instantiate class",s,re.M))
        running = {}
        at_start = {}
        if p.parent == work:
            for line in p.with_suffix(".ticks").read_text().splitlines()[1:]:
                sec, pid, tid, name, usr, sys = line.split()
                if name == "bash":
                    continue
                running[tid] = int(usr)+int(sys)
                if float(sec) <= 1:
                    at_start[tid] = running[tid]
        rows.append([p.stem,round(cpu,3),round(load-min(t),4),round(max(t)-load,4),
                     sum(at_start.values()) if running else "",sum(running.values()) if running else ""])
    save("sync.csv","trial graph_cpu_s last_component_s remaining_s ticks_first_second ticks_final",rows)


def cross():
    rows = []
    pairs = defaultdict(dict)
    for i in range(1,9):
        log = (work/f"cross-{i}.log").read_text()
        assert log.count("Verified benchmark libraries") == 4 and "Minimum host" in log
        order = re.findall(r"^([bc]{2}) \d+$",log,re.M)
        for j,pair in enumerate(order):
            prefix = work/"paths"/f"{pair}-{i}"
            values = [int(v)/1000 for _,v in csv.reader(prefix.with_suffix(".csv").open())]
            assert len(values)==60
            times = values[10:]
            n,user,sys,_ = list(csv.reader(Path(str(prefix)+"-resources.csv").open()))[1]
            assert int(n)==60
            stats = [median(times),quantiles(times,n=100,method="inclusive")[94],float(user)+float(sys)]
            pairs[i][pair]=stats
            rows.append([i,j+1,pair,*[round(x,5) for x in stats]])
        assert len(pairs[i]) == 4
    save("cross.csv","round position writer_reader p50_us p95_us cpu_s",rows)
    for pair in ("bb","bc","cb","cc"):
        print(pair,[round(median(col),4) for col in zip(*(r[pair] for r in pairs.values()))])
    for left,right in [("bb","cc"),("bb","bc"),("cb","cc"),("bb","cb"),("bc","cc")]:
        d=[r[right][0]-r[left][0] for r in pairs.values()]
        print(left,right,round(median(d),3),sum(v>0 for v in d))

sync()
cross()


def bursts():
    import ast
    rows = []
    for p in sorted(work.glob("burst-*.log")):
        _,arm,policy = p.stem.split("-")
        s = p.read_text()
        assert "Minimum host" in s
        if policy=="advanced":
            assert "Utilize advanced matching strategy" in s
        for phase in ("ordered","overlap"):
            trials = [ast.literal_eval(line.split(" ",2)[2]) for line in s.splitlines()
                      if line.startswith(phase+" ")]
            assert len(trials)==10
            valid = sum(v==[(0,[1,2,3]),(1,[4,5,6])] for v in trials)
            mixed = sum(v==[(0,[2,3,4]),(0,[1,5,6])] for v in trials)
            assert valid+mixed==10
            rows.append([arm,policy,phase,valid,mixed])
    assert len(rows)==8
    save("burst.csv","arm policy phase aligned mixed",rows)


def fresh():
    rows = []
    for rate,n in ((10,4),(50,6)):
        for arm in ("base","candidate"):
            values = []
            for i in range(1,n+1):
                prefix = work/"paths"/f"{arm}-{rate}-{i}"
                log = prefix.with_suffix(".log").read_text()
                assert "Verified benchmark libraries" in log and "Minimum host" in log
                data = [int(v)/1000 for _,v in csv.reader(prefix.with_suffix(".csv").open())]
                frames,user,system,_ = list(csv.reader(Path(str(prefix)+"-resources.csv").open()))[1]
                assert len(data)==int(frames)==60
                times = data[10:]
                value = [median(times),quantiles(times,n=100,method="inclusive")[94],float(user)+float(system)]
                values.append(value)
                rows.append([rate,arm,i,*[round(x,5) for x in value]])
            print(rate,arm,*[round(median(col),4) for col in zip(*values)])
    save("fresh.csv","hz arm trial p50_us p95_us cpu_s",rows)


def road():
    import json
    import sys
    sys.path.insert(0,str(root.parent.parent/"final-19183e3/scripts"))
    from road import summarize
    run = work/"cpp-fine-advanced"
    assert "Utilize advanced matching strategy" in (run/"graph.log").read_text()
    row = summarize(run)
    assert row["checked"] and int(row["recorded"])==row["tracked"]==row["received"]==285

    def counts(path):
        frames=json.loads((path/"result.json").read_text())["frames"]
        shift=int((path/"shift").read_text())
        return {int(t)-shift:(v[1],v[4],v[6]) for t,v in frames.items()}

    reference=counts(work.parent/"qual-f174074/cpp-fine-base1")
    row["different"]=sum(reference.get(t)!=v for t,v in counts(run).items())
    save("advanced.csv"," ".join(row),[row.values()])
    print(row)


bursts()
fresh()
road()
