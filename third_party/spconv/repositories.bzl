"""Pinned sparse-convolution SDK payloads; no host package installation."""

_DEBS = [
    ("cumm_0.5.3_amd64.deb", "30c776917c8082a5c54264293b9dbdfae15c858c390b99b4d55e61d82ade1833"),
    ("spconv_2.3.8_amd64.deb", "24e08b4af087059dc5758627303356b441bd5e9296a2d25876f2a77c20acb0ff"),
]
_ARM_DEBS = [
    ("cumm_0.5.3_arm64.deb", "47d1fdeeaf514933314c47c53d6bd043792ec81cf65ff7496cd3048b94fc3399"),
    ("spconv_2.3.8_arm64.deb", "6f01be6718fc1984c6458e6c34359808aa3ee5acd8465060e12c6c687057abeb"),
]
_BASE = "https://github.com/autowarefoundation/spconv_cpp/releases/download/spconv_v2.3.8%2Bcumm_v0.5.3%2Bcu130-rev1/"

def _artifacts_impl(ctx):
    for i, name in enumerate(ctx.attr.packages):
        temporary = "deb_" + str(i)
        ctx.download_and_extract(url = _BASE + name, sha256 = ctx.attr.sha256s[i], type = "ar", output = temporary)
        payload = [p for p in ctx.path(temporary).readdir() if p.basename.startswith("data.tar.")]
        if len(payload) != 1:
            fail("Expected one data archive: " + name)
        ctx.extract(payload[0])
        ctx.delete(temporary)
    ctx.patch(ctx.attr._patch, strip = 1)
    ctx.template("BUILD.bazel", ctx.attr._build, substitutions = {"@CPU@": ctx.attr.cpu})

_artifacts = repository_rule(
    implementation = _artifacts_impl,
    attrs = {
        "packages": attr.string_list(mandatory = True),
        "sha256s": attr.string_list(mandatory = True),
        "cpu": attr.string(mandatory = True),
        "_build": attr.label(default = "//:BUILD.sdk.bazel"),
        "_patch": attr.label(default = "//:patches/tensorview_clang_lambda.patch"),
    },
)

def _sdk_impl(_ctx):
    for name, packages, cpu in [
        ("spconv_artifacts", _DEBS, "x86_64"),
        ("spconv_artifacts_aarch64", _ARM_DEBS, "aarch64"),
    ]:
        _artifacts(
            name = name,
            packages = [entry[0] for entry in packages],
            sha256s = [entry[1] for entry in packages],
            cpu = cpu,
        )

sdk = module_extension(implementation = _sdk_impl)
