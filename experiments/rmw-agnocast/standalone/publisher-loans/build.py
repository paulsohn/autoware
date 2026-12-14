from pathlib import Path
import shlex
import subprocess

out = Path(__file__).resolve().parent
obj = out.parent / 'testobj/rmw_agnocast/test'
target = obj / 'CMakeFiles/buffer_check.dir'
flags = shlex.split(' '.join(line.split(' = ', 1)[1] for line in
    (target / 'flags.make').read_text().splitlines() if line.startswith('CXX_') and ' = ' in line))
args = shlex.split((target / 'link.txt').read_text())
i = next(i for i, v in enumerate(args) if v.startswith('--dependency-file'))
del args[i-1:i+1]
args[args.index('-o') + 1] = str(out / 'benchmark')
args[args.index('CMakeFiles/buffer_check.dir/buffer_check.cpp.o')] = str(out / 'loan_benchmark.cpp')
subprocess.run([args[0], *flags, *args[1:]], cwd=obj, check=True)
