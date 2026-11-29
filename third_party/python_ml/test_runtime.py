# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Qualify CPU numerical wheels with the selected Python and GNU C++ runtime."""
import ctypes
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest

from python.runfiles import runfiles
from python_ml_runtime import preload_gnu_unwinder


class CpuLearningRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        os.environ['NUMBA_CACHE_DIR'] = cls.directory.name
        resolver = runfiles.Create()
        cls.unwinder = preload_gnu_unwinder()
        library = Path(resolver.Rlocation(sys.argv[2])).resolve(strict=True)
        cls.stdlib = ctypes.CDLL(str(library), mode=ctypes.RTLD_GLOBAL)
        cls.stdlib_path = library

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_torch_cpu_autograd_and_checkpoint(self):
        import numpy as np
        import torch
        self.assertIsNone(torch.version.cuda)
        torch.set_num_threads(1)
        model = torch.nn.Linear(2, 1, bias=False, dtype=torch.float64)
        with torch.no_grad():
            model.weight.copy_(torch.tensor([[2.0, -1.0]], dtype=torch.float64))
        x = torch.from_numpy(np.array([[3.0, 4.0]], dtype=np.float64)).requires_grad_()
        model(x).sum().backward()
        np.testing.assert_allclose(x.grad.numpy(), [[2.0, -1.0]])
        checkpoint = io.BytesIO()
        torch.save(model.state_dict(), checkpoint)
        checkpoint.seek(0)
        restored = torch.nn.Linear(2, 1, bias=False, dtype=torch.float64)
        restored.load_state_dict(torch.load(checkpoint, weights_only=True, map_location='cpu'))
        np.testing.assert_allclose(restored(x).detach().numpy(), [[2.0]])
        mappings = Path('/proc/self/maps').read_text()
        self.assertIn(str(self.stdlib_path), mappings)
        loaded = {line.split()[-1] for line in mappings.splitlines() if 'libstdc++.so' in line}
        self.assertEqual(loaded, {str(self.stdlib_path)})

    def test_numba_native_jit(self):
        import numba
        import numpy as np
        native = numba.njit(lambda x: x @ x)
        samples = np.array([1.0, 2.0, 3.0])
        self.assertEqual(native(samples), 14.0)
        self.assertTrue(native.nopython_signatures)
        self.assertTrue(next(iter(native.inspect_asm().values())))

    def test_sklearn_scipy_and_serialization(self):
        import joblib
        import numpy as np
        from scipy import linalg
        from sklearn.linear_model import LinearRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import PolynomialFeatures
        x = np.arange(8, dtype=float).reshape(-1, 1)
        y = 3 * x[:, 0] ** 2 - 2 * x[:, 0] + 1
        estimator = make_pipeline(PolynomialFeatures(2), LinearRegression())
        estimator.fit(x, y)
        checkpoint = io.BytesIO()
        joblib.dump(estimator, checkpoint)
        checkpoint.seek(0)
        np.testing.assert_allclose(joblib.load(checkpoint).predict(x), y, atol=1e-10)
        np.testing.assert_allclose(linalg.solve([[2.0, 0], [0, 4.0]], [4, 8]), [2, 2])

    def test_simulator_serialization_and_plotting(self):
        import plotly.graph_objects as go
        import simplejson
        self.assertEqual(simplejson.loads(simplejson.dumps({'speed': 3.0})), {'speed': 3.0})
        figure = go.Figure(data=[go.Scatter(x=[0, 1], y=[1, 2])])
        self.assertEqual(simplejson.loads(figure.to_json())['data'][0]['y'], [1, 2])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
