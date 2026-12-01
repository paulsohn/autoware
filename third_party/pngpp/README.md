# PNG++ provider

This independent module supplies PNG++ 0.2.10 headers for C++ consumers.
MODULE.bazel pins the [upstream archive](https://download.savannah.nongnu.org/releases/pngpp/png++-0.2.10.tar.gz)
with SHA-256 998af216ab16ebb88543fbaa2dbb9175855e944775b66f2996fc945c8444eee1.
Upstream's COPYING governs the downloaded code. Consumers depend on @pngpp and
use the rosdistro libpng shared owner in their runtime dependency collection.
Root selects the concrete codec and toolchain versions.

The original suite uses seven C++ programs, its original fixtures and test.sh.
The adapter runs all 1566 checks in a writable test directory. Modern libpng/zlib
can encode equivalent PNGs differently; RGB-to-gray rounding can also differ.
test_vectors.patch changes only the conversion-vector comparison. It first tries
exact bytes, then compare_png independently decodes the PNG using Python's
standard library. Metadata, color and alpha remain exact. Only a color-to-gray
conversion permits at most one sample unit in the gray channel. Pure-gray
identity conversions and other original checks retain exact samples.
Production PNG++ headers and reference vectors remain unchanged.

```sh
bazel test --config=runtime --config=no-agnocast --test_output=errors \
  @pngpp//:original_test @pngpp//:comparator_test
```

All 1566 checks and both comparator test methods pass with libpng
1.6.58.bcr.1.rcr.0 and zlib 1.3.2.bcr.2.rcr.0. The comparator tests independently
exercise PNG filters and rejected color, alpha, metadata and excessive-rounding
changes. See the [integration experiment](../../docs/bazel/JOURNAL.md#phase-9211-pngpp)
for the observed failures and numerical comparison boundary.
