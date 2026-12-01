"""The resource partition must not transfer models or executable installations."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")

def _reject_models_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Model packages must stay software-owned")
    return analysistest.end(env)

def _reject_code_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, "Resource package must contain only its own share and package marker")
    return analysistest.end(env)

reject_models_test = analysistest.make(_reject_models_impl, expect_failure = True)
reject_code_test = analysistest.make(_reject_code_impl, expect_failure = True)
