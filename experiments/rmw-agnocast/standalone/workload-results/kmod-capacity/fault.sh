set -eu
mkdir -p guest/fault
cp -rL --remove-destination candidate/agnocast_kmod/. guest/fault/
sed -i '/^static long receive_msg_cmd/i static bool fail_mapping;\nmodule_param(fail_mapping, bool, 0600);' guest/fault/agnocast_ioctl.c
sed -i 's/pub_shm_infos = kcalloc(pub_shm_info_size/pub_shm_infos = fail_mapping ? NULL : kcalloc(pub_shm_info_size/' guest/fault/agnocast_ioctl.c
make -C out M="$PWD/guest/fault" -j3 modules
