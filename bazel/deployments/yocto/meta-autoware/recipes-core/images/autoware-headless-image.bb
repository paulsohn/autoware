SUMMARY = "QEMU headless Autoware core with the Pilot 4 kernel module"
require autoware-platform.inc

# Preserve the Bazel product's runfiles layout, symlinks and packaged ELF bytes.
do_rootfs[file-checksums] += "${AUTOWARE_INPUTS}/core_bundle.tar.gz:True ${AUTOWARE_INPUTS}/autoware-core.service:True"
ROOTFS_POSTPROCESS_COMMAND += "install_autoware_core;"

install_autoware_core() {
    install -d ${IMAGE_ROOTFS}${nonarch_libdir}/autoware
    tar --no-same-owner -xzf "${AUTOWARE_INPUTS}/core_bundle.tar.gz" -C ${IMAGE_ROOTFS}${nonarch_libdir}/autoware
    install -Dm0644 "${AUTOWARE_INPUTS}/autoware-core.service" \
        ${IMAGE_ROOTFS}${systemd_system_unitdir}/autoware-core.service
    install -d ${IMAGE_ROOTFS}${sysconfdir}/systemd/system/multi-user.target.wants
    ln -sf ${systemd_system_unitdir}/autoware-core.service \
        ${IMAGE_ROOTFS}${sysconfdir}/systemd/system/multi-user.target.wants/
}
