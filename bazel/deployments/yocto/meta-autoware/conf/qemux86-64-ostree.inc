# BitBake postread configuration for the platform export (Scarthgap meta-updater).
IMAGE_CLASSES:append:pn-autoware-platform-image = " image_types_ostree"
IMAGE_FSTYPES:pn-autoware-platform-image = "ostreecommit"
IMAGE_INSTALL:append:pn-autoware-platform-image = " ostree ostree-kernel ostree-initramfs"
OSTREE_BRANCHNAME = "autoware/qemux86-64/platform"
OSTREE_REPO = "${DEPLOY_DIR_IMAGE}/autoware-platform-repo"
OSTREE_REPO_CONFIG = ""
OSTREE_KERNEL = "${KERNEL_IMAGETYPE}"
OSTREE_DEPLOY_DEVICETREE = "0"
INITRAMFS_IMAGE = "initramfs-ostree-image"
INITRAMFS_FSTYPES = "cpio.gz"

# meta-updater's kernel packager reads this file when installing vmlinuz.
kernel_do_deploy:append:pn-linux-yocto() {
    install -m 0644 ${STAGING_KERNEL_BUILDDIR}/kernel-abiversion $deployDir
}

# Export only the selected platform revision, even when OSTREE_REPO contains
# earlier builds. image_complete publishes these files with the image outputs.
IMAGE_CMD:ostreecommit:append:pn-autoware-platform-image() {
    commit=$(ostree --repo="${OSTREE_REPO}" rev-parse "${OSTREE_BRANCHNAME}")
    export_dir=$(mktemp -d "${WORKDIR}/platform-export.XXXXXX")
    ostree --repo="$export_dir/repo" init --mode=archive
    ostree --repo="$export_dir/repo" pull-local --depth=0 "${OSTREE_REPO}" "$commit"
    ostree --repo="$export_dir/repo" refs --create="${OSTREE_BRANCHNAME}" "$commit"
    ostree --repo="$export_dir/repo" fsck
    archive="autoware-platform-${MACHINE}-$commit.tar"
    tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner \
        -C "$export_dir" -cf "${IMGDEPLOYDIR}/$archive" repo
    (cd "${IMGDEPLOYDIR}" && sha256sum "$archive" > "$archive.sha256")
    rm -rf "$export_dir"
}
