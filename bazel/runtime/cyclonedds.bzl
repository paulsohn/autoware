"""Discovery capacity for the full single-host planning simulator profile."""

# RMW defaults to indices 0..32; the original simulator starts more DDS processes.
# 119 keeps auto-selected unicast ports inside the standard per-domain range.
PLANNING_SIMULATOR_CYCLONEDDS_URI = "<CycloneDDS><Domain><Discovery><MaxAutoParticipantIndex>119</MaxAutoParticipantIndex></Discovery></Domain></CycloneDDS>"

# Raw LiDAR clouds can arrive in bursts larger than the default 1 MiB buffer.
MODULAR_REPLAY_CYCLONEDDS_URI = PLANNING_SIMULATOR_CYCLONEDDS_URI.replace(
    "</Domain>",
    '<Internal><SocketReceiveBufferSize min="8 MiB" max="8 MiB"/></Internal></Domain>',
)
