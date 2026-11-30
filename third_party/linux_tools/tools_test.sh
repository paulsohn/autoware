#!/bin/bash
# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
probe="$1"
sdk="${probe%/bin/free}"
export PATH="$sdk/bin:$PATH"
export LC_ALL=C
[[ "$(free -b)" == *Mem:* ]]
[[ "$(df -P .)" == Filesystem* ]]
for utility in cat cp mkdir rm tar bzip2 findmnt lsblk mount umount unshare chroot sensors; do
  "$sdk/bin/$utility" --version >/dev/null
done
"$sdk/bin/chronyc" -v >/dev/null
"$sdk/bin/edac-util" --help >/dev/null
"$sdk/bin/nethogs" -V >/dev/null
work="$TEST_TMPDIR/payload"
mkdir -p "$work/source" "$work/restored"
echo 'declared utility closure' > "$work/source/value"
tar -cjf "$work/fixture.tar.bz2" -C "$work/source" value
tar -xjf "$work/fixture.tar.bz2" -C "$work/restored"
[[ "$(cat "$work/restored/value")" == 'declared utility closure' ]]
