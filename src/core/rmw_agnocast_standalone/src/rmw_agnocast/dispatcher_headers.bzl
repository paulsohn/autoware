"""Compile the upstream dispatcher probe against generated message headers."""
load("@rules_cc//cc/common:cc_common.bzl", "cc_common")
load("@rules_cc//cc/common:cc_info.bzl", "CcInfo")

def _dispatcher_headers_impl(ctx):
    return [CcInfo(compilation_context = cc_common.merge_compilation_contexts(
        compilation_contexts = [dep[CcInfo].compilation_context for dep in ctx.attr.deps],
    ))]

dispatcher_headers = rule(
    implementation = _dispatcher_headers_impl,
    attrs = {"deps": attr.label_list(providers = [CcInfo])},
)
