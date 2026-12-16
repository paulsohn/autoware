set -eu
source build/early/generic/full-990eb5c/host.sh
bash build/early/runtime.sh --stripped bash -ec '
ulimit -c 0
cd /tmp
cat /proc/sys/vm/mmap_rnd_bits || :
cat /sys/module/agnocast/parameters/mempool_start_addr
for i in {1..30};do
  if timeout -k 2 5 env LD_PRELOAD=libtsan.so.2 cat /proc/self/maps >maps 2>err;then
    echo "success $i"
    if [[ ! -f saved ]];then head -20 maps; cp maps saved;fi
  else head -1 err;fi
done
'
