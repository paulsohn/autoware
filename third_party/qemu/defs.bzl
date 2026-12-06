"""Run a declared AArch64 executable with an execution-platform QEMU tool."""

def _shell_quote(value):
    return "'" + value.replace("'", "'\\''") + "'"

def _runfile(ctx, file):
    path = file.short_path
    return path[3:] if path.startswith("../") else ctx.workspace_name + "/" + path

def _qemu_binary_impl(ctx):
    output = ctx.actions.declare_file(ctx.label.name)
    ctx.actions.write(output, """#!/bin/bash
set -euo pipefail
binary_key=%s
qemu_key=%s
loader_key=%s
for runfiles in "${RUNFILES_DIR:-}" "$0.runfiles"; do
  if [[ -n "$runfiles" && -f "$runfiles/$binary_key" && -f "$runfiles/$qemu_key" && -f "$runfiles/$loader_key" ]]; then
    binary="$runfiles/$binary_key"
    qemu="$runfiles/$qemu_key"
    sysroot="${runfiles}/${loader_key%%/usr/lib/aarch64-linux-gnu/ld-linux-aarch64.so.1}"
    exec "$qemu" -cpu max -L "$sysroot" \\
      -E "LD_LIBRARY_PATH=$sysroot/usr/lib/aarch64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \\
      "$binary" "$@"
  fi
done
echo "Cannot locate declared AArch64 binary, QEMU or target loader in runfiles" >&2
exit 1
""" % (
        _shell_quote(_runfile(ctx, ctx.executable.binary)),
        _shell_quote(_runfile(ctx, ctx.file._qemu)),
        _shell_quote(_runfile(ctx, ctx.file._loader)),
    ), is_executable = True)
    runfiles = ctx.runfiles(files = [ctx.executable.binary, ctx.file._qemu, ctx.file._loader])
    for target in [ctx.attr.binary, ctx.attr._sysroot]:
        runfiles = runfiles.merge(target[DefaultInfo].default_runfiles)
        runfiles = runfiles.merge(ctx.runfiles(transitive_files = target[DefaultInfo].files))
    return [DefaultInfo(executable = output, runfiles = runfiles)]

qemu_binary = rule(
    implementation = _qemu_binary_impl,
    executable = True,
    attrs = {
        "binary": attr.label(mandatory = True, executable = True, cfg = "target"),
        "_qemu": attr.label(default = Label("@qemu_user_x86_64//:usr/bin/qemu-aarch64-static"), allow_single_file = True, cfg = "exec"),
        "_loader": attr.label(default = Label("@qemu_aarch64_glibc//:usr/lib/aarch64-linux-gnu/ld-linux-aarch64.so.1"), allow_single_file = True),
        "_sysroot": attr.label(default = Label("@qemu_aarch64_glibc//:runtime")),
    },
)

def _qemu_test_impl(ctx):
    output = ctx.actions.declare_file(ctx.label.name)
    arguments = []
    for target in ctx.attr.arguments:
        files = target[DefaultInfo].files.to_list()
        if len(files) != 1:
            fail("Each test argument must supply exactly one file: " + str(target.label))
        arguments.append(files[0].short_path)
    ctx.actions.write(
        output,
        "#!/bin/bash\nset -euo pipefail\nexec /bin/bash %s %s \"$@\"\n" % (
            _shell_quote(ctx.file.src.short_path),
            " ".join([_shell_quote(arg) for arg in arguments]),
        ),
        is_executable = True,
    )
    runfiles = ctx.runfiles(files = [ctx.file.src])
    for target in ctx.attr.arguments + ctx.attr.data:
        runfiles = runfiles.merge(target[DefaultInfo].default_runfiles)
        runfiles = runfiles.merge(ctx.runfiles(transitive_files = target[DefaultInfo].files))
    return [
        DefaultInfo(executable = output, runfiles = runfiles),
        testing.TestEnvironment(environment = ctx.attr.env),
    ]

# The harness is x86 shell; only its explicitly wrapped data binaries are ARM.
qemu_test = rule(
    implementation = _qemu_test_impl,
    test = True,
    attrs = {
        "src": attr.label(mandatory = True, allow_single_file = [".sh"]),
        "arguments": attr.label_list(allow_files = True),
        "data": attr.label_list(allow_files = True),
        "env": attr.string_dict(),
    },
    exec_groups = {
        "test": exec_group(exec_compatible_with = ["@platforms//os:linux", "@platforms//cpu:x86_64"]),
    },
)
