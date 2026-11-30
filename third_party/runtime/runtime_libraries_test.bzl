"""Analysis checks for conflicting runtime library destinations."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")

def _conflict_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Conflicting runtime library: lib/libruntime_inner.so.1")
    return analysistest.end(env)

runtime_conflict_test = analysistest.make(_conflict_test_impl, expect_failure = True)
