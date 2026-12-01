"""Entrypoints matching this package's setuptools console scripts."""

def _console_main_impl(ctx):
    output = ctx.outputs.out
    ctx.actions.write(output, """import os
os.environ["TYPESAFE_CARLA_PYCARLA_BUILD"] = "0"
from %s import main
main()
""" % ctx.attr.module)
    return [DefaultInfo(files = depset([output]))]

console_main = rule(
    implementation = _console_main_impl,
    outputs = {"out": "%{name}.py"},
    attrs = {"module": attr.string(mandatory = True)},
)
