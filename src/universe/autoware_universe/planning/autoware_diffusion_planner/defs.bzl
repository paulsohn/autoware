"""Component-owned capability adapter; product runtime parameters select policy."""

load("@onnxruntime//:defs.bzl", "onnxruntime_cc_binary")

def diffusion_planner_cc_binary(**kwargs):
    onnxruntime_cc_binary(sdk_enabled_condition = Label("//:onnxruntime_enabled"), **kwargs)
