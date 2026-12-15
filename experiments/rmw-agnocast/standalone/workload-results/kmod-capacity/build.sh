set -eu
sed -i '/^obj-.* += agnocast\/$/d' linux-6.12/drivers/Makefile
linux-6.12/scripts/config --file out/.config -e HIGH_RES_TIMERS -e POSIX_MQUEUE -e PARAVIRT -e KVM_GUEST -d DEBUG_ATOMIC_SLEEP
make -C out olddefconfig
make -C out -j6 bzImage modules
for target in guest host;do
 kdir=$PWD/out
 if [[ $target == host ]];then kdir=/lib/modules/$(uname -r)/build;fi
 for variant in baseline candidate;do
  d=$PWD/$target/$variant
  mkdir -p "$d"
  cp -rL --remove-destination "$variant/agnocast_kmod/." "$d/"
  make -C "$kdir" M="$d" -j3 modules
  modinfo -F srcversion "$d/agnocast.ko"
 done
done
