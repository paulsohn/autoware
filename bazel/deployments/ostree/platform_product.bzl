"""Compose a Yocto platform repository and one headless application release."""

load("//bazel:expensive.bzl", "EXPENSIVE_TARGET_COMPATIBILITY")

def headless_platform_product(name, platform_archive, platform_commit, bundle, release_epoch, **kwargs):
    """Write an OSTree repository tar with the product at autoware/headless."""
    if len(platform_commit) != 64 or any([c not in "0123456789abcdef" for c in platform_commit.elems()]):
        fail("Expected the full lowercase OSTree platform commit checksum")
    if type(release_epoch) != "int" or release_epoch < 0:
        fail("Expected release_epoch as nonnegative Unix seconds")
    service = "//bazel/deployments/bootc:autoware-core.service"
    tool = "//bazel/deployments/ostree:compose_platform"
    sdk = "//third_party/ostree:runtime"
    native.genrule(
        name = name,
        srcs = [platform_archive, bundle, service],
        tools = [tool, sdk],
        outs = [name + ".tar"],
        cmd = "$(execpath %s) $(location %s) $(location %s) %s $(location %s) $(location %s) %d $@" % (
            tool,
            sdk,
            platform_archive,
            platform_commit,
            bundle,
            service,
            release_epoch,
        ),
        target_compatible_with = EXPENSIVE_TARGET_COMPATIBILITY + ["@platforms//os:linux", "@platforms//cpu:x86_64"],
        **kwargs
    )
