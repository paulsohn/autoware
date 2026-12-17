"""Check documented entry points and the actual installed gateway parser."""
import json
import os
from pathlib import Path
import subprocess
import sys

gateway = Path(os.environ["TEST_GATEWAY_EXECUTABLE"])
sys.path.insert(0, str(gateway.parent))
from gateway_config import configured_routes

prefix = Path(subprocess.check_output(["ros2","pkg","prefix","--share","rmw_agnocast_gateway"], text=True).strip())
for name in ("cyclonedds", "zenoh"):
    config = json.loads((prefix / "config" / (name+".json")).read_text())
    routes = configured_routes(config)
    assert [[r.source, r.destination] for r in routes] == [["/topic","/from_robot/topic"],["/to_robot/commands","/commands"]]
    print(name, "example directions OK")
subprocess.run(["ros2","run","rmw_agnocast_gateway","topic_gateway","--help"],stdout=subprocess.DEVNULL,check=True)
env = dict(os.environ, RMW_IMPLEMENTATION="rmw_agnocast",LD_PRELOAD=os.environ["TEST_HEAPHOOK"])
subprocess.run(["ros2","run","rmw_agnocast","check_runtime","--json","--require-deferred-history"],env=env,check=True)
subprocess.run([sys.executable,"/repo/src/rmw_agnocast/test/runtime_check.py",
    "/work/candidate/install/rmw_agnocast/lib/rmw_agnocast/check_runtime","ready"],
    env=dict(os.environ, AGNOCAST_HOOK=os.environ["TEST_HEAPHOOK"]),check=True)
print("diagnostic modes OK")
for field in ("input_reliability","output_reliability"):
    bad = dict(config,dynamic_discovery=True,exports=[], imports=[],qos={field:"typo"})
    try:
        configured_routes(bad)
    except ValueError as exc:
        assert field in str(exc)
        print(field, "invalid discovery default rejected")
    else:
        raise AssertionError(field)
