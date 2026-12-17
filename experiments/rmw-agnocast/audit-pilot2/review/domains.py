"""Two domains in one IPC namespace. Each exports only to its own Cyclone peer."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

out = Path(sys.argv[1])
worker = Path(__file__).parents[2]/"islands/domains.py"
domains = (89, 90)
procs = []
config = out/"domain.json"
config.write_text(json.dumps(dict(dynamic_discovery=True, network_rmw="rmw_cyclonedds_cpp",
                                  discovery_namespace="/domain_probe", heaphook=os.environ["TEST_HEAPHOOK"])))
def state(role, domain):
    path = Path(f"/tmp/{role}-{domain}.json")
    return json.loads(path.read_text()) if path.exists() else {}

def until(condition):
    end = time.monotonic()+24
    while not condition():
        assert all(p.poll() is None for p in procs)
        if time.monotonic()>end:
            raise TimeoutError([state(role,d) for d in domains for role in ("writer","observer","remote")])
        time.sleep(.05)

try:
    for d in domains:
        for role in ("writer","observer","remote"):
            env = dict(os.environ, ROS_DOMAIN_ID=str(d))
            if role == "writer":
                env.update(RMW_IMPLEMENTATION="rmw_agnocast", LD_PRELOAD=env["TEST_HEAPHOOK"],
                           RMW_AGNOCAST_GATEWAY_CONFIG=str(config))
            with (out/f"{role}-{d}").open("w") as log:
                procs.append(subprocess.Popen([sys.executable,worker,role,str(d),"0"],env=env,stdout=log,stderr=log))
    until(lambda:all(state("writer",d).get("matches")==1 and state("remote",d).get("matches")==1
                     and state("observer",d).get("markers") for d in domains))
    time.sleep(.4)
    Path("/tmp/send").touch()
    until(lambda:all(len(state("remote",d)["received"])>=20 for d in domains))
    time.sleep(.5)
    for d in domains:
        assert state("remote",d)["received"]==list(range(100*d,100*d+20))
        assert state("observer",d)["markers"]==[f"/domain_probe/marker_{d}"]
        print(d,"20/20 isolated data and control")
    Path("/tmp/finish").touch()
    for p in procs:
        assert p.wait(timeout=12)==0
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
        p.wait(timeout=12)
