The source files in agnocastlib, agnocast_buffer and rmw_agnocast come from
the corresponding src/ packages at [9bc83d11a](https://github.com/paulsohn/autoware/tree/9bc83d11ad5eb4ded1aa37abfe529651745407a7/src).
The Bazel module names agnocast_transport and rmw_agnocast_standalone distinguish
this revision during the cutover. The ELF and ROS package names follow upstream.
The host device and heap hook use the 2.4.1 ABI.

The discovery messages and gateway sources come from the same standalone
revision. Its [installation guide](https://github.com/paulsohn/autoware/blob/9bc83d11ad5eb4ded1aa37abfe529651745407a7/TUTORIAL.md)
specifies the released 2.4.1 heap hook and host driver. The
agnocast_heaphook and agnocast_kmod directories here carry those two components
from [AWF Agnocast 2.4.1](https://github.com/autowarefoundation/agnocast/tree/a6034b52ef9ce798a668fbafba9ce15e46436846).
The heap hook also carries the local Bazel definitions and Cargo.lock.
Build the kernel module against the deployment host's kernel headers.
