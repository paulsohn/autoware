"""Join per-process events using the ROS header stamp, thread and kernel entry ID."""
import csv
import sys
from collections import Counter, namedtuple
from pathlib import Path
from statistics import median

Event = namedtuple("Event", "t key value tid cpu")
root = Path(sys.argv[1])
durations = []
details = []


def read(prefix, role):
    with prefix.with_suffix("." + role).open() as f:
        events = sorted(Event(int(t), key, int(val), int(tid), int(cpu))
                        for t, key, val, tid, cpu in csv.reader(f))
    assert events and not any(e.key == "io_error" for e in events)
    return events


def one(events, key, stamp):
    hits = [e for e in events if e.key == key and e.value == stamp]
    assert len(hits) == 1, (key, stamp, hits)
    return hits[0]


def around(events, key, t, tid, before=True):
    hits = [e for e in events if e.key == key and e.tid == tid and (e.t < t if before else e.t > t)]
    assert hits, (key,t,tid)
    return hits[-1] if before else hits[0]


def trace(prefix):
    arm, _, hz, trial = prefix.name.split("-")
    ev = {role: read(prefix, role) for role in ("pub","filter","filter2","sub","tap")}
    stamps = [e.value for e in ev["pub"] if e.key == "source"]
    assert len(stamps) == 60 and stamps == sorted(set(stamps))
    end = {}
    for role, suffix in [("sub",".csv"),("tap","-tap.csv")]:
        with Path(str(prefix)+suffix).open() as f:
            end[role] = {int(i):int(ns) for i, ns in csv.reader(f)}
        assert set(end[role]) == set(range(60))
    for i, stamp in enumerate(stamps):
        row = dict(arm=arm,hz=hz,trial=trial,seq=i)
        def span(name, left, right):
            assert right >= left, (name,right-left,i)
            row[name] = (right-left)/1000
        src = one(ev["pub"], "source", stamp)
        start = around(ev["pub"], "prepare",src.t,src.tid)
        allocated = around(ev["pub"], "allocated",src.t,src.tid)
        span("source_allocate",start.t,allocated.t)
        span("source_fill",allocated.t,stamp)
        span("source_prep",start.t,stamp)
        row["prep_to_sink"] = (one(ev["sub"],"sink",stamp).t-start.t)/1000
        for role, key in [("filter","c1"), ("filter2","c2")]:
            names = ["callback","new_output","crop","bytes","resize","loop","finish","publish"]
            points = [one(ev[role], name, stamp) for name in names]
            assert len({p.tid for p in points}) == 1
            for phase,a,b in zip(("checks","allocate","fields","access","resize","loop","finish"),
                                 points,points[1:]):
                span(key+"_"+phase,a.t,b.t)
            span(key+"_work",points[0].t,points[-1].t)
        for role, suffix in [("sub","sink"),("tap","tap")]:
            observed = one(ev[role],"sink",stamp)
            span(suffix,stamp,observed.t)
            # The fixture samples latency just after the marker.
            assert 0 <= end[role][i] - (observed.t - stamp) < 1_000_000
        for writer, reader, edge in [("pub","filter","in"),("filter","filter2","mid"),
                                     ("filter","tap","tapedge"),("filter2","sub","out")]:
            w, r = ev[writer], ev[reader]
            sent = one(w,"sent",stamp)
            begin = stamp if writer=="pub" else one(w,"publish",stamp).t
            tx = around(w,"tx",sent.t,sent.tid)
            done = around(w,"published",sent.t,sent.tid)
            cb = one(r,"sink" if reader in ("sub","tap") else "callback",stamp)
            received = [e for e in r if e.key=="received" and e.value==done.value and tx.t<e.t<cb.t]
            assert len(received)==1, (edge,i,done,received)
            got = received[0]
            rx = around(r,"rx",got.t,got.tid)
            span(edge+"_to_tx",begin,tx.t)
            span(edge+"_tx_call",tx.t,done.t)
            span(edge+"_publish",begin,sent.t)
            span(edge+"_signal_to_rx",tx.t,rx.t)
            span(edge+"_receive",rx.t,got.t)
            span(edge+"_dispatch",got.t,cb.t)
            span(edge+"_all",begin,cb.t)
            wakes = [e for e in r if e.key in ("poll","epoll") and tx.t <= e.t <= rx.t and e.tid==got.tid]
            if wakes:
                span(edge+"_wake",tx.t,wakes[-1].t)
                span(edge+"_wake_to_rx",wakes[-1].t,rx.t)
            takes = [e for e in r if e.key == "taken" and got.t <= e.t <= cb.t and e.tid == cb.tid]
            if takes:
                taken = takes[-1]
                take = around(r,"take",taken.t,taken.tid)
                span(edge+"_to_take",got.t,take.t)
                span(edge+"_take",take.t,taken.t)
                span(edge+"_after_take",taken.t,cb.t)
                ready = [e for e in r if e.key == "ready" and got.t<=e.t<=take.t and e.tid==cb.tid]
                if ready:
                    span(edge+"_to_ready",got.t,ready[-1].t)
                    span(edge+"_ready_to_take",ready[-1].t,take.t)
            details.append([arm,hz,trial,i,edge,done.value,tx.cpu,got.cpu,cb.cpu,int(got.tid==cb.tid)])
        assert abs(row["sink"]-sum(row[k] for k in ("in_all","c1_work","mid_all","c2_work","out_all"))) < .001
        assert abs(row["tap"]-sum(row[k] for k in ("in_all","c1_work","tapedge_all"))) < .001
        for k in ("to_tx","signal_to_rx","receive","dispatch"):
            row["sum_"+k] = sum(row[e+"_"+k] for e in ("in","mid","out"))
        for k in ("allocate","access","resize","loop","work"):
            row["sum_"+k] = row["c1_"+k]+row["c2_"+k]
        durations.append(row)


for path in sorted(root.glob("*.ok")):
    print(path.stem,flush=True)
    trace(path.with_suffix(""))
assert durations
fields = list(dict.fromkeys(key for row in durations for key in row))
with open("stages.csv","w") as f:
    out = csv.DictWriter(f,fields,lineterminator="\n")
    out.writeheader()
    out.writerows({k:round(v,3) if isinstance(v,float) else v for k,v in row.items()} for row in durations)
with open("edges.csv","w") as f:
    out=csv.writer(f,lineterminator="\n")
    out.writerow("arm hz trial seq edge entry_id tx_cpu receive_cpu callback_cpu same_thread".split())
    out.writerows(details)
for hz in ("10","50"):
    for arm in ("native","cpu","view","loan"):
        timed = [r for r in durations if r["arm"]==arm and r["hz"]==hz and r["seq"]>=10]
        if not timed: continue
        print(hz,arm,len(timed),Counter(k for r in timed for k in r if k.startswith("in_")))
        print({k:round(median(r[k] for r in timed),1) for k in timed[0]
               if k.startswith("sum_") or k in ("source_prep","sink","tap")})
