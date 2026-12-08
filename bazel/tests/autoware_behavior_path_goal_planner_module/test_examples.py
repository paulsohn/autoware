# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import json
import os
from pathlib import Path
import re
import subprocess
import shutil
import tempfile
import unittest

from ament_index_python.packages import get_package_prefix
from PIL import Image


class GoalExamples(unittest.TestCase):
    def test_both_indexed_map_examples_render_candidate_paths(self):
        prefix = Path(get_package_prefix('autoware_behavior_path_goal_planner_module'))
        for name in ('plot_map_case1', 'plot_map_case2'):
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix='plot example ') as directory:
                output = Path(directory)
                environment = dict(os.environ)
                for variable in ('LD_LIBRARY_PATH', 'AMENT_PREFIX_PATH'):
                    environment[variable] = os.pathsep.join(str(Path(path).resolve())
                        for path in environment.get(variable, '').split(os.pathsep) if path)
                environment['MPLBACKEND'] = 'module://capture_backend'
                environment['PYTHONPATH'] = os.pathsep.join(filter(None, [
                    str(Path(__file__).absolute().parent), environment.get('PYTHONPATH')]))
                environment['MPLCONFIGDIR'] = str(output / 'matplotlib')
                environment['GOAL_EXAMPLE_OUTPUT'] = str(output)
                command = prefix / 'lib/autoware_behavior_path_goal_planner_module' / name
                result = subprocess.run([str(command)], cwd=directory, env=environment,
                                        capture_output=True, text=True, timeout=120)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                paths = re.search(r'filtered (\d+)/(\d+) paths', result.stdout)
                self.assertIsNotNone(paths, result.stdout)
                self.assertGreater(int(paths.group(1)), 0)
                artifacts = Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR']) / name
                artifacts.mkdir(parents=True, exist_ok=True)
                (artifacts / 'console.txt').write_text(result.stdout + result.stderr)
                figures = json.loads((output / 'figures.json').read_text())
                self.assertTrue(figures)
                self.assertTrue(any(len(axes) >= 2 and all(lines > 0 for lines in axes)
                                    for axes in figures), figures)
                images = list(output.glob('figure-*.png'))
                self.assertTrue(images, figures)
                for image_path in images:
                    shutil.copyfile(image_path, artifacts / image_path.name)
                    with Image.open(image_path) as image:
                        image.load()
                        self.assertGreater(image.width, 100)
                        self.assertTrue(any(low != high for low, high
                                            in image.convert('RGB').getextrema()))


if __name__ == '__main__':
    unittest.main()
