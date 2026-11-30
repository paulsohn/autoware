"""Native SDK aliases and tests using the existing TensorRT native launcher."""

load("@rules_python//python:defs.bzl", "py_binary")
load("@tensorrt//:defs.bzl", "tensorrt_cc_binary", "tensorrt_cc_test")

def _soname_alias_impl(ctx):
    output = ctx.actions.declare_file(ctx.attr.soname)
    ctx.actions.symlink(output = output, target_file = ctx.file.library)
    return [DefaultInfo(files = depset([output]), runfiles = ctx.runfiles(files = [output, ctx.file.library]))]

soname_alias = rule(
    implementation = _soname_alias_impl,
    attrs = {
        "library": attr.label(allow_single_file = True, mandatory = True),
        "soname": attr.string(mandatory = True),
    },
)

def _shared_files_impl(ctx):
    files = [file for file in ctx.files.srcs if ".so" in file.basename and "/stubs/" not in file.path]
    return [DefaultInfo(files = depset(files), runfiles = ctx.runfiles(files = files))]

shared_files = rule(
    implementation = _shared_files_impl,
    attrs = {"srcs": attr.label_list(allow_files = True)},
)

def _runfile(file, workspace):
    path = file.short_path
    return path[3:] if path.startswith("../") else workspace + "/" + path

def _runner_impl(ctx):
    core = _runfile(ctx.file.core, ctx.workspace_name) if ctx.file.core else None
    fixture = _runfile(ctx.file.fixture, ctx.workspace_name) if ctx.file.fixture else None
    libraries = sorted({_runfile(f, ctx.workspace_name): True for f in ctx.files.runtime_files if ".so" in f.basename and "/stubs/" not in f.path}.keys())
    ctx.actions.expand_template(
        template = ctx.file.template,
        output = ctx.outputs.out,
        substitutions = {
            "_SDK = None": "_SDK = " + repr((core, fixture, libraries)),
            "_BINARY = None": "_BINARY = " + repr(_runfile(ctx.executable.binary, ctx.workspace_name) if ctx.executable.binary else None),
        },
    )

_runner = rule(
    implementation = _runner_impl,
    attrs = {
        "core": attr.label(allow_single_file = True),
        "fixture": attr.label(allow_single_file = True),
        "binary": attr.label(executable = True, cfg = "target"),
        "runtime_files": attr.label_list(allow_files = True),
        "template": attr.label(allow_single_file = True, default = Label("//:provider_runner.py.in")),
    },
    outputs = {"out": "%{name}.py"},
)

def onnxruntime_cc_test(name, srcs, deps, provider):
    """Run native inference and require the requested EP to execute a graph node."""
    runtime = [Label("//:runtime_libs")]
    _runner(name = name + "_runner_src", core = Label("@onnxruntime_sdk//:runtimes/linux-x64/native/libonnxruntime.so"), runtime_files = runtime, fixture = Label("//:matmul.onnx"))
    py_binary(
        name = name + "_runner",
        srcs = [":" + name + "_runner_src.py"],
        main = ":" + name + "_runner_src.py",
        data = runtime + [Label("//:matmul.onnx")],
        deps = [Label("@rules_python//python/runfiles")],
        precompile = "disabled",
    )
    tensorrt_cc_test(
        name = name,
        srcs = srcs,
        deps = deps,
        data = runtime,
        run_under = ":" + name + "_runner",
        env = {"ORT_TEST_PROVIDER": provider},
    )

def onnxruntime_native_runner(name):
    """Wrap an existing native program without adding fixture-specific arguments."""
    runtime = [Label("//:runtime_libs")]
    _runner(name = name + "_src", core = Label("@onnxruntime_sdk//:runtimes/linux-x64/native/libonnxruntime.so"), runtime_files = runtime)
    py_binary(
        name = name,
        srcs = [":" + name + "_src.py"],
        main = ":" + name + "_src.py",
        data = runtime,
        deps = [Label("@rules_python//python/runfiles")],
        precompile = "disabled",
    )

def onnxruntime_cc_binary(name, srcs = [], deps = [], data = [], dynamic_deps = [], local_defines = [], tags = [], sdk_enabled_condition = None):
    """Bake the native executable identity for direct/indexed invocation.

    A caller-owned config_setting may disable SDK runtime inputs while retaining
    the same public executable. It does not select model/backend/precision policy.
    """
    native = name + "_native"
    tensorrt_cc_binary(
        name = native,
        srcs = srcs,
        deps = deps,
        data = data,
        dynamic_deps = dynamic_deps,
        local_defines = local_defines,
        tags = tags,
    )
    runtime = [Label("//:runtime_libs")]
    core = Label("@onnxruntime_sdk//:runtimes/linux-x64/native/libonnxruntime.so")
    if sdk_enabled_condition:
        runtime = select({sdk_enabled_condition: runtime, "//conditions:default": []})
        core = select({sdk_enabled_condition: core, "//conditions:default": None})
    _runner(name = name + "_sdk_src", runtime_files = runtime, core = core, binary = ":" + native)
    py_binary(
        name = name,
        srcs = [":" + name + "_sdk_src.py"],
        main = ":" + name + "_sdk_src.py",
        data = runtime + [":" + native],
        deps = [Label("@rules_python//python/runfiles")],
        tags = tags,
        precompile = "disabled",
    )
