"""Materialize pinned Ubuntu Debian payloads without package installation."""

def _deb_runtime_impl(ctx):
    rules = ["""
load("@rules_pkg//pkg:tar.bzl", "pkg_tar")
package(default_visibility = ["//visibility:public"])
"""]
    tar_targets = []
    for archive in json.decode(ctx.read(ctx.attr.archives)):
        directory = "payloads/" + archive["Package"]
        ctx.download_and_extract(
            url = [
                "https://mirrors.edge.kernel.org/ubuntu/" + archive["Filename"],
                "https://security.ubuntu.com/ubuntu/" + archive["Filename"],
            ],
            sha256 = archive["SHA256"],
            output = directory,
            type = "deb",
        )
        payload = [p for p in ctx.path(directory).readdir() if p.basename.startswith("data.tar.")]
        if len(payload) != 1:
            fail("Expected one data archive in " + archive["Package"])
        if payload[0].basename != "data.tar.zst":
            fail("Expected data.tar.zst in " + archive["Package"])

        # Decompress only; retaining the tar bytes preserves links and modes.
        ctx.extract(
            archive = payload[0],
            output = directory + "/raw",
            type = "zst",
        )
        name = "payload_" + archive["Package"]
        tar_targets.append(":" + name)
        rules.append("alias(name = %r, actual = %r)" % (name, directory + "/raw/data.tar"))
    rules.append("""
pkg_tar(
    name = "runtime",
    deps = %s,
    preserve_mode = True,
    allow_duplicates_with_different_content = False,
    stamp = 0,
    extension = "tar.gz",
)
""" % repr(tar_targets))
    ctx.file("BUILD.bazel", "\n".join(rules))

deb_runtime = repository_rule(
    implementation = _deb_runtime_impl,
    attrs = {
        "archives": attr.label(mandatory = True, allow_single_file = True),
    },
)

def _deb_files_impl(ctx):
    ctx.download_and_extract(
        url = ctx.attr.urls,
        sha256 = ctx.attr.sha256,
        type = "deb",
        output = ".deb",
    )
    payloads = [p for p in ctx.path(".deb").readdir() if p.basename.startswith("data.tar.")]
    if len(payloads) != 1:
        fail("Expected one Debian data archive")
    ctx.extract(payloads[0])
    ctx.delete(".deb")
    for link, target in ctx.attr.symlinks.items():
        ctx.symlink(target, link)
    ctx.file("BUILD.bazel", ctx.attr.build_file_content)

deb_files = repository_rule(
    implementation = _deb_files_impl,
    attrs = {
        "urls": attr.string_list(mandatory = True),
        "sha256": attr.string(mandatory = True),
        "build_file_content": attr.string(mandatory = True),
        "symlinks": attr.string_dict(),
    },
)
