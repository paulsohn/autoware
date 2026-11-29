# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Resolve VAD's real launcher/config inputs against its indexed model package."""
import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchContext
from launch.frontend.parse_substitution import parse_substitution
from launch.utilities import perform_substitutions
import launch_ros.substitutions  # noqa: F401
from python.runfiles import runfiles
import yaml

resolver = runfiles.Create()
LAUNCH, PARAMS, MANIFEST = [Path(resolver.Rlocation(value)) for value in sys.argv[1:]]
sys.argv[1:] = []


def resolve(context, expression):
    return perform_substitutions(context, parse_substitution(expression))


class VadResources(unittest.TestCase):
    def test_indexed_networks_and_separate_engine_outputs(self):
        share = Path(get_package_share_directory('autoware_tensorrt_vad_models'))
        defaults = {arg.attrib['name']: arg.attrib['default'] for arg in ET.parse(LAUNCH).iter('arg') if 'default' in arg.attrib}
        self.assertNotIn('data_path', defaults)
        self.assertEqual(defaults['plugins_path'], '$(find-pkg-share autoware_tensorrt_plugins)')
        context = LaunchContext()
        for key in ['model_path', 'engine_cache_path']:
            context.launch_configurations[key] = resolve(context, defaults[key])
        self.assertEqual(Path(context.launch_configurations['model_path']), share)
        params = yaml.safe_load(PARAMS.read_text())['/**']['ros__parameters']
        metadata = Path(resolve(context, params['model_param_path']))
        self.assertEqual(metadata, share / 'vad-carla-tiny.param.json')
        models = json.loads(metadata.read_text())['model_files']
        for name, settings in params['model_params']['nets'].items():
            onnx = Path(resolve(context, settings['onnx_path']))
            engine = Path(resolve(context, settings['engine_path']))
            self.assertEqual(onnx, share / models[name])
            self.assertTrue(onnx.is_file())
            self.assertFalse(engine.is_relative_to(share))
            self.assertEqual(engine.parent, Path(context.launch_configurations['engine_cache_path']))
            self.assertEqual(engine.suffix, '.engine')
            self.assertEqual(settings['precision'], 'fp16' if name == 'backbone' else 'fp32')
        self.assertIn('autoware_tensorrt_vad_models', [e.text for e in ET.parse(MANIFEST).findall('exec_depend')])

    def test_metadata_camera_classes_and_head_connections(self):
        share = Path(get_package_share_directory('autoware_tensorrt_vad_models'))
        model = json.loads((share / 'vad-carla-tiny.param.json').read_text())
        params = yaml.safe_load(PARAMS.read_text())['/**']['ros__parameters']
        self.assertEqual(params['node_params']['num_cameras'], model['input_specs']['num_cameras'])
        self.assertEqual(len(params['node_params']['use_raw']), model['input_specs']['num_cameras'])
        for key, classes in [('map', 'map_classes'), ('object', 'object_classes')]:
            self.assertEqual(len(params['model_params'][key + '_confidence_thresholds']), len(model['class_definitions'][classes]))
        networks = params['model_params']['nets']
        for name in ['head', 'head_no_prev']:
            self.assertEqual(networks[name]['inputs']['net'], networks['backbone']['name'])
            self.assertEqual(networks[name]['inputs']['name'], 'out.0')
            self.assertEqual(networks[name]['inputs']['input_feature'], 'mlvl_feats.0')
        self.assertEqual(model['model_name'], 'vad-carla-tiny')
        self.assertEqual(model['input_specs']['camera_order'], ['FRONT', 'BACK', 'FRONT_LEFT', 'BACK_LEFT', 'FRONT_RIGHT', 'BACK_RIGHT'])


if __name__ == '__main__':
    unittest.main()
