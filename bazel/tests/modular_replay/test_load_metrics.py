# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""The load gate must reject missing work and a slow input generator."""
import copy
import json
from pathlib import Path
import sys
import struct
from types import SimpleNamespace
import unittest
import tempfile
from unittest.mock import patch

from load_metrics import Delivery, Resources, violations, cdr_stamp, cdr_count, cdr_cloud_size, summarize

PROFILE = json.loads(Path(sys.argv.pop(1)).read_text())


def message(seconds, clock=False):
    stamp = SimpleNamespace(sec=int(seconds), nanosec=round((seconds % 1) * 1e9))
    return SimpleNamespace(clock=stamp) if clock else SimpleNamespace(header=SimpleNamespace(stamp=stamp))


class LoadMetricsTest(unittest.TestCase):
    def capture(self, wall_scale=1, repeat_stamp=False):
        profile = dict(PROFILE, warmup_seconds=0, end_margin_seconds=0)
        inventory = {'topics': {'/clock': {'first_clock_ns': 0, 'last_clock_ns': 2_000_000_000}}}
        with patch('load_metrics.time.monotonic', return_value=0):
            capture = Delivery(profile, inventory)
        for tick in range(21):
            seconds = tick / 10
            with patch('load_metrics.time.monotonic', return_value=seconds * wall_scale):
                capture.observe('/clock', message(seconds, clock=True))
                capture.observe('/sample', message(0 if repeat_stamp else seconds))
        return capture.report({'/sample': {int(tick * 100_000_000) for tick in range(21)}})

    def test_cdr_header_and_sequence_in_both_encodings(self):
        for endian, encoding in [('<', b'\x00\x01\x00\x00'), ('>', b'\x00\x00\x00\x00')]:
            payload = encoding + struct.pack(endian + 'iII', 7, 23, 4) + b'map\x00'
            self.assertEqual(cdr_stamp(payload), 7_000_000_023)
            self.assertEqual(cdr_count(payload + struct.pack(endian + 'I', 3)), 3)
            self.assertEqual(cdr_cloud_size(payload + struct.pack(endian + 'II', 2, 13)), 26)
        with self.assertRaises(ValueError):
            cdr_stamp(b'\x00\x07' + b'\x00' * 10)

    def test_summary_rejects_unfinished_functional_work(self):
        with tempfile.TemporaryDirectory() as root:
            paths = []
            for index in range(5):
                path = Path(root) / (str(index) + '.json')
                path.write_text(json.dumps({'probe': False, 'violations': [], 'functional_passed': False}))
                paths.append(path)
            with self.assertRaises(ValueError):
                summarize(paths)

    def test_slow_generator_is_not_a_realtime_pass(self):
        self.assertAlmostEqual(self.capture(wall_scale=10)['clock_pace'], .1)
        self.assertAlmostEqual(self.capture()['clock_pace'], 1)

    def test_summary_requires_same_input_and_hardware(self):
        report = {'probe': False, 'violations': [], 'functional_passed': True,
                  'profile': {'streams': {}}, 'input_sha256': 'abc', 'cache_mode': 'warm',
                  'clock_pace': 1, 'resources': {'mean_cpu_cores': 1, 'peak_pss_gib': 2,
                  'hardware': {'cpu': 'cpu', 'logical_cpus': 32, 'kernel': 'kernel', 'memory_kib': 1024},
                  'gpu_global_samples': [['gpu', 'driver', '1', '100']]}}
        with tempfile.TemporaryDirectory() as root:
            paths = [Path(root) / (str(index) + '.json') for index in range(5)]
            for path in paths:
                path.write_text(json.dumps(report))
            self.assertEqual(summarize(paths)['runs'], 5)
            for changed in [dict(report, input_sha256='different'),
                            dict(report, rmw_implementation='rmw_agnocast'),
                            dict(report, component_startup_seconds=5.0),
                            dict(report, observer_default_qos_events=True),
                            dict(report, resources=dict(report['resources'], hardware=dict(
                                report['resources']['hardware'], cpu='different')))]:
                paths[-1].write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    summarize(paths)

    def test_repeated_stamp_cannot_hide_missing_frames(self):
        report = self.capture(repeat_stamp=True)
        self.assertEqual(report['streams']['/sample']['messages'], 21)
        self.assertEqual(report['streams']['/sample']['unique_stamps'], 1)
        self.assertLess(report['input_delivery']['/sample']['fraction'], .05)

    def test_delayed_stream_retains_its_age(self):
        profile = dict(PROFILE, warmup_seconds=0, end_margin_seconds=0)
        inventory = {'topics': {'/clock': {'first_clock_ns': 0, 'last_clock_ns': 2_000_000_000}}}
        capture = Delivery(profile, inventory)
        capture.observe('/clock', message(2, clock=True))
        capture.observe('/sample', message(1))
        self.assertEqual(capture.report({})['streams']['/sample']['p95_age_ms'], 1000)

    def test_impossible_cpu_observation_cannot_pass(self):
        report = self.capture()
        report.update(ndt_stamp_coverage=1, drain_seconds=0, observer_cpu_cores=0,
                      resources={'samples': 20, 'errors': [], 'peak_pss_gib': 1,
                                 'mean_cpu_cores': 10, 'p95_cpu_cores': 20,
                                 'maximum_cpu_cores': 58, 'hardware': {'logical_cpus': 32},
                                 'gpu_monitor_available': True, 'pss_observed': True})
        self.assertIn('physically impossible CPU observation', violations(report, dict(PROFILE, streams={})))

    def test_missing_resource_observation_cannot_pass(self):
        report = self.capture()
        report.update(ndt_stamp_coverage=1, drain_seconds=0, observer_cpu_cores=0,
                      resources={'hardware': {'logical_cpus': 32}, 'maximum_cpu_cores': 0, 'samples': 0, 'errors': ['denied'], 'peak_pss_gib': 0,
                                 'mean_cpu_cores': 0, 'p95_cpu_cores': 0})
        failed = violations(report, dict(PROFILE, streams={}))
        self.assertIn('resource sample coverage', failed)
        self.assertIn('resource observation errors', failed)
        self.assertIn('product PSS unavailable', failed)

    def test_missing_pss_is_not_zero_memory(self):
        report = self.capture()
        report.update(ndt_stamp_coverage=1, drain_seconds=0, observer_cpu_cores=0,
                      resources={'samples': 20, 'errors': [], 'peak_pss_gib': 1,
                                 'mean_cpu_cores': 1, 'p95_cpu_cores': 1,
                                 'maximum_cpu_cores': 1, 'hardware': {'logical_cpus': 32},
                                 'gpu_monitor_available': True, 'pss_observed': True})
        profile = dict(PROFILE, streams={})
        self.assertEqual(violations(report, profile), [])
        report['resources'].update(pss_observed=False, peak_pss_gib=0)
        self.assertEqual(violations(report, profile), ['product PSS unavailable'])

    def test_required_delivery_fails_without_qos_warning_callbacks(self):
        report = self.capture()
        report.update(ndt_stamp_coverage=1, drain_seconds=0, observer_cpu_cores=0,
                      resources={'samples': 20, 'errors': [], 'peak_pss_gib': 1,
                                 'mean_cpu_cores': 1, 'p95_cpu_cores': 1,
                                 'maximum_cpu_cores': 1, 'hardware': {'logical_cpus': 32},
                                 'gpu_monitor_available': True, 'pss_observed': True})
        report['streams'].pop('/sample')
        profile = dict(PROFILE, streams={'/sample': {'minimum_hz': 1, 'p95_age_ms': 300,
                        'p99_age_ms': 500, 'maximum_gap_ms': 300}})
        self.assertIn('/sample: unique rate', violations(report, profile))

    def test_profiled_reads_preserve_content_and_measure_cost(self):
        resources = Resources.__new__(Resources)
        resources.profile = True
        resources.delivery = SimpleNamespace(clock=1, window=(0, 2))
        resources.read_costs = {}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'stat'
            path.write_text('payload')
            with patch('load_metrics.time.monotonic', side_effect=[10, 12]), \
                    patch('load_metrics.time.thread_time', side_effect=[1, 1.25]):
                self.assertEqual(resources.read(path), 'payload')
            self.assertEqual(resources.read_costs['stat']['wall_seconds'], 2)
            self.assertEqual(resources.read_costs['stat']['cpu_seconds'], .25)
            resources.profile = False
            self.assertEqual(resources.read(path, binary=True), b'payload')
            self.assertEqual(resources.read_costs['stat']['calls'], 1)

    def test_profiled_reads_preserve_io_errors(self):
        resources = Resources.__new__(Resources)
        resources.profile = True
        resources.delivery = SimpleNamespace(clock=1, window=(0, 2))
        resources.read_costs = {}
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(FileNotFoundError):
                resources.read(Path(root) / 'missing')
        self.assertEqual(resources.read_costs['missing']['calls'], 1)


if __name__ == '__main__':
    unittest.main()
