# December 25, 2026 — unmodified Agnocast 3.0.0

## Checkpoint

The previous pilot is preserved at b75c3b6. Local commits 62b7156 and
cc2dff9 retain the overnight evidence and the experimental packed Buffer
work respectively. Neither is in the new native baseline. No timing or
endurance run was started. The host module stayed at 2.4.1+rmw.2,
srcversion 87B998E64119975CFE16348. Installing DKMS did not switch it.

Follow [the build and guest procedure](README.md). The 12 packages from
the pinned tag built in 12 min 42 s with Clang 21, Release (-O3), testing
enabled and one job. No tools or sources from the previous ROS overlays
were sourced. The additional probe was built separately. The tag and
the DKMS kernel source files match, excluding packaging metadata.
The installed 3.0.0 DKMS module was decompressed for the guest. The PPA
hook was downloaded with apt and extracted with dpkg-deb, without
changing the host hook.

| Input | Identity |
| --- | --- |
| Guest | 7.0.0-44-generic, 4 vCPUs, 3072 MiB, no network card |
| agnocast.ko | 68EDBA4928111204704F2F3, SHA256 fe2dc9f1e7539af68ed25dad78a6fe960f664960d4a6688ad02f735ccbdcb6d3 |
| Hook | 3.0.0-1~bpo24.04.1~ppa1, library SHA256 2f3238e076266a3e498373fbf8ad1fcea10fd03c49fb31c27d20c3a32bc343e8 |
| Native library | SHA256 d0fe4052dbec592f5d0dbc25b5f0ad204a8bd7c64e71758d2bde351217562291 |

## Native controls

The sample listener received ID 0. The service client received 5050 and
4950. Both checks passed twice, with the native bridge disabled. The
second guest cleared its application pools after one second.

The lifetime control delivered and validated all 128 samples in each
arm. RssShmem figures below are KiB from the second guest. The first
guest showed the same trend. This deliberately tests allocation and
lifetime, with no timing inference.

| Publisher | Sample 32 | 64 | 96 | 128 | Unique payload addresses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reused | 2944 | 2944 | 2944 | 2944 | 5 |
| Recreated after release | 16776 | 33168 | 49560 | 65952 | 128 |
| Recreated with loan held | 16776 | 33168 | 49560 | 65952 | 128 |

Stock publish returns payload addresses for deletion. PublisherBase
destruction uses REMOVE_PUBLISHER, which deletes unreferenced kernel
entries without returning their payload addresses. The growth is present
even when the reader releases before destruction. Freeing all outstanding
messages in the destructor would invalidate the held-reader case.

In a separate guest the first 15,935 reader creations succeeded while
one publisher kept the topic alive. Registration 15,936 failed with
AGNOCAST_ADD_SUBSCRIBER_CMD and ENOSPC. The publisher consumes the
first ID. The limit is cumulative while the topic exists. The fixture
expects a nonzero exit on this baseline. Retain its exact failure
signature and require completion of all 16,000 on a proposed fix.

These are pre-existing limitations in the new native baseline. Test
independent 3.0.0 ports of the previous subscriber slot and publisher
reclamation designs before choosing the lower layers. Retain an
unmodified split control for native parity. The measurements alone
provide no basis to require memfd or a modified heap hook.

## Native library suite

Both completed-workspace CTest runs passed 21 executables. Each had
750 completed GoogleTest cases and five upstream CIE timer skips
(EpollUpdateTest/2, AWF #1263). The final guest passed the application
pool check after one second. The monitor checks agnocast@PID only.
Two agnocast_heaphook_test@PID mock objects and the type registry were
still visible at guest shutdown. This is not proof of a clean long-term
shared memory footprint.

A preliminary run sourced only the generated dependency prefix before
the sample build finished. Its Agnocast-only CIE callback group test
timed out waiting for three messages. Adding a loopback peer alone
did not resolve it. The isolated executable and CTest passed with the
completed install, as did both full runs. No root cause established.
Use only the complete workspace as the reference. The earlier fixed
three-second pool check could fail after a passing CIE test. A diagnostic
guest showed the named pool at three seconds and gone by six. The
runner polls for up to 15 seconds and reports the actual wait.

This covers agnocastlib and the listed probes. The separate e2e launch
matrix, transport extraction, RMW tests and performance qualification
remain open.
