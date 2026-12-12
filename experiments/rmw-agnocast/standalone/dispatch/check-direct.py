"""Build the upstream dynamic and static wait-set tests against the private header."""
import os
from pathlib import Path
import shlex
import subprocess
import sys

root = Path('/ws')
name, = sys.argv[1:] or ['direct']
assert name in ('direct', 'prefetch')
variant = root / 'build/dispatch' / name
build = root / 'build/rehearsal-confirm/build/rclcpp/test/rclcpp'
deps = root / 'build/rehearsal-confirm/test-dependencies/opt/ros/lyrical'
env = dict(os.environ, RMW_IMPLEMENTATION='rmw_cyclonedds_cpp',
           AMENT_PREFIX_PATH=f"{deps}:" + os.environ['AMENT_PREFIX_PATH'],
           LD_LIBRARY_PATH=f"{variant}:{deps}/lib:" + os.environ['LD_LIBRARY_PATH'])
for name in ('test_wait_set', 'test_static_storage', 'test_dynamic_storage'):
    target = Path('CMakeFiles') / (name + '.dir')
    flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
                 if ' = ' in line)
    args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
    assert '-O3' in args
    link = shlex.split((build / target / 'link.txt').read_text())
    obj, = [arg for arg in link if arg.endswith('.cpp.o')]
    source = root / 'src/rclcpp/rclcpp/test/rclcpp' / Path(obj).relative_to(target).with_suffix('')
    private = variant / (name + '.o')
    subprocess.run([link[0], '-I' + str(variant), *args, '-c', source, '-o', private],
                   cwd=build, check=True)
    link[link.index(obj)] = str(private)
    link = [arg.replace(f'={target}/link.d', f'={variant}/{name}.d') for arg in link]
    link[link.index('-o') + 1] = str(variant / name)
    subprocess.run(link, cwd=build, check=True)
    libs = subprocess.check_output(['ldd', variant / name], env=env, text=True)
    assert f'librclcpp.so => {variant}/librclcpp.so' in libs
    subprocess.run([variant / name], env=env, cwd=variant, timeout=60, check=True)
