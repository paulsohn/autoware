# C++ REST SDK

The local Velodyne monitor needs Microsoft's C++ REST SDK HTTP client and JSON
API. Neither selected registry supplies this module. The overlay pins the
upstream v2.10.19 archive by SHA256 and exposes one cc_library plus a shared
runtime owner, using the existing RCR Boost and OpenSSL providers.

Source selection follows Release/src/CMakeLists.txt for Linux/POSIX HTTP client,
listener, JSON, URI, OAuth, task scheduler and file streams. WebSockets and
compression are excluded; they are not used by this consumer. This is not a
claim to support every upstream SDK feature. The loopback HTTP/JSON monitor gate
also exercises the listener used by its fixture. The complete build and both
loopback monitor cases pass on Linux x86_64 with Clang 21/GNU, Boost 1.90 and the
existing OpenSSL owner. Keep the separate canonical Asio SSL implementation too.

The prefaced patches fix incomplete JSON-value ownership and removed Asio APIs.
The Asio patch retains Debian/Arch HTTP/scheduler changes plus the connection-pool
steady timer needed by the selected standalone Asio profile. Consumers combining
SDK headers with GoogleTest can define _TURN_OFF_PLATFORM_STRING locally to
avoid the SDK's U(...) macro collision. This does not qualify unused SDK profiles.
