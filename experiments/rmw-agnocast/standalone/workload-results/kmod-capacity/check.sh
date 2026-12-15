#!/usr/bin/env bash
# Compare a saved build with the active Agnocast driver without loading anything.
set -eu
file=${1:-$(modinfo -n agnocast)}
test -r "$file"
live=/sys/module/agnocast
test -r "$live/srcversion" || { echo "No loaded module with srcversion" >&2; exit 1; }
id=$(cat "$live/srcversion")
expected=$(modinfo -F srcversion "$file")
kernel=$(modinfo -F vermagic "$file")
printf 'kernel=%s live=%s expected=%s\n' "$(uname -r)" "$id" "$expected"
sha256sum "$file"
test "$(modinfo -F name "$file")" = agnocast
test "${kernel%% *}" = "$(uname -r)"
test -n "$id"
test "$id" = "$expected"
# Two builds of one source tree can share a srcversion. Compare ELF notes too.
tmp=$(mktemp -d)
trap 'rm -f "$tmp/module" "$tmp/note" "$tmp/copy"; rmdir "$tmp"' EXIT
case "$file" in
  *.zst) zstd -dc "$file" > "$tmp/module" ;;
  *.xz) xz -dc "$file" > "$tmp/module" ;;
  *.gz) gzip -dc "$file" > "$tmp/module" ;;
  *) cp "$file" "$tmp/module" ;;
esac
objcopy --dump-section .note.gnu.build-id="$tmp/note" "$tmp/module" "$tmp/copy"
test -s "$tmp/note"
cmp "$live/notes/.note.gnu.build-id" "$tmp/note"
readelf -n "$tmp/module" | grep 'Build ID:'
