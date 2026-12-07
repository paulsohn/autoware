"""Permit explicitly emulated ARM tests on the selected x86 worker."""

def _impl(ctx):
    return [platform_common.ToolchainInfo()]

emulated_test_toolchain = rule(implementation = _impl)
