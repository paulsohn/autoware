"""Analysis checks for declared ROS package/type identities."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")
load(":interfaces.bzl", "RosInterfaceSetInfo")

def _descriptor_test_impl(ctx):
    env = analysistest.begin(ctx)
    descriptors = analysistest.target_under_test(env)[RosInterfaceSetInfo].descriptors.to_list()

    # Nested source directories preserve the declared ROS namespace.
    asserts.true(env, "tier4_perception_msgs/msg/DetectedObjectWithFeature" in descriptors, "tier4_perception_msgs/msg/DetectedObjectWithFeature")
    asserts.true(env, "tier4_perception_msgs/msg/TrafficLight" in descriptors, "tier4_perception_msgs/msg/TrafficLight")
    asserts.true(env, "tier4_perception_msgs/object_recognition/DetectedObjectWithFeature" not in descriptors, "tier4_perception_msgs/object_recognition/DetectedObjectWithFeature")
    asserts.true(env, "tier4_perception_msgs/traffic_light/TrafficLight" not in descriptors, "tier4_perception_msgs/traffic_light/TrafficLight")

    # Mixed packages expose their explicitly declared interfaces.
    for name in [
        "autoware_control_performance_analysis/msg/Error",
        "autoware_control_performance_analysis/msg/ErrorStamped",
        "autoware_control_performance_analysis/msg/FloatStamped",
        "autoware_control_performance_analysis/msg/DrivingMonitorStamped",
        "autoware_planning_validator/msg/PlanningValidatorStatus",
        "autoware_control_validator/msg/ControlValidatorStatus",
        "autoware_vehicle_cmd_gate/msg/IsFilterActivated",
        "autoware_operation_mode_transition_manager/msg/OperationModeTransitionManagerDebug",
        "autoware_adapi_version_msgs/srv/InterfaceVersion",
        "autoware_adapi_v1_msgs/msg/Heartbeat",
        "autoware_adapi_v1_msgs/srv/GetVehicleDimensions",
        "autoware_adapi_v1_msgs/srv/ListMrmDescription",
        "sensor_msgs/msg/LaserScan",
        "yabloc_particle_filter/msg/Particle",
        "yabloc_particle_filter/msg/ParticleArray",
        "tier4_system_msgs/msg/TrajectorySourceStatus",
        "tier4_system_msgs/srv/ChangeTrajectorySource",
        "tier4_system_msgs/srv/ChangeMrmRequest",
        "autoware_driving_mode_manager/msg/DebugModeRequest",
        "autoware_driving_mode_manager/msg/DebugModeFlags",
        "autoware_driving_mode_manager/msg/DebugModeFlagsItem",
        "autoware_trajectory_validator/msg/RiskLevel",
        "autoware_trajectory_validator/msg/MetricReport",
        "autoware_trajectory_validator/msg/ValidationReport",
        "autoware_trajectory_validator/msg/ValidationReportArray",
    ]:
        asserts.true(env, name in descriptors, name)

    # A repository can contain an independently named ROS package.
    for interface in [
        "msg/GridMap",
        "msg/GridMapInfo",
        "srv/GetGridMap",
        "srv/GetGridMapInfo",
        "srv/SetGridMap",
        "srv/ProcessFile",
    ]:
        asserts.true(env, "grid_map_msgs/" + interface in descriptors, "grid_map_msgs/" + interface)
        asserts.true(env, "grid_map/" + interface not in descriptors, "grid_map/" + interface)
    return analysistest.end(env)

descriptor_test = analysistest.make(_descriptor_test_impl)
