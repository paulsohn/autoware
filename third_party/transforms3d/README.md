# transforms3d

Pin the pure-Python transforms3d 0.4.2 source archive by SHA256. Its PyInfo target
uses the same pip_ros NumPy owner as tf_transformations and the visualizer;
there is no second wheel environment. The root selects this module to satisfy
the direct import missing from tf_transformations 1.1.1-3.rcr.2's declaration.

Qualify it through //third_party/tf_transformations:math_test and the visualizer
marker/entrypoint suite. Both math cases and the three visualizer marker/entrypoint cases pass with the
selected Python/NumPy environment; see docs/bazel/JOURNAL.md in the root project.
