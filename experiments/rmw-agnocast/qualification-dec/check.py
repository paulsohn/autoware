import os,sys,time,resource,hashlib,json
from pathlib import Path
src=Path('/repo/experiments/rmw-agnocast/composition/check.py')
stack=sys.argv[1]
tag=sys.argv.pop(2)
os.environ['PERIOD']=sys.argv.pop(2)
root=Path('/work/dec')/tag
pin=json.loads(Path('/work/dec/frozen.json').read_text())
def verify_pins():
    for f,h in pin.items():
        assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h,f
verify_pins()
code=src.read_text().replace("Path('/work/diagnostics') / f'{time.time_ns()}-{args.stack}-{args.executor}'","Path('/work/dec')/tag")
code=code.replace('        if args.stack == \'agnocast\':','''        for m in maps:
            for f,h in pin.items():
                if "/candidate/install/" in f and stack!="native" and (stack=="agnocast" or "/rcl" in f):
                    require(m.get(f)==h, str((f,m)))
                if "/hook/" in f and stack in ("native","agnocast"):
                    require(m.get(f)==h,f)
        if args.stack == 'agnocast':''')
exec(compile(code,str(src),'exec'))
verify_pins()
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
(root/'resources.json').write_text(json.dumps([usage.ru_utime+usage.ru_stime,usage.ru_maxrss]))
