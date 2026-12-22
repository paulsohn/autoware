import hashlib, json, os, resource, subprocess, sys, time
from pathlib import Path

arm, case, frames = sys.argv[1:]
process = subprocess.Popen(['timeout', '-k', '10', '110', 'bash', '/bench/work', arm, case, frames])
seen = {}
while process.poll() is None:
    for path in Path('/proc').glob('[0-9]*/maps'):
        try:
            if path.parent.name in seen:
                continue
            libs = {line.split()[-1] for line in path.read_text().splitlines()
                    if '/' in line and any(k in line for k in ('/libagnocast', '/librmw_', '/librcl.', '/librclcpp.', '/libprobe.', '/libuniverse_'))}
            if any('/librmw_'+x in lib for x in ['agnocast.', 'cyclonedds_cpp.', 'zenoh_cpp.'] for lib in libs):
                seen[path.parent.name] = sorted(libs)
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            pass
    time.sleep(.15)
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
libs = {p for group in seen.values() for p in group if Path(p).is_file()}
hashes = {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in libs}
Path('/logs/usage.json').write_text(json.dumps(dict(cpu_s=usage.ru_utime+usage.ru_stime,
    peak_child_kib=usage.ru_maxrss, processes=seen, hashes=hashes), indent=2))
sys.exit(process.returncode)
