# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Check the real SIMPL launch parameters against its indexed model provider."""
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
LAUNCH, PARAMS, MANIFEST = [Path(r.Rlocation(arg)) for arg in sys.argv[1:]]
sys.argv[1:] = []


def resolve(context, expression):
    return perform_substitutions(context, parse_substitution(expression))


class SimplResources(unittest.TestCase):
    def test_indexed_defaults_and_separate_engine_path(self):
        share = Path(get_package_share_directory("autoware_simpl_prediction_models"))
        document = ET.parse(LAUNCH)
        defaults = {arg.attrib["name"]: arg.attrib["default"] for arg in document.iter("arg") if "default" in arg.attrib}
        self.assertNotIn("data_path", defaults)
        context = LaunchContext()
        for key in ["model_path", "engine_path"]:
            context.launch_configurations[key] = resolve(context, defaults[key])
        detector = yaml.safe_load(PARAMS.read_text())["/**"]["ros__parameters"]["detector"]
        onnx = Path(resolve(context, detector["onnx_path"]))
        engine = Path(resolve(context, detector["engine_path"]))
        self.assertEqual(onnx, share / "simpl.onnx")
        self.assertEqual(onnx.stat().st_size, 10762674)
        self.assertFalse(engine.is_relative_to(share))
        self.assertEqual(engine.suffix, ".engine")
        self.assertEqual(detector["precision"], "fp32")
        dependencies = [e.text for e in ET.parse(MANIFEST).findall("exec_depend")]
        self.assertIn("autoware_simpl_prediction_models", dependencies)

    def test_export_shape_contract_matches_component_defaults(self):
        params = yaml.safe_load(PARAMS.read_text())["/**"]["ros__parameters"]
        for key, value in {"max_num_agent": 50, "num_past": 8, "max_num_polyline": 300, "max_num_point": 10}.items():
            self.assertEqual(params["preprocess"][key], value)
        self.assertEqual(len(params["preprocess"]["labels"]), 5)
        self.assertEqual(params["postprocess"]["num_mode"], 6)
        self.assertEqual(params["postprocess"]["num_future"], 80)
        share = Path(get_package_share_directory("autoware_simpl_prediction_models"))
        self.assertEqual(yaml.safe_load((share / "deploy_metadata.yaml").read_text())["version"], "v0.1")


if __name__ == "__main__":
    unittest.main()
