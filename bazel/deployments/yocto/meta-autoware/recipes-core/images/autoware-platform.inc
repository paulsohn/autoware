require recipes-core/images/core-image-minimal.bb

inherit features_check
REQUIRED_DISTRO_FEATURES = "systemd"
COMPATIBLE_MACHINE = "^qemux86-64$"

IMAGE_INSTALL:append = " agnocast-kmod bash"
ROOTFS_POSTPROCESS_COMMAND += "configure_autoware_platform;"

configure_autoware_platform() {
    # The Bazel ELF interpreter is /lib64/ld-linux-x86-64.so.2. Poky
    # qemux86-64 installs glibc's loader in its base library directory.
    test -x ${IMAGE_ROOTFS}${base_libdir}/ld-linux-x86-64.so.2
    if [ ! -e ${IMAGE_ROOTFS}/lib64/ld-linux-x86-64.so.2 ]; then
        install -d ${IMAGE_ROOTFS}/lib64
        ln -s ..${base_libdir}/ld-linux-x86-64.so.2 \
            ${IMAGE_ROOTFS}/lib64/ld-linux-x86-64.so.2
    fi
    install -d ${IMAGE_ROOTFS}${nonarch_base_libdir}/udev/rules.d
    echo 'SUBSYSTEM=="agnocast_class", KERNEL=="agnocast", TAG+="systemd"' \
        > ${IMAGE_ROOTFS}${nonarch_base_libdir}/udev/rules.d/80-autoware-agnocast.rules
}
