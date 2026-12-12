"""Build matched Release controls and private wait variants from the same colcon objects."""
from pathlib import Path
import shlex
import subprocess
import shutil

root = Path('/ws')
source = root / 'src/rmw_agnocast'
build = root / 'build/float-copy-adoption/experiment/build/rmw_agnocast'
target = Path('CMakeFiles/rmw_agnocast.dir')
flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args and '-DNDEBUG' in args
for arm in ('skip', 'base'):
    out = root / 'build/dispatch/self' / arm
    out.mkdir(exist_ok=True, parents=True)
    for name in [*source.glob('*.hpp'), source / 'endpoints.cpp', source / 'context.cpp']:
        shutil.copyfile(name, out / name.name)
    if arm == 'skip':
        subprocess.run(['patch', '-p1', '-i', Path(__file__).with_name('self.patch').resolve()],
                       cwd=out, check=True)
    link = shlex.split((build / target / 'link.txt').read_text())
    for name in ('context', 'endpoints'):
        obj = out / (name + '.o')
        subprocess.run([link[0], *args, '-c', out / (name + '.cpp'), '-o', obj],
                       cwd=build, check=True)
        link[link.index(str(target / (name + '.cpp.o')))] = str(obj)
    link = [arg.replace(f'={target}/link.d', f'={out}/link.d') for arg in link]
    link[link.index('-o') + 1] = str(out / 'librmw_agnocast.so')
    subprocess.run(link, cwd=build, check=True)
