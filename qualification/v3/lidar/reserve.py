"""Compare the same private sync build with and without using the loan reservation."""
from pathlib import Path
from matrix import run, require

# Full clouds alternate with shorter timed-out outputs. A previous-size
# reservation can fit the next partial, but not the next full cloud.
Path("compare").mkdir(exist_ok=True)
for k in range(4):
    for mode in (["view","fill"] if k%2==0 else ["fill","view"]):
        job=(k, "separate", "p5", mode)
        require(run(Path("compare"), job, 120), job)
