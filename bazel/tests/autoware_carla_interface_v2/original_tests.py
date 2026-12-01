# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Run the original suite with real prerequisites and reject skipped checks."""
import importlib
import sys

import pytest


class RequireExecutedTests:
    def __init__(self):
        self.skipped = []

    def pytest_collectreport(self, report):
        if report.skipped:
            self.skipped.append(report.nodeid)

    def pytest_runtest_logreport(self, report):
        if report.skipped:
            self.skipped.append(report.nodeid)

    def pytest_sessionfinish(self, session, exitstatus):
        if self.skipped:
            print("Required checks were skipped: " + ", ".join(self.skipped), file=sys.stderr)
            session.exitstatus = pytest.ExitCode.TESTS_FAILED


if __name__ == "__main__":
    # Original conftest.py omits whole files when dependencies are absent.
    for module in (
        "typesafe_carla.carla", "rclpy", "ament_index_python",
        "autoware_control_msgs", "autoware_perception_msgs", "autoware_vehicle_msgs",
        "geometry_msgs", "yaml", "pyproj", "hilspy",
    ):
        importlib.import_module(module)
    raise SystemExit(pytest.main(["-q", *sys.argv[1:]], plugins=[RequireExecutedTests()]))
