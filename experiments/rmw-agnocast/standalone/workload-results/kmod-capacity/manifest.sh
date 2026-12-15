set -eu
printf 'module\tkernel\tversion\tsrcversion\tsha256\n'
for file in "$(modinfo -n agnocast)" {guest,host}/{baseline,candidate}/agnocast.ko guest/fault/agnocast.ko;do
 test -r "$file"
 printf '%s\t%s\t%s\t%s\t%s\n' "$file" "$(modinfo -F vermagic "$file" | cut -d' ' -f1)" \
  "$(modinfo -F version "$file")" "$(modinfo -F srcversion "$file")" "$(sha256sum "$file" |cut -d' ' -f1)"
done
