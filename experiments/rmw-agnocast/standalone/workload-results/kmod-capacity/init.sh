#!/bin/busybox sh
# This file runs only as PID 1 inside the disposable guest.
[ "$$" -eq 1 ] || exit 2
export PATH=/bin
/bin/busybox --install -s /bin
trap 'echo VM_EXIT; dmesg | grep -E "BUG:|WARNING:|Oops:|general protection fault|segfault|hung task" || true; poweroff -f' EXIT
set -ex
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev
mkdir -p /dev/shm /dev/pts
mount -t tmpfs tmpfs /dev/shm
mount -t devpts devpts /dev/pts
hostname agnoguest
ip link set lo up
share(){ mount -t 9p -o trans=virtio,version=9p2000.L,cache=loose,msize=524288,ro "$1" "$2"; }
share usr /usr
share ros /opt/ros/lyrical
share build /ws/build
ln -sf /usr/bin/bash /bin/bash
export HOME=/tmp PYTHONDONTWRITEBYTECODE=1 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ROS_DOMAIN_ID=173
cd /ws
mkdir /tmp/results
verify(){
 live=$(cat /sys/module/agnocast/srcversion)
 echo "DRIVER $v $live"
 test "$live" = "$(cat /$v.id)"
}
set +x
i=0
for v in $variants;do
 i=$((i+1))
 insmod /$v.ko
 verify
 PATH=/usr/bin:/bin /usr/bin/bash -e /run.sh "$v-$i" "$task"
 verify
 for retry in $(seq 1 100);do
  test "$(cat /sys/module/agnocast/refcnt)" = 0 && break
  sleep 0.1
 done
 cat /sys/module/agnocast/refcnt
 rmmod agnocast
 test ! -e /sys/module/agnocast
done
echo BEGINARCH
tar -C /tmp -czf - results | base64
echo ENDARCH
echo VM_PASS
