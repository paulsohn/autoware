# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Read-only prerequisites for an operator-provided CARLA test instance."""
import re


def probe_server(environment, client_factory):
    host = environment.get("CARLA_HOST", "").strip()
    if not host:
        raise ValueError("Set CARLA_HOST to a dedicated CARLA 1.0 test instance")
    try:
        port = int(environment.get("CARLA_PORT", "2000"))
    except ValueError as error:
        raise ValueError("CARLA_PORT must be an integer between 1 and 65535") from error
    if not 1 <= port <= 65535:
        raise ValueError("CARLA_PORT must be an integer between 1 and 65535")
    artifact = environment.get("CARLA_SERVER_ARTIFACT", "")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", artifact):
        raise ValueError("Set CARLA_SERVER_ARTIFACT to sha256:<archive checksum or OCI digest>")
    expected_server = environment.get("CARLA_SERVER_VERSION", "1.0")
    expected_client = environment.get("CARLA_CLIENT_VERSION", "1.0")
    for name, version in (("CARLA_SERVER_VERSION", expected_server), ("CARLA_CLIENT_VERSION", expected_client)):
        if not re.fullmatch(r"1\.0(?:-[0-9a-f]{7,40})?", version):
            raise ValueError(f"{name} must identify release 1.0 or an exact clean 1.0 commit")
    rmw = environment.get("RMW_IMPLEMENTATION")
    if rmw != "rmw_cyclonedds_cpp":
        raise ValueError("This live gate requires RMW_IMPLEMENTATION=rmw_cyclonedds_cpp")

    client = client_factory(host, port)
    client.set_timeout(5.0)
    try:
        server_version = client.get_server_version()
        client_version = client.get_client_version()
        if server_version != expected_server or client_version != expected_client:
            raise ValueError(
                f"CARLA 1.0 required; expected server={expected_server!r}, "
                f"expected client={expected_client!r}, server={server_version!r}, client={client_version!r}"
            )
        world = client.get_world()
        blueprints = world.get_blueprint_library()
        vehicle = blueprints.find("vehicle.lincoln.mkz")
        if not vehicle.has_attribute("ros2_autoware_control"):
            raise ValueError("The server lacks the native Autoware vehicle interface")
        for sensor in (
            "sensor.other.vehicle_status",
            "sensor.lidar.ray_cast",
            "sensor.other.imu",
            "sensor.other.autoware_gnss",
        ):
            blueprints.find(sensor)
        map_name = world.get_map().name
    except RuntimeError as error:
        raise RuntimeError(f"CARLA fixture at {host}:{port} is unavailable or incompatible: {error}") from error

    return {
        "host": host,
        "port": port,
        "operator_declared_artifact": artifact,
        "client_version": client_version,
        "server_version": server_version,
        "map": map_name,
        "test_rmw": rmw,
        "ros_domain_id": environment.get("ROS_DOMAIN_ID", "0"),
    }
