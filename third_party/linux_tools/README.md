# Linux monitor utilities

Pinned Debian 11 amd64 package payloads provide the CLI dependencies used by
monitor nodes and their fixtures. Bazel extracts them into a private repository;
it does not invoke apt, install maintainer scripts, configure services or change
host files. Each archive is selected by version and SHA256 in archives.json.
The runtime target retains tool binaries, their C library closure and wrappers
that use private libraries and C-locale output. No glibc or C++ runtime is taken
from these packages: the selected base-OS ABI and canonical GNU runtime supply
those platform libraries. This provider is prepared for Linux x86_64 only.

Register the runtime tree as package resources or declare it as test data; add
its bin directory to the process PATH. Kernel/device access, clock configuration,
network capture permissions and privileged services remain runtime prerequisites.
A bundled chronyc client does not provision chronyd. Never run the administrative
utilities against host devices merely to verify artifact availability.

The direct tools_test.sh probe passes utility startup, memory/disk output and a
bzip2/tar fixture round-trip against the extracted payloads. The edac-util client
has --help but no --version option. The Bazel tools_test and complete monitor suites also pass, including real
subprocess use, indexed staging and private mount characterization. These results
qualify the selected Linux x86_64 profile, not privileged device operations.
