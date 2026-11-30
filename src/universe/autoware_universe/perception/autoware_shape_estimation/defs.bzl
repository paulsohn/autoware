"""Keep CPU commands plain and initialize the learned command's declared SDK."""

load("@rules_cc//cc:defs.bzl", "cc_binary")
load("@tensorrt//:defs.bzl", "tensorrt_cc_binary")

def shape_estimation_cc_binary(name, srcs, **kwargs):
    native.alias(
        name = name + "_gpu_main",
        actual = srcs[0],
        target_compatible_with = select({
            Label("//:cuda_enabled"): [],
            "//conditions:default": ["@platforms//:incompatible"],
        }),
    )
    tensorrt_cc_binary(
        name = "gpu/" + name,
        srcs = [":" + name + "_gpu_main"],
        **kwargs
    )
    cc_binary(
        name = "cpu/" + name,
        srcs = srcs,
        target_compatible_with = select({
            Label("//:cuda_enabled"): ["@platforms//:incompatible"],
            "//conditions:default": [],
        }),
        **kwargs
    )
    native.alias(
        name = name,
        actual = select({
            Label("//:cuda_enabled"): ":gpu/" + name,
            "//conditions:default": ":cpu/" + name,
        }),
    )
