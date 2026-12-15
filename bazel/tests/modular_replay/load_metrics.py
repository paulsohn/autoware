# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Observed replay freshness, delivery and Linux product resource accounting."""
from collections import defaultdict
import csv
import json
import math
import os
from pathlib import Path
import platform
import shutil
import statistics
import struct
import subprocess
import sys
import threading
import time


def percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    index = (len(ordered) - 1) * fraction
    low = math.floor(index)
    return ordered[low] + (ordered[math.ceil(index)] - ordered[low]) * (index - low)


def stamp_ns(message):
    stamp = message.clock if hasattr(message, 'clock') else (
        message.header.stamp if hasattr(message, 'header') else message.stamp)
    return stamp.sec * 1_000_000_000 + stamp.nanosec


def cdr_stamp(data):
    if data[:2] not in (b'\x00\x01', b'\x00\x00'):
        raise ValueError('The selected ROS CDR1 encoding is required')
    endian = '<' if data[1] == 1 else '>'
    seconds, nanoseconds = struct.unpack_from(endian + 'iI', data, 4)
    return seconds * 1_000_000_000 + nanoseconds


def cdr_header_end(data):
    endian = '<' if data[1] == 1 else '>'
    length, = struct.unpack_from(endian + 'I', data, 12)
    return (16 + length + 3) & ~3


def cdr_count(data):
    endian = '<' if data[1] == 1 else '>'
    return struct.unpack_from(endian + 'I', data, cdr_header_end(data))[0]


def cdr_cloud_size(data):
    endian = '<' if data[1] == 1 else '>'
    height, width = struct.unpack_from(endian + 'II', data, cdr_header_end(data))
    return height * width


class Delivery:
    def __init__(self, profile, inventory):
        self.profile = profile
        first = inventory['topics']['/clock']['first_clock_ns']
        last = inventory['topics']['/clock']['last_clock_ns']
        self.window = (first + int(profile['warmup_seconds'] * 1e9),
                       last - int(profile['end_margin_seconds'] * 1e9))
        self.end = last
        self.clock = None
        self.events = defaultdict(list)
        self.processing = defaultdict(list)
        self.cpu_start = time.process_time()
        self.wall_start = time.monotonic()

    def observe(self, name, message, valid=True):
        stamp = stamp_ns(message)
        self.observe_stamp(name, stamp, valid)
        if isinstance(getattr(message, "data", None), (int, float)):
            self.processing[name].append((stamp, float(message.data)))

    def observe_stamp(self, name, stamp, valid=True):
        now = time.monotonic()
        if name == '/clock':
            self.clock = stamp
        if valid and self.clock is not None:
            self.events[name].append((stamp, now, self.clock))

    def report(self, expected_inputs):
        start, end = self.window
        duration = (end - start) / 1e9
        streams = {}
        for name, events in self.events.items():
            selected = [row for row in events if start <= row[0] <= end]
            stamps = sorted({row[0] for row in selected})
            ages = [(clock - stamp) / 1e6 for stamp, _, clock in selected]
            gaps = [(b - a) / 1e6 for a, b in zip(stamps, stamps[1:])]
            streams[name] = {
                'messages': len(selected), 'unique_stamps': len(stamps),
                'unique_hz': len(stamps) / duration,
                'p50_age_ms': percentile(ages, .5), 'p95_age_ms': percentile(ages, .95),
                'p99_age_ms': percentile(ages, .99),
                'negative_age_count': sum(age < 0 for age in ages),
                'maximum_gap_ms': max(gaps, default=None),
            }
        clocks = [row for row in self.events['/clock'] if start <= row[0] <= end]
        pace = ((clocks[-1][0] - clocks[0][0]) / 1e9 /
                (clocks[-1][1] - clocks[0][1])) if len(clocks) > 1 else 0.0
        coverage = {}
        for name, expected in expected_inputs.items():
            observed = {row[0] for row in self.events[name] if start <= row[0] <= end}
            coverage[name] = {'expected': len(expected), 'observed': len(observed.intersection(expected)),
                              'fraction': len(observed.intersection(expected)) / len(expected) if expected else 0}
        cloud = {row[0] for row in self.events['/localization/util/downsample/pointcloud']
                 if start <= row[0] <= end}
        ndt = {row[0] for row in self.events['/localization/pose_estimator/pose_with_covariance']
               if start <= row[0] <= end}
        return {
            'window_ns': [start, end], 'duration_seconds': duration, 'clock_pace': pace,
            'streams': streams, 'input_delivery': coverage,
            'processing_ms': {name: {'p50': percentile([v for t, v in rows if start <= t <= end], .5),
                                     'p95': percentile([v for t, v in rows if start <= t <= end], .95)}
                              for name, rows in self.processing.items()},
            'ndt_stamp_coverage': len(ndt.intersection(cloud)) / len(cloud) if cloud else 0,
            'observer_cpu_cores': (time.process_time() - self.cpu_start) /
                                  (time.monotonic() - self.wall_start),
        }


