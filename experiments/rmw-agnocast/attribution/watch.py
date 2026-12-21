"""Run the same host checks in the terminal and during the benchmark."""
from pathlib import Path
import subprocess
import sys
import time

PILOT = 'A4F95CFDB5923B6F25E2BA4'


def fields(path):
    return {k.rstrip(':'): int(v) for k, v, *_ in
            (x.split() for x in Path(path).read_text().splitlines())}


def suspended():
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()


def problems(on, ac, driver, elapsed, ram, minimum):
    if not on:
        yield 'Display turned off. Keep the monitor on throughout the run.'
    if not ac:
        yield 'AC power is offline (ACAD/online=0). Connect the charger.'
    if driver != PILOT:
        yield f'Expected Pilot 4 module {PILOT}, found {driver}.'
    if elapsed > 0.25:
        yield f'Host suspended for {elapsed:.2f} seconds.'
    if ram < minimum:
        yield f'Available memory is {ram} MiB. Need at least {minimum} MiB.'


def sample(initial, minimum):
    ram = fields('/proc/meminfo')['MemAvailable'] // 1024
    vm = fields('/proc/vmstat')
    on = 'Monitor is On' in subprocess.check_output(['xset', 'q'], text=True, timeout=4)
    ac = Path('/sys/class/power_supply/ACAD/online').read_text().strip() == '1'
    module = Path('/sys/module/agnocast/srcversion')
    driver = module.read_text().strip() if module.exists() else 'unloaded'
    print(int(time.time()), ram, vm['pswpin'], vm['pswpout'], on, ac, driver, flush=True)
    errors = list(problems(on, ac, driver, suspended() - initial, ram, minimum))
    if errors:
        raise SystemExit('\n'.join(errors))


if __name__ == '__main__':
    initial = suspended()
    sample(initial, 7813)
    if sys.argv[1] == '--check':
        raise SystemExit(0)
    (Path(sys.argv[1]) / 'watch-ready').touch()
    while True:
        time.sleep(3)
        sample(initial, 4096)
