"""Require complete matching kernel/userspace evidence before a release comparison."""
from pathlib import Path
import csv
import re
import sys


if not __debug__:
    raise RuntimeError("Run qualification with Python assertions enabled")
here=Path(__file__).resolve().parent
work=Path.home()/"workspace/autoware-buffer-clean/build/early/generic"
rows=[]
life=[]
ids={"base":"34573590EB9B33A337CB03B", "native":"34573590EB9B33A337CB03B",
     "candidate":"497E2D4063FA0B7A9BA6D36"}
builds = {"base":"3b2106d7bc492fae22ce97bca1572e4de7d1556b",
          "candidate":"aa3366d7fd99f0053651cb5c65865b0453ad5e2c"}
for arm in sys.argv[1:]:
    directory=work/("native-6c36e37" if arm=="native" else "integrated-6c36e37")
    cases=dict(path10=2,path50=2,straight=2,nominal=2,double=2,fine=2,coarse=2)
    if arm!="native":
        cases.update(path10=4,path50=6,soak=1,life=1)
    if arm=="candidate":
        cases.update(contracts=1,crash=1)
    for case,count in cases.items():
        for i in range(1,count+1):
            key=f"{case}-{arm}-{i}"
            assert (directory/(key+".ok")).is_file(),key
            data=(directory/(key+".mapped")).read_text().split()
            assert data[:3]==[key,arm,ids[arm]],key
            assert {"libagnocast_heaphook.so","libagnocast.so","librcl.so","librclcpp.so"}<=set(data)
            if arm!="native":
                assert "librmw_agnocast.so" in data
            if case in ("fine", "coarse", "nominal", "double"):
                assert {"libuniverse_crop.so", "libuniverse_sync.so"} <= set(data), key
            f=directory/(key+".log")
            if case.startswith("path"):
                f=directory/f"paths/{arm}-{case[4:]}-{i}.log"
            if case=="straight":
                f=directory/f"crop/{arm}{i}.log"
            if case in ("nominal","double"):
                f=directory/f"sync/{arm}{i}-{case}.log"
            if case in ("fine","coarse"):
                name="native" if arm=="native" else "cpp"
                f=directory/f"{name}-{case}-{arm}{i}.log"
                assert "Utilize advanced matching strategy" in (f.with_suffix("")/"graph.log").read_text()
                assert "MCAP 285 " in f.with_suffix(".check").read_text()
            s=f.read_text()
            marks=re.findall(r"^DRIVER (.*)$",s,re.M)
            assert len(marks)==2 and marks[0]==marks[1],key
            build = builds["base" if arm == "native" else arm]
            assert marks[0].split() == [arm, ids[arm], build, "deferred", str(int(arm=="candidate"))], key
            if arm=="candidate":
                assert "Driver lacks deferred" not in s
            if case=="contracts":
                assert "100% tests passed, 0 tests failed out of 25" in s and "Skipped" not in s
                assert "fallback=50" in s
                assert len(re.findall("shutdowns=50 subscriptions=250",s))==3 and "recovered=50" in s
            if case=="crash":
                assert s.count("PASS reader crash")==s.count("PASS writer crash")==10
                assert len(re.findall(r"remaining=0\b",s))==40
            if case=="soak":
                n=1000 if arm=="candidate" else 100
                assert f"completed={n} samples={128*n}" in s
                samples={int(v[3]):v[4:] for v in map(str.split,s.splitlines())
                         if len(v)>5 and v[0]=="sample" and v[2]=="cycle"}
                assert set(samples)==set(range(1,n+1))
                if arm=="candidate":
                    assert all(v[:2]==["0","0"] for v in samples.values())
                print(arm,"soak final",samples[max(samples)])
            if case=="life":
                tests=[(k,dict(v.split("=") for v in rest.split())) for k,rest in re.findall(r"^(LIFE|STREAM) (.*)$",s,re.M)]
                assert len(tests)==15
                for kind,v in tests:
                    if arm=="candidate" and kind=="LIFE":
                        assert v["live"]=="0"
                    life.append([arm,kind,v["bytes"],v["cpu"],v.get("used",""),v.get("create",""),v.get("close",""),v.get("delivery","")])
            mem=int(re.search(r"Minimum host MemAvailable: (\d+)",s)[1])
            rows.append([key,*marks[0].split(),data[3],mem])
    print(arm,"verified",sum(cases.values()))
if set(sys.argv[1:])==set(ids):
    for name,header,items in [
        ("verified","case arm srcversion build_id capability enabled processes available_mib",rows),
        ("lifecycle","arm test bytes cpu_ns live_bytes create_ns close_ns delivery_ns",life)]:
        with (here/(name+".csv")).open("w") as f:
            out=csv.writer(f,lineterminator="\n")
            out.writerow(header.split())
            out.writerows(items)
