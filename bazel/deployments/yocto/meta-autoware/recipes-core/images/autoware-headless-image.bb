SUMMARY = "QEMU headless Autoware core with the Pilot 4 kernel module"
require recipes-core/images/core-image-minimal.bb

inherit features_check
REQUIRED_DISTRO_FEATURES = "systemd"
COMPATIBLE_MACHINE = "^qemux86-64$"

IMAGE_INSTALL:append = " agnocast-kmod bash"
# Preserve the Bazel product's runfiles layout, symlinks and packaged ELF bytes.
do_rootfs[file-checksums] += "${AUTOWARE_INPUTS}/core_bundle.tar.gz:True ${AUTOWARE_INPUTS}/autoware-core.service:True"
ROOTFS_POSTPROCESS_COMMAND += "install_autoware_core;"

install_autoware_core() {
    # The Bazel ELF interpreter is /lib64/ld-linux-x86-64.so.2. Poky
    # qemux86-64 installs glibc's loader in its base library directory.
    test -x ${IMAGE_ROOTFS}${base_libdir}/ld-linux-x86-64.so.2
    if [ ! -e ${IMAGE_ROOTFS}/lib64/ld-linux-x86-64.so.2 ]; then
        install -d ${IMAGE_ROOTFS}/lib64
        ln -s ..${base_libdir}/ld-linux-x86-64.so.2 \
            ${IMAGE_ROOTFS}/lib64/ld-linux-x86-64.so.2
    fi
    install -d ${IMAGE_ROOTFS}${nonarch_libdir}/autoware
    tar --no-same-owner -xzf "${AUTOWARE_INPUTS}/core_bundle.tar.gz" -C ${IMAGE_ROOTFS}${nonarch_libdir}/autoware
    install -Dm0644 "${AUTOWARE_INPUTS}/autoware-core.service" \
        ${IMAGE_ROOTFS}${systemd_system_unitdir}/autoware-core.service
    install -d ${IMAGE_ROOTFS}${sysconfdir}/systemd/system/multi-user.target.wants
    ln -sf ${systemd_system_unitdir}/autoware-core.service \
        ${IMAGE_ROOTFS}${sysconfdir}/systemd/system/multi-user.target.wants/
    install -d ${IMAGE_ROOTFS}${nonarch_base_libdir}/udev/rules.d
    echo 'SUBSYSTEM=="agnocast_class", KERNEL=="agnocast", TAG+="systemd"' \
        > ${IMAGE_ROOTFS}${nonarch_base_libdir}/udev/rules.d/80-autoware-agnocast.rules
}
