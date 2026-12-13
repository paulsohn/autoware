# scripts/

This directory contains shell scripts used for installing, building, running, testing, and releasing Agnocast. Scripts are organized by audience.

- [`dev/`](#dev--setup-build-lint) and [`test/`](#test--tests-and-coverage) — developer-facing (build/lint/test workflow).
- [`releases/`](#releases--maintainer-only) — maintainer-only (Debian/PPA release automation).

All scripts are intended to be invoked from the repository root unless noted otherwise.

## User-facing

| Script | Purpose |
|---|---|
| `dds_config.bash` | Apply CycloneDDS runtime settings (`net.core.rmem_max`, loopback multicast) required for Agnocast over CycloneDDS. Guarded by `/tmp/cycloneDDS_configured` so it runs only once per boot. |
| `setup_thread_configurator.bash` | Grant `CAP_SYS_NICE` and `CAP_DAC_OVERRIDE` (for writing `/proc/irq/<N>/smp_affinity_list`) to `thread_configurator_node` and register library paths in `/etc/ld.so.conf.d/agnocast-cie.conf`. Required for Callback Isolated Executor. See the [integration guide](https://autowarefoundation.github.io/agnocast_doc/callback-isolated-executor/integration-guide/#step-2-set-up-the-thread-configurator). |
| `switch_kmod.bash` | Swap the host's `agnocast-kmod-v<ver>` to another version. For container-based setups where only the host-side kmod needs replacing; the kmod and in-container heaphook must share the same ioctl ABI version. |

## Developer-facing

### dev/ — setup, build, lint

| Script | Purpose |
|---|---|
| `dev/setup.bash` | Install build dependencies: `rosdep install --from-paths src`, and Rust toolchain `1.75.0` with `clippy`/`rustfmt`. Aborts if conflicting apt-installed `agnocast-*` packages are present. |
| `dev/build_all.bash` | Build the whole workspace: `colcon build`, `make` for `agnocast_kmod/`, `cargo build --release` for `agnocast_heaphook/`, then copy `libagnocast_heaphook.so` into `install/agnocastlib/lib/`. |
| `dev/run_checkpatch.bash` | Run the Linux kernel `checkpatch.pl` against C/H files under `agnocast_kmod/`. Auto-discovers `checkpatch.pl` from `PATH` or kernel headers; override with the `CHECKPATCH` env var. |

### test/ — tests and coverage

| Script | Purpose |
|---|---|
| `test/test_and_create_report.bash` | Build with coverage flags, run `colcon test`, and generate the HTML coverage report for `agnocastlib`. Temporarily removes apt-installed `agnocast-heaphook` if present and restores it at the end. |
| `test/run_kunit.bash` | Build and insert `agnocast_kunit.ko`, parse pass/fail from dmesg, and generate the HTML coverage report for the kernel module. Requires a kernel with `CONFIG_KUNIT=y` and `CONFIG_GCOV_KERNEL=y`. |
| `test/test_rmmod_refcount.bash` | Verify `rmmod agnocast` is refused while `/dev/agnocast` is open and succeeds once the fd is closed. |
| `test/switch_kmod.bats` | [bats](https://github.com/bats-core/bats-core) test suite for `switch_kmod.bash` (9 cases). **Destructive** — swaps installed `agnocast-kmod-v*` packages and load/unloads the module. Requires `apt install bats` and a prior run of `switch_kmod_canonical_setup.bash`. Run: `sudo bats scripts/test/switch_kmod.bats`. |
| `test/switch_kmod_canonical_setup.bash` | One-time, idempotent setup for `switch_kmod.bats`: installs `agnocast-kmod-v${CANONICAL_VER:-2.4.1}` and caches the `.deb` for teardown recovery. |

### releases/ — maintainer-only

Release automation for the `agnocast-heaphook` and `agnocast-kmod` Debian packages on `ppa:t4-system-software/agnocast`. Requires `debuild`, `dput`, `backportpackage`, and `DEBEMAIL`/`DEBFULLNAME` exported.

| Script | Purpose |
|---|---|
| `releases/prepare_release_heaphook.bash` | Build a signed source package (`.dsc` / `.changes`) for `agnocast-heaphook` via `debuild -S -sa`. |
| `releases/prepare_release_kmod.bash` | Build a signed source package for `agnocast-kmod` (DKMS). Verifies `dh-dkms` is recorded in the generated `.dsc`. |
| `releases/release_heaphook.bash` | Upload the heaphook `.changes` to the PPA (noble) and backport to jammy via `backportpackage`. |
| `releases/release_kmod.bash` | Same flow for `agnocast-kmod`. Re-checks `dh-dkms` presence in the `.dsc` before upload. |
