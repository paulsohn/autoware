"""Pinned Linux utility payloads; never install packages or start services."""

def _impl(ctx):
    for archive in json.decode(ctx.read(ctx.attr.archives)):
        directory = ".archives/" + archive["Package"]
        ctx.download_and_extract(
            url = [
                "https://deb.debian.org/debian/" + archive["Filename"],
                "https://snapshot.debian.org/archive/debian/20261130T000000Z/" + archive["Filename"],
            ],
            sha256 = archive["SHA256"],
            output = directory,
            type = "deb",
        )
        payloads = [p for p in ctx.path(directory).readdir() if p.basename.startswith("data.tar.")]
        if len(payloads) != 1:
            fail("Expected one payload for " + archive["Package"])
        ctx.extract(payloads[0], output = "payload")
        ctx.delete(directory)
    tools = {
        "cat": "bin/cat",
        "cp": "bin/cp",
        "df": "bin/df",
        "mkdir": "bin/mkdir",
        "rm": "bin/rm",
        "tar": "bin/tar",
        "bzip2": "bin/bzip2",
        "free": "usr/bin/free",
        "chronyc": "usr/bin/chronyc",
        "edac-util": "usr/bin/edac-util",
        "sensors": "usr/bin/sensors",
        "nethogs": "usr/sbin/nethogs",
        "findmnt": "bin/findmnt",
        "lsblk": "bin/lsblk",
        "mount": "bin/mount",
        "umount": "bin/umount",
        "unshare": "usr/bin/unshare",
        "chroot": "usr/sbin/chroot",
    }
    for name, path in tools.items():
        if not ctx.path("payload/" + path).exists:
            fail("Missing pinned tool payload: " + path)
        ctx.file("bin/" + name, """#!/bin/sh
set -eu
sdk=$(CDPATH= cd -- "${0%%/*}/.." && pwd -P)
export LC_ALL=C
export LD_LIBRARY_PATH="$sdk/payload/lib/x86_64-linux-gnu:$sdk/payload/usr/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"
exec "$sdk/payload/%s" "$@"
""" % path, executable = True)
    ctx.file("BUILD.bazel", """package(default_visibility = ["//visibility:public"])
exports_files(glob(["bin/*"]))
filegroup(name = "runtime", srcs = glob(["bin/**", "payload/bin/**", "payload/sbin/**", "payload/usr/bin/**", "payload/usr/sbin/**", "payload/lib/**", "payload/usr/lib/**", "payload/etc/**"]))
""")

linux_tools = repository_rule(implementation = _impl, attrs = {
    "archives": attr.label(default = Label(":archives.json"), allow_single_file = True),
})
