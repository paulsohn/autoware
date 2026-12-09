"""Pinned TensorRT releases and their currently supported target artifacts."""


TENSORRT_CATALOG = {
    "10.16.1.11": {
        "package_version": "10.16.1.11-1+cuda13.2",
        "artifacts": {
            "x86_64": {
                "repository": "tensorrt_artifacts_x86_64",
                "multiarch": "x86_64-linux-gnu",
                "debs": [
                    ("https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/libnvinfer10_10.16.1.11-1+cuda13.2_amd64.deb", "3d2caaf0796fab517fffea327727ef829f46510fb1cd6bcd0efc84cb3b1ef002"),
                    ("https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/libnvinfer-headers-dev_10.16.1.11-1+cuda13.2_amd64.deb", "8447e3fc65f46bf28907c7d03c39f3fa86ef2bf6ec46afb848ea6533fb7fcd65"),
                    ("https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/libnvinfer-headers-plugin-dev_10.16.1.11-1+cuda13.2_amd64.deb", "984928eb397f48c5b39b658bb6a2a77b188b094ea4e0091e3b6225a6c94f4b1f"),
                    ("https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/libnvinfer-plugin10_10.16.1.11-1+cuda13.2_amd64.deb", "05ea299164a1985c7f7cdfd3e218d3fa25a0be43d784fb16b6bc3d3fa29c4938"),
                    ("https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/libnvonnxparsers10_10.16.1.11-1+cuda13.2_amd64.deb", "cd379a1d03d92f104d5659e0cb62302a781a17806ba103c01a699da5c8648dd6"),
                    ("https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/libnvonnxparsers-dev_10.16.1.11-1+cuda13.2_amd64.deb", "9904cbbc32d4b0f8eb665ffd2758ee10b74a3a3afb19c8e164b2c4a83a98bcd1"),
                ],
            },
        },
    },
    "10.16.2.10": {
        "package_version": "10.16.2.10-1+cuda13.2",
        "artifacts": {
            "aarch64": {
                "repository": "tensorrt_artifacts_aarch64",
                "multiarch": "aarch64-linux-gnu",
                "debs": [
                    ("https://repo.download.nvidia.com/jetson/common/pool/main/t/tensorrt/libnvinfer10_10.16.2.10-1+cuda13.2_arm64.deb", "d02111e3600d91bef407fe537a4179445cdc73fb259bf1f83dd256804de1897e"),
                    ("https://repo.download.nvidia.com/jetson/common/pool/main/t/tensorrt/libnvinfer-headers-dev_10.16.2.10-1+cuda13.2_arm64.deb", "6208dbba5dc7fd04ca1bca71a3dcaed6642cb08765edbfcc10996b52844b2ec9"),
                    ("https://repo.download.nvidia.com/jetson/common/pool/main/t/tensorrt/libnvinfer-headers-plugin-dev_10.16.2.10-1+cuda13.2_arm64.deb", "951ebb46c7a33ff71dca064e62fab19c8ebdc4b895aa14027e6907113aa3e928"),
                    ("https://repo.download.nvidia.com/jetson/common/pool/main/t/tensorrt/libnvinfer-plugin10_10.16.2.10-1+cuda13.2_arm64.deb", "a19ba2f43860e768045947f59a63fecd1464feeba353bfb6a096985b3a634710"),
                    ("https://repo.download.nvidia.com/jetson/common/pool/main/t/tensorrt/libnvonnxparsers10_10.16.2.10-1+cuda13.2_arm64.deb", "f146cbcc4d5d0d29f2c0123dd6a4b16ed1159eff27d03beeab27bbe9a766bff8"),
                    ("https://repo.download.nvidia.com/jetson/common/pool/main/t/tensorrt/libnvonnxparsers-dev_10.16.2.10-1+cuda13.2_arm64.deb", "53bcf84f06c20f2b171379db79389d6680775a94c761b57ea7480134d0c038a7"),
                ],
            },
        },
    },
}
