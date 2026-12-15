set -eu
test -r out/arch/x86/boot/bzImage
root=$(cat ../agnocast-lyrical/universe-root)
mkdir -p init/{bin,proc,sys,dev,tmp,run,etc,ws/build,usr,opt/ros/lyrical,root,var/tmp}
cp /usr/bin/busybox init/bin
cp "$root/etc/ld.so.cache" init/etc
cp -a "$root/etc/alternatives" init/etc/
echo 'root:x:0:0:root:/root:/bin/bash' >init/etc/passwd
echo 'root:x:0:' >init/etc/group
echo '127.0.0.1 localhost agnoguest' >init/etc/hosts
ln -sfn usr/lib init/lib
ln -sfn usr/lib64 init/lib64
cp init.sh init/init
chmod +x init/init
cp run.sh readers.py probe.py many.py init/
for v in baseline candidate fault; do
 cp "guest/$v/agnocast.ko" "init/$v.ko"
 modinfo -F srcversion "init/$v.ko" >"init/$v.id"
 test -s "init/$v.id"
done
! cmp -s init/baseline.id init/candidate.id || exit 2
(cd init; find . -print0 | cpio --null -o -H newc | gzip -1 >../init.gz)
timeout 480 qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 2304 -nodefaults -display none -no-reboot -serial stdio -kernel out/arch/x86/boot/bzImage -append "console=ttyS0 quiet loglevel=4 panic=1 kunit.enable=0 rdinit=/init task=$1 variants=\"$2\"" -initrd init.gz -nic none \
 -virtfs local,path="$root/usr",mount_tag=usr,security_model=none,readonly=on \
 -virtfs local,path="$root/opt/ros/lyrical",mount_tag=ros,security_model=none,readonly=on \
 -virtfs local,path="$(realpath ..)",mount_tag=build,security_model=none,readonly=on
