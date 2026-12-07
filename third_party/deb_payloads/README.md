# Pinned Debian payload assembly

SDK owners provide an explicit JSON list containing Package, Version, Filename
and SHA256. deb_runtime downloads those archives from pinned Ubuntu archive
paths and decompresses their data tarballs with Bazel's native repository API.
rules_pkg assembles those tarballs. No dpkg, apt, maintainer scripts or host zstd
are invoked. Filesystem links, executable modes and copyright resources remain
in their original payload layout. This handles the selected Zstandard-compressed
Ubuntu payloads, not arbitrary Debian installation semantics.

The pinned Bazel 9.3.2 supports `repository_ctx.extract(type = "zst")`, which
decompresses `data.tar.zst` to `data.tar` without unpacking or rewriting the tar.
Do not substitute `type = "tar.zst"`: assembly needs the original tar metadata.
The generated `payload_<Package>` aliases expose the uncompressed source files;
`:runtime` retains deterministic rules_pkg assembly. No Python decompression
action is needed. See the
[payload-equivalence experiment](../../docs/bazel/JOURNAL.md#phase-920-native-deb-payloads).

Owners keep their package selection/provenance and public targets alongside
their own manifests. Consumers must validate the commands/services they need;
package metadata closure alone does not establish runtime behavior.

For build/test inputs that need individual files rather than an assembled tar,
`deb_files` extracts one checksum-pinned Debian data archive and accepts a
consumer-owned `build_file_content`. Optional relative symlinks describe layout
aliases such as `lib -> usr/lib`; no maintainer scripts are executed. The
[AArch64 test userspace](../../bazel/platforms/emulation.MODULE.bazel) uses this
form for its declared loader/libc, independently of the emulator and compiler
sysroot. Keep package versions and exported-file policy with the consumer.
