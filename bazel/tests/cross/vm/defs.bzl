"""Declare native VM test tools and their pinned guest inputs."""

def _runfile(ctx, file):
    return file.short_path[3:] if file.short_path.startswith("../") else ctx.workspace_name + "/" + file.short_path

def _guest_platform_impl(_settings, _attr):
    return {"//command_line_option:platforms": str(Label("//bazel/platforms:linux_aarch64"))}

_guest_platform = transition(
    implementation = _guest_platform_impl,
    inputs = [],
    outputs = ["//command_line_option:platforms"],
)

def _vm_runner_impl(ctx):
    controller = ctx.attr.controller[DefaultInfo].files_to_run.executable
    data = ctx.files.qemu_data
    config = ctx.actions.declare_file(ctx.label.name + ".json")
    settings = {
        "qemu": _runfile(ctx, ctx.file.qemu),
        "qemu_img": _runfile(ctx, ctx.file.qemu_img),
        "qemu_data": _runfile(ctx, data[0]).split("/share/qemu/")[0] + "/share/qemu",
        "disk": _runfile(ctx, ctx.file.disk),
        "kernel": _runfile(ctx, ctx.file.kernel),
        "initrd": _runfile(ctx, ctx.file.initrd),
    }
    guest = ctx.attr.guest_launcher[0] if ctx.attr.guest_launcher else None
    if guest:
        settings["guest_launcher"] = _runfile(ctx, guest[DefaultInfo].files_to_run.executable)
    ctx.actions.write(config, json.encode_indent(settings) + "\n")
    launcher = ctx.actions.declare_file(ctx.label.name)
    ctx.actions.write(launcher, """#!/bin/bash
set -euo pipefail
environment="${TEST_TMPDIR:?VM runner requires a Bazel test environment}/vm-environment-$BASHPID"
umask 077
while IFS= read -r name; do
  printf '%%s=%%s\\0' "$name" "${!name}"
done < <(compgen -e) > "$environment"
root="${RUNFILES_DIR:-$0.runfiles}"
[[ -f "$root/%s" ]] || root="$0.runfiles"
root=$(cd -- "$root" && pwd -P)
unset PYTHONHOME PYTHONPATH LD_LIBRARY_PATH LD_PRELOAD JAVA_RUNFILES
export RUNFILES_DIR="$root" RUNFILES_MANIFEST_FILE="$root/MANIFEST"
exec "$root/%s" --config "$root/%s" --guest-env "$environment" "$@"
""" % (_runfile(ctx, controller), _runfile(ctx, controller), _runfile(ctx, config)), is_executable = True)
    files = [controller, config, ctx.file.qemu, ctx.file.qemu_img, ctx.file.disk, ctx.file.kernel, ctx.file.initrd] + data
    runfiles = ctx.runfiles(files = files).merge(ctx.attr.controller[DefaultInfo].default_runfiles)
    if guest:
        runfiles = runfiles.merge(guest[DefaultInfo].default_runfiles)
        runfiles = runfiles.merge(ctx.runfiles(files = [guest[DefaultInfo].files_to_run.executable]))
    for target in ctx.attr.guest_data:
        runfiles = runfiles.merge(target[DefaultInfo].default_runfiles)
        runfiles = runfiles.merge(ctx.runfiles(transitive_files = target[DefaultInfo].files))
    return [DefaultInfo(
        executable = launcher,
        runfiles = runfiles,
    )]

vm_runner = rule(
    implementation = _vm_runner_impl,
    executable = True,
    attrs = {
        "controller": attr.label(executable = True, cfg = "exec", mandatory = True),
        "guest_launcher": attr.label(executable = True, cfg = _guest_platform),
        "guest_data": attr.label_list(allow_files = True, cfg = _guest_platform),
        "_allowlist_function_transition": attr.label(default = "@bazel_tools//tools/allowlists/function_transition_allowlist"),
        "qemu": attr.label(allow_single_file = True, cfg = "exec", default = "@qemu_prebuilts//:qemu-system-aarch64"),
        "qemu_img": attr.label(allow_single_file = True, cfg = "exec", default = "@qemu_prebuilts//:qemu-img"),
        "qemu_data": attr.label(allow_files = True, cfg = "exec", default = "@qemu_prebuilts//:qemu-system-data"),
        "disk": attr.label(allow_single_file = True, default = "@ubuntu_noble_arm64_vm_disk//file"),
        "kernel": attr.label(allow_single_file = True, default = "@ubuntu_noble_arm64_vm_kernel//file"),
        "initrd": attr.label(allow_single_file = True, default = "@ubuntu_noble_arm64_vm_initrd//file"),
    },
)