def violations(report, profile):
    failures = []
    def require(condition, description):
        if not condition:
            failures.append(description)
    low, high = profile['clock_pace_range']
    require(low <= report['clock_pace'] <= high, 'recorded clock pace')
    for name, value in report['input_delivery'].items():
        require(value['expected'] > 0 and value['fraction'] >= profile['minimum_input_delivery'],
                name + ': observed input delivery')
    require(report['ndt_stamp_coverage'] >= profile['minimum_ndt_stamp_coverage'], 'NDT stamp coverage')
    for name, limits in profile['streams'].items():
        value = report['streams'].get(name, {})
        require(value.get('unique_hz', 0) >= limits['minimum_hz'], name + ': unique rate')
        for metric in ('p95_age_ms', 'p99_age_ms', 'maximum_gap_ms'):
            require(value.get(metric) is not None and value[metric] <= limits[metric], name + ': ' + metric)
    require(report['drain_seconds'] <= profile['maximum_drain_seconds'], 'backlog drain')
    require(report['observer_cpu_cores'] <= profile['maximum_observer_cpu_cores'], 'observer CPU')
    resources = report['resources']
    require(resources.get('gpu_monitor_available', False), 'GPU telemetry unavailable')
    require(not resources['errors'], 'resource observation errors')
    require(resources['samples'] >= 10, 'resource sample coverage')
    require(resources.get('pss_observed', False), 'product PSS unavailable')
    require(resources['peak_pss_gib'] <= profile['maximum_product_pss_gib'], 'product PSS')
    require(resources['mean_cpu_cores'] <= profile['maximum_mean_cpu_cores'], 'product mean CPU')
    require(resources['maximum_cpu_cores'] <= resources['hardware']['logical_cpus'] * 1.05, 'physically impossible CPU observation')
    require(resources['p95_cpu_cores'] <= profile['maximum_p95_cpu_cores'], 'product p95 CPU')
    return failures


