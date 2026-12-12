"""Build the complete private RMW after changing Context layout."""
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

root = Path('/ws')
source = root / 'src/rmw_agnocast'
build = root / 'build/float-copy-adoption/experiment/build/rmw_agnocast'
target = Path('CMakeFiles/rmw_agnocast.dir')
flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args and '-DNDEBUG' in args
variants = {'pending': ('pending',), 'baseline': ()}
if '--index' in sys.argv:
    variants = {'index': ('pending', 'index')}
if '--observed' in sys.argv:
    variants = {'observed': ('pending', 'index', 'universe')}
if '--faults' in sys.argv:
    variants = {'faults': ('faults',)}
if '--selective' in sys.argv:
    variants = {'selective': ('selective',)}
if '--grouped' in sys.argv:
    variants = {'grouped': ('selective', 'grouped')}
if '--unlocked' in sys.argv:
    variants = {'unlocked': ('selective', 'grouped', 'unlocked')}
if '--unlink' in sys.argv:
    variants = {'unlink': ('selective', 'grouped', 'unlocked', 'unlink')}
if '--batch' in sys.argv:
    variants = {'batch': ('selective', 'grouped', 'unlocked', 'unlink', 'batch')}
if '--owned' in sys.argv or '--shapes' in sys.argv:
    owned = ('selective', 'grouped', 'unlocked', 'unlink', 'batch', 'owned')
    variants = {'shapes': (*owned, 'shapes')} if '--shapes' in sys.argv else {'owned': owned}
if '--watch' in sys.argv:
    variants = {'watch': ('watch',)}
if '--bounded' in sys.argv:
    variants = {'bounded': ('watch', 'bounded')}
for arm, patches in variants.items():
    out = root / 'build/dispatch/pending' / arm
    out.mkdir(parents=True, exist_ok=True)
    for name in [*source.glob('*.hpp'), *source.glob('*.cpp')]:
        shutil.copyfile(name, out / name.name)
    for patch in patches:
        subprocess.run(['patch', '-p1', '-i', Path(__file__).with_name(patch + '.patch').resolve()],
                       cwd=out, check=True)
    link = shlex.split((build / target / 'link.txt').read_text())
    for index, entry in enumerate(link):
        if not entry.endswith('.cpp.o'):
            continue
        obj = out / Path(entry).name
        print(arm, obj.name, flush=True)
        subprocess.run([link[0], *args, '-c', obj.with_suffix(''), '-o', obj], cwd=build, check=True)
        link[index] = str(obj)
    link = [arg.replace(f'={target}/link.d', f'={out}/link.d') for arg in link]
    link[link.index('-o') + 1] = str(out / 'librmw_agnocast.so')
    subprocess.run(link, cwd=build, check=True)
