# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Resolve both real planner profiles through the flat model resource index."""
import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchContext
from launch.frontend.parse_substitution import parse_substitution
from launch.utilities import perform_substitutions
import launch_ros.substitutions  # noqa: F401 (register indexed resource substitutions)
from python.runfiles import runfiles
import yaml

r = runfiles.Create()
PARENT_FILES = [Path(r.Rlocation(p)) for arg in sys.argv[1:] for p in arg.split()]
sys.argv[1:] = []


class DiffusionResources(unittest.TestCase):
    def test_flat_model_defaults_and_runtime_dependencies(self):
        models = Path(get_package_share_directory("autoware_diffusion_planner_models"))
        self.assertEqual(json.loads((models / "diffusion_planner.param.json").read_text())["major_version"], 5)
        for package, relative in [
            ("autoware_diffusion_planner", "config/diffusion_planner.param.yaml"),
            ("autoware_planning_config", "config/neural_net_planner/diffusion_planner.param.yaml"),
        ]:
            share = Path(get_package_share_directory(package))
            model = yaml.safe_load((share / relative).read_text())["/**"]["ros__parameters"]["model"]
            resolved = Path(perform_substitutions(LaunchContext(), parse_substitution(model["base_model_directory"])))
            self.assertEqual(resolved, models)
            names = [model["args_filename"], model["single_step_model"]["onnx_model_filename"]]
            names += [model["multi_step_model"][key] for key in [
                "encoder_onnx_model_filename", "decoder_onnx_model_filename", "turn_indicator_onnx_model_filename"
            ]]
            for name in names:
                self.assertTrue((resolved / name).is_file(), name)
            dependencies = [e.text for e in ET.parse(share / "package.xml").findall("exec_depend")]
            self.assertIn("autoware_diffusion_planner_models", dependencies)

    def test_no_model_data_path_propagation(self):
        standalone = Path(get_package_share_directory("autoware_diffusion_planner")) / "launch/diffusion_planner.launch.xml"
        self.assertEqual(len(PARENT_FILES), 2)
        for path in [standalone, *PARENT_FILES]:
            arguments = [e.attrib["name"] for e in ET.parse(path).iter("arg")]
            self.assertNotIn("data_path", arguments, str(path))


if __name__ == "__main__":
    unittest.main()
