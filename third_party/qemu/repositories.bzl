"""Private emulator and target loader payloads, without host installation."""

def _deb_payload_impl(ctx):
    ctx.download_and_extract(
        url = ctx.attr.urls,
        sha256 = ctx.attr.sha256,
        type = "deb",
        output = ".deb",
    )
    payloads = [path for path in ctx.path(".deb").readdir() if path.basename.startswith("data.tar.")]
    if len(payloads) != 1:
        fail("Expected one Debian data archive")
    ctx.extract(payloads[0])
    ctx.delete(".deb")
    if ctx.attr.usr_merge:
        ctx.symlink("usr/lib", "lib")
    if not ctx.path(ctx.attr.executable_path).exists:
        fail("Missing executable in Debian payload: " + ctx.attr.executable_path)
    ctx.file("BUILD.bazel", """package(default_visibility = ["//visibility:public"])
exports_files([%r])
filegroup(name = "runtime", srcs = glob(["usr/lib/**", "lib/**"], allow_empty = True))
""" % ctx.attr.executable_path)

deb_payload = repository_rule(
    implementation = _deb_payload_impl,
    attrs = {
        "urls": attr.string_list(mandatory = True),
        "sha256": attr.string(mandatory = True),
        "executable_path": attr.string(mandatory = True),
        "usr_merge": attr.bool(),
    },
)
