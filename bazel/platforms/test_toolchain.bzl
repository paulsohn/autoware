"""Permit declared emulator harnesses on native Linux execution platforms."""

def _impl(ctx):
    return [platform_common.ToolchainInfo()]

emulated_test_toolchain = rule(implementation = _impl)
