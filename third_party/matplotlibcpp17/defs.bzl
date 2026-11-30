"""Run native plotting programs with the selected Python and wheel providers."""

load("@pip_ros//:requirements.bzl", "requirement")
load("@rules_cc//cc:defs.bzl", "cc_binary")
load("@rules_python//python:defs.bzl", "py_binary")

def _launcher_impl(ctx):
    path = ctx.executable.binary.short_path
    rlocation = path[3:] if path.startswith("../") else ctx.workspace_name + "/" + path
    output = ctx.actions.declare_file(ctx.label.name)
    ctx.actions.expand_template(
        template = ctx.file._template,
        output = output,
        substitutions = {"@NATIVE_RLOCATION@": rlocation},
    )
    return [DefaultInfo(files = depset([output]))]

_launcher = rule(
    implementation = _launcher_impl,
    attrs = {
        "binary": attr.label(executable = True, cfg = "target", mandatory = True),
        "_template": attr.label(default = Label(":run_embedded.py.in"), allow_single_file = True),
    },
)

def matplotlib_cc_binary(name, deps = [], data = [], **kwargs):
    cc_binary(
        name = name + "_native",
        deps = deps + [Label(":matplotlibcpp17")],
        data = data,
        **kwargs
    )
    _launcher(name = name + "_main.py", binary = ":" + name + "_native", testonly = kwargs.get("testonly", False))
    py_binary(
        name = name,
        testonly = kwargs.get("testonly", False),
        srcs = [":" + name + "_main.py"],
        main = ":" + name + "_main.py",
        data = [":" + name + "_native"] + data,
        precompile = "disabled",
        deps = [requirement("matplotlib"), Label("@rules_python//python/runfiles")],
    )
