"""Fetch cataloged SDK payloads for each supported release/CPU pair without installing packages."""

load("//:pins.bzl", "TENSORRT_CATALOG")

def _artifacts_impl(ctx):
    for i, url in enumerate(ctx.attr.urls):
        temporary = "deb_" + str(i)
        ctx.download_and_extract(url = url, sha256 = ctx.attr.sha256s[i], type = "ar", output = temporary)
        payload = [f for f in ctx.path(temporary).readdir() if f.basename.startswith("data.tar.")]
        if len(payload) != 1:
            fail("Expected exactly one Debian data archive: " + url)
        ctx.extract(payload[0])
        ctx.delete(temporary)
    ctx.template("BUILD.bazel", ctx.attr._build, substitutions = {
        "@MULTIARCH@": ctx.attr.multiarch,
        "@CPU@": ctx.attr.cpu,
    })

_artifacts = repository_rule(
    implementation = _artifacts_impl,
    attrs = {
        "urls": attr.string_list(mandatory = True),
        "sha256s": attr.string_list(mandatory = True),
        "multiarch": attr.string(mandatory = True),
        "cpu": attr.string(mandatory = True),
        "_build": attr.label(default = "//:BUILD.sdk.bazel"),
    },
)

def _sdk_impl(_ctx):
    for release in TENSORRT_CATALOG.values():
        for cpu, artifact in release["artifacts"].items():
            _artifacts(
                name = artifact["repository"],
                urls = [entry[0] for entry in artifact["debs"]],
                sha256s = [entry[1] for entry in artifact["debs"]],
                multiarch = artifact["multiarch"],
                cpu = cpu,
            )

sdk = module_extension(implementation = _sdk_impl)
