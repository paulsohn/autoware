"""Python entrypoints that select GNU unwinding before native imports."""

load("@rules_python//python:defs.bzl", "py_binary")

def _gnu_main_impl(ctx):
    main = ctx.file.main
    path = main.short_path
    if path.startswith("../"):
        path = path[3:]
    else:
        path = ctx.workspace_name + "/" + path
    output = ctx.outputs.out
    ctx.actions.expand_template(
        template = ctx.file._template,
        output = output,
        substitutions = {"@MAIN_RUNFILES_PATH@": repr(path)},
    )
    return [DefaultInfo(files = depset([output]))]

_gnu_main = rule(
    implementation = _gnu_main_impl,
    outputs = {"out": "%{name}.py"},
    attrs = {
        "main": attr.label(mandatory = True, allow_single_file = [".py"]),
        "_template": attr.label(default = Label(":gnu_main.py.in"), allow_single_file = True),
    },
)

def gnu_py_binary(name, main, srcs = [], data = [], deps = [], **kwargs):
    """Run an unchanged Python main with the declared GNU unwinder loaded first.

    Accepts py_binary arguments, with an explicit source-file main. The generated
    bootstrap preserves script-directory imports, __file__, __main__, and argv.
    """
    bootstrap = name + "_gnu_main"
    _gnu_main(
        name = bootstrap,
        main = main,
        testonly = kwargs.get("testonly", False),
        visibility = ["//visibility:private"],
    )
    py_binary(
        name = name,
        srcs = srcs + [":" + bootstrap + ".py"],
        main = ":" + bootstrap + ".py",
        data = data + [main],
        deps = deps + [Label(":runtime")],
        **kwargs
    )
