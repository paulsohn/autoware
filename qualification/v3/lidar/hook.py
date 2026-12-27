"""Check whether heaphook alone changes the fully local path."""
from pathlib import Path
import json
from matrix import run, require

for k in range(3):
    cases = [("repeat","zenoh"),("hook","zenoh"),("repeat","p5")]
    for phase,arm in cases[k:]+cases[:k]:
        root=Path(phase)
        root.mkdir(exist_ok=True)
        require(run(root,(k,"all",arm,"ipc"),120), (k,phase,arm))
        folder=root/f"{k}-all"/f"{arm}-ipc"
        libs=json.loads((folder/"usage.json").read_text())["processes"]["all"]
        require(any(p.endswith("/libagnocast_heaphook.so") for p in libs) ==
                (phase=="hook" or arm=="p5"), "unexpected preload")
