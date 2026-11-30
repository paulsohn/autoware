"""Run a native command with the declared private Linux utilities."""

def _runfile(ctx, file):
    path = file.short_path
    return path[3:] if path.startswith("../") else ctx.workspace_name + "/" + path

def _impl(ctx):
    binary = ctx.executable.binary
    probe = ctx.file._probe
    output = ctx.actions.declare_file(ctx.label.name)
    script = """#!/bin/bash
set -eu
binary_key=%s
probe_key=%s
native=""
tools=""
for runfiles in "${RUNFILES_DIR:-}" "$0.runfiles"; do
  if [[ -n "$runfiles" && -f "$runfiles/$binary_key" && -f "$runfiles/$probe_key" ]]; then
    native="$runfiles/$binary_key"
    tools="${runfiles}/${probe_key%%/bin/free}"
    break
  fi
done
if [[ -z "$native" ]]; then
  IFS=: read -ra prefixes <<< "${AMENT_PREFIX_PATH:-}"
  for prefix in "${prefixes[@]}"; do
    if [[ -x "$prefix/%s" && -x "$prefix/%s/bin/free" ]]; then
      native="$prefix/%s"
      tools="$prefix/%s"
      break
    fi
  done
fi
if [[ -z "$native" ]]; then
  echo "Cannot locate native command and declared Linux tools" >&2
  exit 1
fi
export PATH="$tools/bin:${PATH:-/usr/bin:/bin}"
export LC_ALL=C
export LD_LIBRARY_PATH="$tools/payload/lib/x86_64-linux-gnu:$tools/payload/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
exec "$native" "$@"
""" % (
        repr(_runfile(ctx, binary)),
        repr(_runfile(ctx, probe)),
        ctx.attr.install_binary,
        ctx.attr.install_tools,
        ctx.attr.install_binary,
        ctx.attr.install_tools,
    )
    ctx.actions.write(output, script, is_executable = True)
    runfiles = ctx.runfiles(files = [binary, probe])
    for target in [ctx.attr.binary, ctx.attr._tools]:
        runfiles = runfiles.merge(target[DefaultInfo].default_runfiles)
        runfiles = runfiles.merge(ctx.runfiles(transitive_files = target[DefaultInfo].files))
    return [DefaultInfo(executable = output, runfiles = runfiles)]

with_linux_tools = rule(
    implementation = _impl,
    executable = True,
    attrs = {
        "binary": attr.label(mandatory = True, executable = True, cfg = "target"),
        "install_binary": attr.string(mandatory = True),
        "install_tools": attr.string(mandatory = True),
        "_probe": attr.label(default = Label("//:free"), allow_single_file = True),
        "_tools": attr.label(default = Label("//:runtime")),
    },
)
