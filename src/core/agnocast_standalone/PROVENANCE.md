The source files in agnocastlib, agnocast_buffer and rmw_agnocast come from
the corresponding src/ packages at [9bc83d11a](https://github.com/paulsohn/autoware/tree/9bc83d11ad5eb4ded1aa37abfe529651745407a7/src).
The Bazel module names agnocast_transport and rmw_agnocast_standalone distinguish
this revision during the cutover. The ELF and ROS package names follow upstream.
The host device and heap hook use the 2.4.1 ABI.
