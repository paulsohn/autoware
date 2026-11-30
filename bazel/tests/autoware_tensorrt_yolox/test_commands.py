# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Exercise installed YOLOX preparation, saving and default-window commands."""
import hashlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from PIL import Image
from third_party.graphics_runtime.x11 import X11

MODE = sys.argv.pop(1)
X11_LIBRARY = str(Path(sys.argv.pop(1)).resolve()) if MODE == 'gui' else None
MODEL = 'yolox-sPlus-opt.onnx'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def snapshot(path):
    return path.stat().st_size, path.stat().st_mtime_ns, digest(path)


def environment():
    env = dict(os.environ)
    if 'LD_PRELOAD' in env:
        raise RuntimeError('The installed commands must own their SDK setup')
    # This is the installed public command's ordinary indexed environment,
    # not a test-only SDK preload or wrapper around the executable.
    for variable in ('LD_LIBRARY_PATH', 'AMENT_PREFIX_PATH'):
        env[variable] = os.pathsep.join(str(Path(path).absolute())
            for path in env.get(variable, '').split(os.pathsep) if path)
    if MODE != 'gui':
        for variable in ('DISPLAY', 'XAUTHORITY', 'WAYLAND_DISPLAY'):
            env.pop(variable, None)
    return env


class SingleImageCommand(unittest.TestCase):
    def test_infers_renders_and_exits(self):
        self.assertIn(MODE, ('save', 'gui'))
        package = 'autoware_tensorrt_yolox'
        executable = Path(get_package_prefix(package)) / 'lib' / package / 'yolox_single_image_inference'
        source_image = Path(get_package_share_directory(package)) / 'test/test_image.jpg'
        source_model = Path(get_package_share_directory(package + '_models')) / MODEL
        self.assertTrue(executable.is_file(), executable)
        source_identity = snapshot(source_model)
        print(f'mode={MODE} model={MODEL} precision=fp16 model_sha256={source_identity[2]}', flush=True)
        with Image.open(source_image) as decoded:
            source_pixels = decoded.convert('RGB')
        original_red = sum(pixel == (255, 0, 0) for pixel in source_pixels.get_flattened_data())
        x11 = None
        if MODE == 'gui':
            self.assertTrue(os.environ.get('DISPLAY'), 'GUI gate requires an authenticated X11 display')
            x11 = X11(X11_LIBRARY)
        try:
            with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile(mode='w+') as log:
                work = Path(directory)
                model = work / MODEL
                image = work / 'input.jpg'
                output = work / 'annotated.png'
                # This legacy command places its engine beside the supplied model.
                # Stage a writable cache copy, leaving indexed provider files immutable.
                shutil.copyfile(source_model, model)
                shutil.copyfile(source_image, image)
                self.assertEqual(digest(model), source_identity[2])
                arguments = [str(executable.absolute()), '--ros-args',
                    '-p', f'image_path:={image}', '-p', f'model_path:={model}',
                    '-p', 'precision:=fp16', '-p', f'output_image_path:={output}']
                if MODE == 'save':
                    arguments.extend(['-p', 'save_image:=true'])
                # GUI deliberately omits save_image to exercise its original false default.
                process = subprocess.Popen(arguments, cwd=work, env=environment(),
                    stdout=log, stderr=subprocess.STDOUT)

                def logs():
                    return os.pread(log.fileno(), os.fstat(log.fileno()).st_size, 0).decode(errors='replace')

                artifacts = Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR'])
                try:
                    if x11:
                        deadline = time.monotonic() + 150
                        window = None
                        while time.monotonic() < deadline and not window:
                            self.assertIsNone(process.poll(), logs())
                            window = x11.find(x11.root, 'inference image')
                            time.sleep(0.1)
                        self.assertTrue(window, 'Single-image window never appeared: ' + logs())
                        self.assertFalse(output.exists(), 'Default mode should wait for a key before saving')
                        width, height = x11.size(window)
                        x11.lib.XSetInputFocus(x11.display, window, 1, 0)
                        keycode = x11.lib.XKeysymToKeycode(x11.display, ord('q'))
                        x11.send(window, 2, width // 2, height // 2, keycode)
                        x11.send(window, 3, width // 2, height // 2, keycode)
                    self.assertEqual(process.wait(timeout=150), 0, logs())
                    self.assertTrue(output.is_file(), logs())
                    shutil.copyfile(output, artifacts / f'yolox_{MODE}.png')
                    with Image.open(output) as rendered:
                        self.assertEqual(rendered.format, 'PNG')
                        self.assertEqual(rendered.size, source_pixels.size)
                        pixels = rendered.convert('RGB')
                    # The original street sample contains cars/trucks/people. Require
                    # actual red bounding-box pixels, not merely copying the input image.
                    annotated_red = sum(pixel == (255, 0, 0) for pixel in pixels.get_flattened_data())
                    self.assertGreater(annotated_red, original_red + 100, logs())
                    engine = model.with_suffix('.engine')
                    self.assertTrue(engine.is_file(), logs())
                    self.assertGreater(engine.stat().st_size, 0)
                    self.assertEqual(digest(model), source_identity[2])
                    self.assertEqual(snapshot(source_model), source_identity)
                finally:
                    if process.poll() is None:
                        process.send_signal(signal.SIGINT)
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
                    (artifacts / 'command.log').write_text(logs())
        finally:
            if x11:
                x11.close()


class NodeCommand(unittest.TestCase):
    def test_prepares_cold_cache_and_reuses_warm_cache(self):
        package = 'autoware_tensorrt_yolox'
        executable = Path(get_package_prefix(package)) / 'lib' / package / 'autoware_tensorrt_yolox_node_exe'
        resources = Path(get_package_share_directory(package)).resolve()
        models = Path(get_package_share_directory(package + '_models')).resolve()
        source_model = models / MODEL
        source_identity = snapshot(source_model)
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            engine = work / 'node.engine'
            args = [str(executable.absolute()), '--ros-args', '--params-file',
                str(resources / 'config/yolox_s_plus_opt.param.yaml')]
            for key, value in {
                'model_path': source_model,
                'engine_path': engine,
                'label_path': models / 'label.txt',
                'roi_remap_path': resources / 'config/roi_label_remap.csv',
                'precision': 'fp16',
                'is_roi_overlap_segmentation': 'false',
                'builder_optimization_level': 0,
                'build_only': 'true',
            }.items():
                args.extend(['-p', f'{key}:={value}'])
            identity = None
            for phase in ('cold', 'warm'):
                result = subprocess.run(args, cwd=work, env=environment(), text=True,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=150)
                (Path(os.environ['TEST_UNDECLARED_OUTPUTS_DIR']) / f'node_{phase}.log').write_text(result.stdout)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn('TensorRT engine file is built and exit.', result.stdout)
                self.assertTrue(engine.is_file(), result.stdout)
                self.assertGreater(engine.stat().st_size, 0)
                if identity is not None:
                    self.assertEqual(snapshot(engine), identity, 'Warm preparation rewrote the cache')
                identity = snapshot(engine)
                self.assertEqual(snapshot(source_model), source_identity)


if __name__ == '__main__':
    unittest.main(defaultTest='NodeCommand' if MODE == 'node' else 'SingleImageCommand')
