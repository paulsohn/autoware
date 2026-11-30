# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
import math
import unittest

import numpy as np
import tf_transformations as tf


class TransformTest(unittest.TestCase):
    def test_identity_and_zero_quaternion(self):
        for q in ([0., 0., 0., 1.], [0., 0., 0., 0.]):
            np.testing.assert_allclose(tf.quaternion_matrix(q), np.eye(4))

    def test_yaw_rotation_and_round_trip(self):
        q = tf.quaternion_from_euler(0., 0., math.pi / 2)
        matrix = tf.quaternion_matrix(q)
        np.testing.assert_allclose(matrix @ [2., 0., 0., 1.], [0., 2., 0., 1.], atol=1e-12)
        np.testing.assert_allclose(tf.quaternion_matrix(tf.quaternion_from_matrix(matrix)), matrix, atol=1e-12)


if __name__ == '__main__':
    unittest.main()
