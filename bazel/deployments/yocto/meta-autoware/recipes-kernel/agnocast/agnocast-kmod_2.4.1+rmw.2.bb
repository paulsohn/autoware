SUMMARY = "Agnocast shared-memory transport kernel module"
LICENSE = "GPL-2.0-only | BSD-2-Clause"
LIC_FILES_CHKSUM = "file://agnocast_main.c;beginline=1;endline=1;md5=c17b26d4caf551b727dcdadb18995b0c"

inherit module

FILESEXTRAPATHS:prepend := "${AGNOCAST_SOURCE_ROOT}:"
SRC_URI = "file://agnocast_kmod"
S = "${WORKDIR}/agnocast_kmod"

# Use the BSP kernel for both Kbuild and the upstream version comparisons.
EXTRA_OEMAKE += "-C ${STAGING_KERNEL_DIR} M=${S} KVERSION=${KERNEL_VERSION}"
MAKE_TARGETS = "modules"
KERNEL_MODULE_AUTOLOAD += "agnocast"