class Resources:
    def __init__(self, product, player, output, delivery, *, sample_pss=True, profile=False):
        self.groups = {'product': product.pid, 'player': player.pid}
        self.output, self.delivery = output, delivery
        self.rows, self.errors, self.previous = [], [], {}
        self.pss_cache = {}
        self.sample_pss = sample_pss
        self.profile = profile
        self.read_costs = {}
        self.observer_threads = {}
        self.finished = threading.Event()
        self.gpu = None
        executable = shutil.which('nvidia-smi')
        self.gpu_executable = executable
        self.gpu_log = (output / 'gpu.csv').open('w')
        if executable:
            self.gpu = subprocess.Popen([
                executable, '--query-gpu=name,driver_version,utilization.gpu,memory.used',
                '--format=csv,noheader,nounits', '-l', '1'], stdout=self.gpu_log,
                stderr=subprocess.STDOUT, start_new_session=True)
        if self.gpu is not None:
            self.groups['gpu_monitor'] = self.gpu.pid
        self.thread = threading.Thread(target=self.sample, daemon=True)
        self.thread.start()

    def read(self, path, *, binary=False):
        operation = path.read_bytes if binary else path.read_text
        clock = self.delivery.clock
        if not self.profile or clock is None or not self.delivery.window[0] <= clock <= self.delivery.window[1]:
            return operation()
        wall, cpu = time.monotonic(), time.thread_time()
        try:
            return operation()
        finally:
            elapsed, used = time.monotonic() - wall, time.thread_time() - cpu
            row = self.read_costs.setdefault(path.name, {'calls': 0, 'wall_seconds': 0,
                                                       'cpu_seconds': 0, 'maximum_wall_seconds': 0})
            row['calls'] += 1
            row['wall_seconds'] += elapsed
            row['cpu_seconds'] += used
            if elapsed > row['maximum_wall_seconds']:
                row.update(maximum_wall_seconds=elapsed, slowest_path=str(path))

    def sample(self):
        hz = os.sysconf('SC_CLK_TCK')
        sampler_begin = time.thread_time()
        while not self.finished.is_set():
            now = time.monotonic()
            groups = {name: {'cpu_cores': 0.0, 'pss_kib': 0, 'memory_refreshed': False, 'processes': []}
                      for name in self.groups}
            try:
                for entry in Path('/proc').iterdir():
                    if not entry.name.isdigit():
                        continue
                    try:
                        raw = self.read(entry / 'stat')
                        fields = raw.rsplit(') ', 1)[1].split()
                        group = next((name for name, pid in self.groups.items() if int(fields[2]) == pid), None)
                        if group is None:
                            continue
                        ticks = int(fields[11]) + int(fields[12])
                        captured_at = time.monotonic()
                        before = self.previous.get(entry.name, (captured_at, ticks))
                        cores = (ticks - before[1]) / hz / (captured_at - before[0]) if captured_at > before[0] else 0
                        self.previous[entry.name] = (captured_at, ticks)
                        cached = self.pss_cache.get(entry.name)
                        if self.sample_pss and (cached is None or now - cached[0] >= 5.0):
                            pss = next(int(line.split()[1]) for line in self.read(entry / 'smaps_rollup').splitlines()
                                       if line.startswith('Pss:'))
                            self.pss_cache[entry.name] = (now, pss)
                            groups[group]['memory_refreshed'] = True
                        else:
                            pss = cached[1] if cached else 0
                        label = raw.split('(', 1)[1].rsplit(')', 1)[0]
                        node = [arg.decode(errors='replace') for arg in self.read(entry / 'cmdline', binary=True).split(b'\0')
                                if arg.startswith((b'__node:=', b'__ns:='))]
                        groups[group]['cpu_cores'] += cores
                        groups[group]['pss_kib'] += pss
                        groups[group]['processes'].append({'pid': int(entry.name), 'name': label, 'node': node,
                                                           'cpu_cores': cores, 'pss_kib': pss})
                    except (FileNotFoundError, ProcessLookupError):
                        continue
                thread_rows = []
                for task in Path('/proc/self/task').iterdir():
                    try:
                        text = self.read(task / 'stat')
                        fields = text.rsplit(') ', 1)[1].split()
                        ticks = int(fields[11]) + int(fields[12])
                        captured_at = time.monotonic()
                        before = self.observer_threads.get(task.name, (captured_at, ticks))
                        cores = (ticks - before[1]) / hz / (captured_at - before[0]) if captured_at > before[0] else 0
                        self.observer_threads[task.name] = (captured_at, ticks)
                        thread_rows.append({'tid': int(task.name), 'name': text.split('(', 1)[1].rsplit(')', 1)[0], 'cpu_cores': cores})
                    except (FileNotFoundError, ProcessLookupError):
                        continue
                self.rows.append({'wall': time.monotonic(), 'sample_duration_seconds': time.monotonic() - now, 'observer_cpu_seconds': time.process_time(), 'sampler_cpu_seconds': time.thread_time() - sampler_begin, 'clock_ns': self.delivery.clock, 'observer_threads': thread_rows, **groups})
            except Exception as error:
                self.errors.append(repr(error))
            self.finished.wait(max(0.01, 1.0 - (time.monotonic() - now)))

    def finish(self):
        self.finished.set()
        self.thread.join(timeout=10)
        gpu_processes = []
        if self.gpu_executable:
            result = subprocess.run([self.gpu_executable, '--query-compute-apps=pid,used_gpu_memory',
                                     '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10)
            if result.returncode:
                self.errors.append('GPU process query failed: ' + result.stderr.strip())
            gpu_processes = list(csv.reader(result.stdout.splitlines()))
        if self.gpu is not None:
            if self.gpu.poll() not in (None, 0):
                self.errors.append('GPU monitor exited unsuccessfully')
            self.gpu.terminate()
            self.gpu.wait(timeout=10)
        self.gpu_log.close()
        (self.output / 'resources.json').write_text(json.dumps({'samples': self.rows, 'errors': self.errors}, indent=2) + '\n')
        selected = [row for row in self.rows if row['clock_ns'] is not None
                    and self.delivery.window[0] <= row['clock_ns'] <= self.delivery.window[1]]
        cpus = [row['product']['cpu_cores'] for row in selected]
        pids = {item['pid'] for row in self.rows for item in row['product']['processes']}
        gpu_rows = list(csv.reader((self.output / 'gpu.csv').read_text().splitlines()))
        weights = [b['wall'] - a['wall'] for a, b in zip(selected, selected[1:])]
        mean_cpu = sum(row['product']['cpu_cores'] * weight for row, weight in zip(selected[1:], weights)) / sum(weights) if weights else 0
        gpu_cpu = statistics.mean(row.get('gpu_monitor', {}).get('cpu_cores', 0) for row in selected) if selected else 0
        return {
            'gpu_monitor_cpu_cores': gpu_cpu,
            'gpu_monitor_available': bool(self.gpu_executable and gpu_rows),
            'samples': len(selected), 'errors': self.errors,
            'profiled_read_costs': self.read_costs,
            'pss_observed': self.sample_pss,
            'pss_sample_interval_seconds': 5.0 if self.sample_pss else None,
            'pss_refresh_rows': sum(row['product']['memory_refreshed'] for row in selected),
            'sampler_cpu_cores': ((selected[-1]['sampler_cpu_seconds'] - selected[0]['sampler_cpu_seconds']) /
                                  (selected[-1]['wall'] - selected[0]['wall'])) if len(selected) > 1 else 0,
            'observer_cpu_cores': ((selected[-1]['observer_cpu_seconds'] - selected[0]['observer_cpu_seconds']) /
                                   (selected[-1]['wall'] - selected[0]['wall']) + gpu_cpu) if len(selected) > 1 else 0,
            'mean_cpu_cores': mean_cpu,
            'maximum_cpu_cores': max(cpus, default=0),
            'p95_cpu_cores': percentile(cpus, .95) if cpus else 0,
            'peak_pss_gib': max((row['product']['pss_kib'] for row in selected), default=0) / 1024**2,
            'player_mean_cpu_cores': statistics.mean(row['player']['cpu_cores'] for row in selected) if selected else 0,
            'gpu_global_samples': gpu_rows,
            'product_gpu_terminal_processes': [row for row in gpu_processes if row and row[0].strip().isdigit() and int(row[0]) in pids],
            'product_gpu_memory_terminal_mib': sum(float(row[1]) for row in gpu_processes
                                                  if row and row[0].strip().isdigit() and int(row[0]) in pids),
            'hardware': {'cpu': next(line.split(':', 1)[1].strip() for line in Path('/proc/cpuinfo').read_text().splitlines()
                                     if line.startswith('model name')), 'logical_cpus': os.cpu_count(),
                         'kernel': platform.release(), 'memory_kib': int(Path('/proc/meminfo').read_text().splitlines()[0].split()[1]),
                         'load_average': os.getloadavg(), 'gpu_monitor': self.gpu_executable},
        }


def summarize(paths):
    reports = [json.loads(Path(path).read_text()) for path in paths]
    if len(reports) < 5 or any(item['probe'] or item['violations'] or not item.get('functional_passed') for item in reports):
        raise ValueError('Require at least five passing non-probe reports')
    if any(item['profile'] != reports[0]['profile'] for item in reports):
        raise ValueError('Profiles differ')
    first = reports[0]
    # Reports from the original 9.21.4 gate used a fixed Cyclone RMW.
    middleware = first.get('rmw_implementation', 'rmw_cyclonedds_cpp')
    for item in reports:
        if item.get('rmw_implementation', 'rmw_cyclonedds_cpp') != middleware:
            raise ValueError('Middleware implementations differ')
        if ('component_startup_seconds' in item) != ('component_startup_seconds' in first):
            raise ValueError('Startup protocols differ')
        if item.get('observer_default_qos_events') != first.get('observer_default_qos_events'):
            raise ValueError('Observer QoS event configuration differs')
        if (not item.get('input_sha256') or item['input_sha256'] != first['input_sha256'] or
                item['cache_mode'] != first['cache_mode']):
            raise ValueError('Input or cache modes differ')
        for key in ('cpu', 'logical_cpus', 'kernel', 'memory_kib'):
            if item['resources']['hardware'][key] != first['resources']['hardware'][key]:
                raise ValueError('Hardware differs: ' + key)
        if {tuple(row[:2]) for row in item['resources']['gpu_global_samples']} != {
                tuple(row[:2]) for row in first['resources']['gpu_global_samples']}:
            raise ValueError('GPU or driver differs')
    def spread(values):
        return {'median': statistics.median(values), 'minimum': min(values), 'maximum': max(values)}
    return {'runs': len(reports), 'profile': reports[0]['profile'], 'rmw_implementation': middleware,
            'clock_pace': spread([item['clock_pace'] for item in reports]),
            'product_mean_cpu_cores': spread([item['resources']['mean_cpu_cores'] for item in reports]),
            'product_peak_pss_gib': spread([item['resources']['peak_pss_gib'] for item in reports]),
            'streams': {name: {metric: spread([item['streams'][name][metric] for item in reports])
                               for metric in ('unique_hz', 'p95_age_ms', 'p99_age_ms', 'maximum_gap_ms')}
                        for name in reports[0]['profile']['streams']}}


if __name__ == '__main__':
    print(json.dumps(summarize(sys.argv[1:]), indent=2))
