"""Separate startup diagnostic. Do not merge retries into the composition timing table."""
from pathlib import Path
import os
import sys
sys.path.insert(0, str(Path.cwd()))
from graph import launch

# Each container has its own loopback namespace. Count receive pressure
# over the whole launch, including discovery and downstream recording.
measure = Path("bench/measure.py")
code = measure.read_text()
if "udp_errors" not in code:
    marker = "start_bytes ="
    assert marker in code
    measure.write_text(code.replace(marker, """def udp_errors():
    fields, values = [s.split() for s in Path("/proc/net/snmp").read_text().splitlines()
                      if s.startswith("Udp:")]
    return int(values[fields.index("RcvbufErrors")])


before = udp_errors()
start_bytes =""").replace("dict(cpu_s=", "dict(udp_errors=udp_errors()-before, cpu_s="))

for k in range(2):
    for variant in ("on", "off"):
        os.environ["LOCAL_IPC"]="yes" if variant=="on" else "no"
        for delay in (("0.5","2.5") if k==0 else ("2.5","0.5")):
            os.environ["ATTACH_DELAY"]=delay
            root=Path(variant+"-"+delay)
            root.mkdir(exist_ok=True)
            launch(root,k,"road-fine","cyclone",60)
