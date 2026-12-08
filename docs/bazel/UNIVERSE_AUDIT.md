# Autoware Universe package-contract audit

Status: 2026-12-01. The audit is complete with BEVFormer explicitly deferred under the [scope decision](JOURNAL.md#bevformer-scope-deferral). Scope: all **244 packages** in the [coverage census](UNIVERSE_COVERAGE.md). **243** have local MODULE/BUILD definitions; BEVFormer does not. This table reconciles inspected CMake/BUILD public surfaces, active original suites, root-owned companions and actual journal acceptance. Declaration presence and source-file matching are not passing module gates.

Scope amended 2026-12-08: the optional goal-planner C++ plotting examples are
[deliberately excluded](PLAN.md#future-python-goal-planner-visualizations).
The planner package retains its library/plugin and unit-test gate.

| State | Meaning |
| --- | --- |
| G | Explicit matching GNU-profile module evidence exists for the stated selected scope. Reuse remains valid only for unchanged code/configuration. |
| D | Explicitly deferred from current integration scope. Its module gate remains incomplete. |

Current reconciliation: **243 G, one D**. All available packages have complete selected-profile module evidence; the 173 historical GNU gates and their required enabled peers pass. Diffusion and classifier optional profiles, the installed YOLOX command modes and both shape command profiles also pass. BEVFormer remains unqualified. A query, dependency build or partial suite does not establish module acceptance.

Historical classification follows each accepted commit and its actual root runtime configuration, not keyword presence in the journal. All 173 original historical gates predate GNU selection ed9b4d071; later complete GNU gates are reused. See the [refresh evidence](JOURNAL.md#phase-9202-gnu-module-refresh).

The historical refresh preserves whole module suites plus existing root companions. Non-perception groups are common-1, control-1, evaluator-1, localization-1, map-1, planning-1/2/3, simulator-1, system-1 and vehicle-1. Additional groups are perception-cloud, perception-tracking, perception-traffic and sensing. Shape has separate CPU and default-GPU/root-peer selections. Required previously accepted Agnocast peers are additional executions with the matching device/hook, not implied by no-agnocast passes. The [GNU migration](JOURNAL.md#unified-gnu-runtime) does not retroactively qualify historical libc++ results.

Unless a row states otherwise, scope is selected Linux x86_64/Lyrical, Clang/libstdc++, Cyclone DDS and ordinary ROS execution. GPU rows cover only their linked model/precision/shape profiles. Preserve original disabled tests and explicit source skips separately from dependency-related skips. No general ARM/JetPack, Fast DDS, physical accuracy, real-time, full CARLA/simulator or deployment-export claim follows from these module gates. Their separate product/platform milestones remain required.

For RViz, the current [21-factory/seven-workflow gate](JOURNAL.md#phase-919-rviz-gate) includes all existing companions. Five older visualization packages and the dummy-object tools have no original functional suite and only a factory companion. Their G status establishes class lifecycle, not unexecuted widget behavior or reuse of an old simulator observation.

All 75 modules using the shared switchable main have matching post-correction consumer evidence, including both optional Diffusion profiles and the already-qualified shape profiles. The [template regression and consumer follow-up](JOURNAL.md#phase-9202-gnu-module-refresh) supplement their linked baseline entries.

Evidence links identify authoritative journal results. Public surfaces and limits below are concise audit summaries, not replacement procedures or copied journal narratives.


## Common

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_boundary_departure_checker | Uncrossable boundary checks; library | [9.10](JOURNAL.md#2026-11-26-phase-910--uncrossable-boundary-checks) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_component_interface_specs_universe | Universe component interface specifications; header/API | [7.3.2](JOURNAL.md#2026-11-22-phase-732--universe-component-interface-specifications) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_deprecated_boundary_departure_checker | Shared boundary-departure library; library | [7.3.2](JOURNAL.md#2026-11-21-phase-732--shared-boundary-departure-library) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1; figure export off |
| autoware_fake_test_node | Fake test node; library | [7.3.2](JOURNAL.md#2026-11-22-phase-732--fake-test-node) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_glog_component | ROS glog component; library, component/command | [9.3](JOURNAL.md#2026-11-23-phase-93--ros-glog-component) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_goal_distance_calculator | Goal distance and live input ownership; library, component/command | [9.10](JOURNAL.md#2026-11-26-phase-910--goal-distance-and-live-input-ownership) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1; live TF/route ownership |
| autoware_grid_map_utils | Local grid-map polygon iterator; library, native programs | [7.3.2](JOURNAL.md#2026-11-22-phase-732--local-grid-map-polygon-iterator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1; benchmark build only; no timing claim |
| autoware_obstacle_proximity_checker | Obstacle proximity checks; library | [9.10](JOURNAL.md#2026-11-26-phase-910--obstacle-proximity-checks) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_path_distance_calculator | Planned-route remaining distance; library, component/command | [9.10](JOURNAL.md#2026-11-26-phase-910--planned-route-remaining-distance) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_time_utils | Shared time utilities; library | [9.3](JOURNAL.md#2026-11-23-phase-93--shared-time-utilities) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_traffic_light_compliance_checker | Traffic-light compliance checks; library | [9.10](JOURNAL.md#2026-11-26-phase-910--traffic-light-compliance-checks) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_traffic_light_recognition_marker_publisher | traffic-light recognition text markers; library, component/command | [9.7](JOURNAL.md#2026-11-26-phase-97--traffic-light-recognition-text-markers) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_traffic_light_utils | Traffic-light utility library; library | [7.3.2](JOURNAL.md#2026-11-21-phase-732--traffic-light-utility-library) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |
| autoware_universe_utils | Shared utility library and three indexed native examples | [9.20.2](JOURNAL.md#phase-9202-universe-utils-examples) | **G**; original suite +three actual indexed examples |
| tier4_api_utils | Tier IV API helpers; header/API | [7.3.2](JOURNAL.md#2026-11-22-phase-732--tier-iv-api-helpers) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), common-1 |

## Control

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_autonomous_emergency_braking | Autonomous emergency braking; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--autonomous-emergency-braking) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_collision_detector | Collision detection node; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--collision-detection-node) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1; installed lifecycle; collision accuracy unqualified |
| autoware_control_command_gate | Control-command gate; library, component/command | [9.12](JOURNAL.md#2026-11-27--phase-912-control-command-gate) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1; ROS and explicit native child transport |
| autoware_control_performance_analysis | Control-performance analysis; library, component/command, interfaces | [9.12](JOURNAL.md#2026-11-27--phase-912-control-performance-analysis) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_control_validator | Control validation and status interface; library, component/command, interfaces | [7.3.2](JOURNAL.md#2026-11-22-phase-732--control-validation-and-status-interface) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_external_cmd_selector | External command selection; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--external-command-selection) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1; startup/configuration; full arbitration unqualified |
| autoware_joy_controller | Joystick controller; library, component/command | [9.12](JOURNAL.md#2026-11-27--phase-912-joystick-controller) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_lane_departure_checker | Lane-departure checking node; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--lane-departure-checking-node) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1; library +startup; full diagnostics unqualified |
| autoware_mpc_lateral_controller | Mpc lateral controller; library | [7.3.2](JOURNAL.md#2026-11-22-phase-732--mpc-lateral-controller) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_obstacle_collision_checker | Obstacle collision checker; library, component/command | [9.12](JOURNAL.md#2026-11-27--phase-912-obstacle-collision-checker) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_operation_mode_transition_manager | Operation-mode transition management; library, component/command, interfaces | [7.3.2](JOURNAL.md#2026-11-22-phase-732--operation-mode-transition-management) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_pid_longitudinal_controller | Pid longitudinal controller; library | [7.3.2](JOURNAL.md#2026-11-22-phase-732--pid-longitudinal-controller) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_predicted_path_checker | Predicted-path checker; library, component/command | [9.12](JOURNAL.md#2026-11-27--phase-912-predicted-path-checker) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_pure_pursuit | Pure pursuit; library | [7.3.2](JOURNAL.md#2026-11-22-phase-732--pure-pursuit) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_shift_decider | Shift selection; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--shift-selection) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_smart_mpc_trajectory_follower | Python controller/command, native NN extension and simulator/research helpers | [9.16](JOURNAL.md#phase-916-smart-mpc) | **G**; CPU nominal control/native NN; training/adaptation unqualified |
| autoware_spheric_collision_detector | Spheric collision detector; library, component/command | [9.12](JOURNAL.md#2026-11-27--phase-912-spheric-collision-detector) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1; zero-case original runner +real added collision peer |
| autoware_stop_mode_operator | Stop-mode operator; library, component/command | [9.12](JOURNAL.md#2026-11-27--phase-912-stop-mode-operator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_trajectory_follower_base | Trajectory follower base; header/API | [7.3.2](JOURNAL.md#2026-11-22-phase-732--trajectory-follower-base) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_trajectory_follower_node | Trajectory follower node; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--trajectory-follower-node) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |
| autoware_vehicle_cmd_gate | Vehicle command gate; library, component/command, interfaces | [7.3.2](JOURNAL.md#2026-11-22-phase-732--vehicle-command-gate) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), control-1 |

## End-to-end

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_tensorrt_vad | Six-camera temporal VAD CUDA/TensorRT backbone/head pipeline, component and command | [9.16](JOURNAL.md#phase-916-vad-native) | **G**; FP16 backbone/FP32 heads; raw inference; compressed load only |

## Evaluator

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_control_evaluator | Control evaluation; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--control-evaluation) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), evaluator-1 |
| autoware_evaluation_adapter | Evaluation adapter; library, component/command | [9.18.1](JOURNAL.md#phase-918-evaluation-adapter) | **G**; selected complete module gate |
| autoware_kinematic_evaluator | Kinematic evaluator; library, component/command | [9.18.1](JOURNAL.md#phase-918-kinematic-evaluator) | **G**; selected complete module gate |
| autoware_localization_evaluator | Localization evaluator; library, component/command | [9.18.1](JOURNAL.md#phase-918-localization-evaluator) | **G**; selected complete module gate |
| autoware_perception_online_evaluator | Perception analytics and evaluation; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--perception-analytics-and-evaluation) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), evaluator-1 |
| autoware_planning_evaluator | Planning evaluator; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--planning-evaluator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), evaluator-1 |
| autoware_scenario_simulator_v2_adapter | Scenario metric and diagnostic adapter; library, component/command | [9.18.1](JOURNAL.md#phase-918-scenario-adapter) | **G**; selected complete module gate |

## Examples

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_diagnostic_graph_test_examples | Diagnostic graph examples; indexed resources | [9.17.6](JOURNAL.md#phase-917-diagnostic-examples) | **G**; selected complete module gate |

## Localization

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_ar_tag_based_localizer | AR-tag localization; library, component/command | [9.8](JOURNAL.md#2026-11-26-phase-98--ar-tag-localization) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| autoware_geo_pose_projector | geographic pose projection; library, component/command | [9.8](JOURNAL.md#2026-11-26-phase-98--geographic-pose-projection) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| autoware_landmark_manager | landmark support; library | [9.8](JOURNAL.md#2026-11-26-phase-98--landmark-support) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| autoware_lidar_marker_localizer | LiDAR marker localization; library, component/command | [9.8](JOURNAL.md#2026-11-26-phase-98--lidar-marker-localization) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1; selected intensity formats; rotated covariance unqualified |
| autoware_localization_error_monitor | localization error ellipses and diagnostics; library, component/command | [9.8](JOURNAL.md#2026-11-26-phase-98--localization-error-ellipses-and-diagnostics) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| autoware_pose_covariance_modifier | pose covariance selection; library, component/command | [9.8](JOURNAL.md#2026-11-26-phase-98--pose-covariance-selection) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| autoware_pose_estimator_arbiter | pose estimator arbitration and example rules; library, component/command | [9.8](JOURNAL.md#2026-11-26-phase-98--pose-estimator-arbitration-and-example-rules) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| autoware_pose_initialization_requester | automatic initialization requests; library, component/command | [9.8](JOURNAL.md#2026-11-26-phase-98--automatic-initialization-requests) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| autoware_pose_instability_detector | pose instability monitoring; library, component/command | [9.8](JOURNAL.md#2026-11-26-phase-98--pose-instability-monitoring) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| yabloc_common | YabLoc common support; library, component/command | [9.9](JOURNAL.md#2026-11-26-phase-99--yabloc-common-support) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| yabloc_image_processing | YabLoc image processing; library, component/command | [9.9](JOURNAL.md#2026-11-26-phase-99--yabloc-image-processing) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| yabloc_monitor | YabLoc availability monitoring; library, component/command | [9.9](JOURNAL.md#2026-11-26-phase-99--yabloc-availability-monitoring) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| yabloc_particle_filter | YabLoc particle filtering and correction; library, component/command, interfaces | [9.9](JOURNAL.md#2026-11-26-phase-99--yabloc-particle-filtering-and-correction) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |
| yabloc_pose_initializer | Model-backed YabLoc pose initialization; library, component/command | [9.9](JOURNAL.md#2026-11-26-phase-99--model-backed-yabloc-pose-initialization) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), localization-1 |

## Map

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_map_tf_generator | Map viewer TF provider; library, component/command | [7.3.3](JOURNAL.md#2026-11-22-phase-733--map-viewer-tf-provider) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), map-1 |

## Perception

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_bevfusion | LiDAR and six-camera/LiDAR detector; three DSOs, node and indexed model resources | [9.15](JOURNAL.md#phase-915-bevfusion); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP16 LiDAR-only and camera/LiDAR |
| autoware_bytetrack | CPU tracker/wrapper, tracking node and annotated-image visualizer | [9.13](JOURNAL.md#phase-913-bytetrack) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_camera_streampetr | Five-camera temporal detector, three model stages, three DSOs and node | [9.15](JOURNAL.md#phase-915-streampetr); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP16 five-camera temporal stages |
| autoware_cluster_merger | Synchronized transformed cluster merging component and command | [9.5](JOURNAL.md#2026-11-23-phase-95--cluster-merger) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_compare_map_segmentation | Six static/dynamic map, elevation and lanelet cloud filtering components/commands | [9.5](JOURNAL.md#2026-11-24-phase-95--map-comparison-and-laneletelevation-filtering) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_crosswalk_traffic_light_estimator | Mapped crosswalk signal inference/flashing detection component and command | [9.7](JOURNAL.md#2026-11-26-phase-97--crosswalk-inference-and-flashing) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-traffic |
| autoware_detected_object_feature_remover | Detected-object feature removal component and command | [9.6](JOURNAL.md#2026-11-24-phase-96--detected-object-feature-removal) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_detected_object_validation | Five object validation/lanelet-filter components and commands | [9.5](JOURNAL.md#2026-11-24-phase-95--detected-object-validation) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_detection_by_tracker | Tracker-assisted cluster detection/extrapolation component and command | [9.5](JOURNAL.md#2026-11-24-phase-95--tracker-based-detection) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_elevation_map_loader | Point-cloud elevation generation/inpainting and SQLite cache reload node | [9.5](JOURNAL.md#2026-11-24-phase-95--elevation-map-generation-and-cache-reload) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_euclidean_cluster | Plain/voxel/semantic clustering libraries, three components and commands | [9.5](JOURNAL.md#2026-11-24-phase-95--euclidean-and-semantic-clustering) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_ground_segmentation | CPU ray, RANSAC and scan ground filters/components/commands | [9.5](JOURNAL.md#2026-11-24-phase-95--ground-segmentation) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_ground_segmentation_cuda | CUDA ground classifier and node; two DSOs and composable launcher | [9.14](JOURNAL.md#phase-914-ground-cuda); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; ROS/negotiated input; ROS/Agnocast output |
| autoware_image_object_locator | Camera-ROI projection/covariance to 3D object component and command | [9.6](JOURNAL.md#2026-11-24-phase-96--image-object-localization) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_image_projection_based_fusion | Four CPU camera/LiDAR fusion components plus CUDA PointPainting detector; five commands | [9.15](JOURNAL.md#phase-915-projection-fusion); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; CPU fusion +FP16 PointPainting; association enabled peer |
| autoware_lidar_apollo_instance_segmentation | LiDAR feature generation, TensorRT segmentation/clustering node and indexed resources | [9.14](JOURNAL.md#phase-914-apollo); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP32 three model/sensor profiles, cold/warm |
| autoware_lidar_centerpoint | CUDA/native detector/component three-DSO API, four indexed model bundles | [9.14](JOURNAL.md#phase-914-centerpoint); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP16 four model profiles; single-frame |
| autoware_lidar_frnet | CUDA/native LiDAR segmentation, visualization/filtering node; three DSOs | [9.14](JOURNAL.md#phase-914-frnet); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP16 OT128/QT128; non-LTO selected |
| autoware_lidar_transfusion | CUDA sweep/shuffle/voxel/proposal detector and three-DSO node API | [9.14](JOURNAL.md#phase-914-transfusion); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP16 single-frame; legacy CMake-disabled tests retained |
| autoware_map_based_prediction | Map-based object-prediction library/component, installed command and YAML | [7.3.2](JOURNAL.md#2026-11-22-phase-732--map-based-object-prediction) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_multi_object_tracker | Multi-object data association/tracking library, node and resources | [7.3.2](JOURNAL.md#2026-11-22-phase-732--multi-object-tracking) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking; [epoch-window fix](JOURNAL.md#phase-9211-tracker-zero-clock), all 63 original cases plus two regressions and actual composed replay |
| autoware_object_merger | Object association/fusion merge component and command | [9.6](JOURNAL.md#2026-11-24-phase-96--object-association-and-fusion-merge) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_object_sorter | Detected/tracked object sorting components and commands | [9.6](JOURNAL.md#2026-11-24-phase-96--detectedtracked-object-sorting) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_occupancy_grid_map_outlier_filter | Synchronized grid/cloud outlier-filter component and command | [9.5](JOURNAL.md#2026-11-24-phase-95--occupancy-grid-outlier-filtering) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_predicted_path_postprocessor | Collision/speed/static-penetration path-processing library/component and command | [9.6](JOURNAL.md#2026-11-24-phase-96--predicted-path-processing-and-group-acceptance) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_probabilistic_occupancy_grid_map | CPU laser-scan and CUDA pointcloud grid/updater nodes plus synchronized fusion | [9.20.2](JOURNAL.md#phase-9202-occupancy-cuda) | **G**; CPU/CUDA/fusion; enabled peer; CUDA-hidden CPU execution |
| autoware_ptv3 | CUDA encoder plus segmentation/detection heads, native node and three DSOs | [9.14](JOURNAL.md#phase-914-ptv3); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP16 selected model/voxel profile; single-frame |
| autoware_radar_fusion_to_detected_object | Radar/LiDAR detection fusion component and command | [9.2](JOURNAL.md#2026-11-23-phase-92--radar-fusion-into-detected-objects) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_radar_object_tracker | Radar tracking utility library/component and command | [9.2](JOURNAL.md#2026-11-23-phase-92--radar-object-tracking) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_radar_tracks_msgs_converter | Radar-tracks message conversion component and command | [9.2](JOURNAL.md#2026-11-23-phase-92--radar-tracks-message-conversion) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_raindrop_cluster_filter | Low-intensity cluster filter library/component and command | [9.5](JOURNAL.md#2026-11-24-phase-95--raindrop-cluster-filtering) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-cloud |
| autoware_shape_estimation | Geometry fitting plus optional TensorRT learned-shape estimator/node | [9.5](JOURNAL.md#2026-11-24-phase-95--geometric-and-learned-shape-estimation); [commands](JOURNAL.md#phase-9202-shape-native-commands) | **G**; complete CPU/GPU original and command gates; learned numeric/preparation is RCLCPP; geometric transport also Agnocast; no trained-model accuracy claim |
| autoware_simpl_prediction | CPU history/map/tensor helpers plus optional TensorRT prediction node | [9.20.2](JOURNAL.md#phase-9202-simpl-cpu); [GPU](JOURNAL.md#phase-916-simpl-prediction) | **G**; 49 originals CPU/GPU; CPU helpers have no node |
| autoware_simple_object_merger | Simple detected/tracked object merging components and commands | [9.2](JOURNAL.md#2026-11-23-phase-92--simple-detectedtracked-object-merging) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_tensorrt_bevdet | Six-camera temporal BEV detector node using vendor CUDA/TRT provider | [9.15](JOURNAL.md#phase-915-bevdet); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP16 six-camera temporal; default CPU JPEG decoding |
| autoware_tensorrt_bevformer | Six-camera temporal BEV TensorRT detector and custom tensorrt_ops plugin library | [9.20.2](JOURNAL.md#phase-9202-bevformer-prerequisite); [deferral](JOURNAL.md#bevformer-scope-deferral) | **D**: compatible ONNX/export environment unqualified; plugin/model/node gate incomplete |
| autoware_tensorrt_classifier | Reusable TensorRT classifier and CUDA preprocessing shared libraries | [6.4.3](JOURNAL.md#2026-11-19-phase-643--tensorrt-classifier); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; selected GPU FP32/FP16; INT8 failure retained separately |
| autoware_tensorrt_plugins | TensorRT plugin DSO, creator registration and reference CUDA kernels | [6.4.2](JOURNAL.md#2026-11-19-phase-642--complete-tensorrt-plugin-library); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; selected complete module gate |
| autoware_tensorrt_yolox | Detection/multitask TensorRT library/node, model-aware launch and preparation CLI | [6.5.5](JOURNAL.md#2026-11-23-phase-655--standalone-yolox-preparation-and-prepared-engine-startup); [GNU](JOURNAL.md#unified-gnu-runtime); [commands](JOURNAL.md#phase-9202-yolox-commands) | **G**; complete original/cache/SDK gate +indexed node cold/warm +single-image save/default-window commands |
| autoware_tracking_object_merger | Decorative tracking-object merge component and command | [9.6](JOURNAL.md#2026-11-24-phase-96--decorative-tracking-object-merge) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-tracking |
| autoware_traffic_light_arbiter | Mapped traffic-signal arbitration core/node and command | [9.7](JOURNAL.md#2026-11-26-phase-97--traffic-light-arbitration) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-traffic |
| autoware_traffic_light_category_merger | Car/pedestrian category merge helper/node and command | [9.7](JOURNAL.md#2026-11-26-phase-97--traffic-light-category-merger) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-traffic |
| autoware_traffic_light_classifier | HSV CPU and headless GPU classifier, component/command and opt-in Qt/X11 debug tool | [profile gate](JOURNAL.md#phase-9202-classifier-profiles) | **G**; 38 CPU/60 GPU originals, actual model/launcher/pipeline and red ROI/q checks; field recognition accuracy unqualified |
| autoware_traffic_light_fine_detector | Batch-six TensorRT fine-detector component/command and ROI geometry helpers | [9.13](JOURNAL.md#phase-913-fine-detector); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; FP16 real model; exact/approximate sync |
| autoware_traffic_light_map_based_detector | Mapped bulb projection/ROI geometry component and command | [9.7](JOURNAL.md#2026-11-26-phase-97--map-based-traffic-light-roi-projection) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-traffic |
| autoware_traffic_light_multi_camera_fusion | Multi-camera traffic-signal fusion core/node and command | [9.7](JOURNAL.md#2026-11-26-phase-97--multi-camera-traffic-light-fusion) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-traffic |
| autoware_traffic_light_occlusion_predictor | Cloud-based traffic-light occlusion estimator component and command | [9.7](JOURNAL.md#2026-11-26-phase-97--traffic-light-cloud-occlusion) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-traffic |
| autoware_traffic_light_pipeline | Shared traffic-recognition process/node, component/command and model-aware compositions | [9.13](JOURNAL.md#phase-913-pipeline); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; actual shared-process composition/model-aware launch |
| autoware_traffic_light_selector | Traffic-signal camera geometry/selection core/node and command | [9.7](JOURNAL.md#2026-11-26-phase-97--traffic-light-roi-selector) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-traffic |
| autoware_traffic_light_visualization | Signal/image overlays and mapped marker visualizer components/commands | [9.7](JOURNAL.md#2026-11-26-phase-97--traffic-light-image-and-map-visualization) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), perception-traffic |
| perception_utils | Library-only BEV NMS, detection remapping, utilities and run-length codec; ament package identity | [9.20.2](JOURNAL.md#phase-9202-perception-utils-index) | **G**; all three original runners; library/index only |

## Planning

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_behavior_path_avoidance_by_lane_change_module | Avoidance-by-lane-change scene plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--avoidance-by-lane-change-scene-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_bidirectional_traffic_module | Bidirectional-traffic scene plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--bidirectional-traffic-scene-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_direction_change_module | Direction-change scene plugin; library, plugins | [9.11](JOURNAL.md#2026-11-26-phase-911--direction-change-scene-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_dynamic_obstacle_avoidance_module | Dynamic obstacle-avoidance scene plugin; library, plugins | [9.11](JOURNAL.md#2026-11-26-phase-911--dynamic-obstacle-avoidance-scene-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_external_request_lane_change_module | External-request lane-change scene managers; library, plugins | [9.11](JOURNAL.md#2026-11-26-phase-911--external-request-lane-change-scene-managers) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_goal_planner_module | Goal-search/pull-over library/plugin; optional C++ plotting examples deliberately excluded | [current scope](JOURNAL.md#goal-plotting-coverage-exclusion) | **G**; complete active original suite +plugin; [future Python feature](PLAN.md#future-python-goal-planner-visualizations) |
| autoware_behavior_path_lane_change_module | Lane-change scene plugins; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--lane-change-scene-plugins) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_planner | Behavior-path planner node; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--behavior-path-planner-node) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_planner_common | Shared behavior-path planning library; library | [7.3.2](JOURNAL.md#2026-11-21-phase-732--shared-behavior-path-planning-library) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_sampling_planner_module | Sampling behavior-path plugin; library, plugins | [9.11](JOURNAL.md#2026-11-27--phase-911-sampling-behavior-path-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_side_shift_module | Side-shift scene plugin and executable loading; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--side-shift-scene-plugin-and-executable-loading) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_start_planner_module | Start-planner scene plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--start-planner-scene-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_path_static_obstacle_avoidance_module | Static-obstacle-avoidance scene plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--static-obstacle-avoidance-scene-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_blind_spot_module | Blind-spot behavior-velocity plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--blind-spot-behavior-velocity-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_crosswalk_module | Crosswalk library/plugins and indexed TTC/TTV Python command | [9.20.2](JOURNAL.md#phase-9202-crosswalk-plotter) | **G**; original suite +both plugin profiles +TTC/TTV tool |
| autoware_behavior_velocity_detection_area_module | Detection-area behavior-velocity plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--detection-area-behavior-velocity-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_intersection_module | Intersection library/plugins, utility API and indexed TTC Python command | [9.20.2](JOURNAL.md#phase-9202-intersection-ttc) | **G**; original suite/UUID +both plugin profiles +Tk GIF tool |
| autoware_behavior_velocity_no_drivable_lane_module | No-drivable-lane velocity plugin; library, plugins | [9.11](JOURNAL.md#2026-11-27-phase-911--no-drivable-lane-velocity-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_no_stopping_area_module | No-stopping-area behavior-velocity plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--no-stopping-area-behavior-velocity-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_occlusion_spot_module | Occlusion-spot velocity plugin; library, plugins | [9.11](JOURNAL.md#2026-11-27-phase-911--occlusion-spot-velocity-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_roundabout_module | Roundabout library/plugins and indexed TTC Python command | [9.20.2](JOURNAL.md#phase-9202-roundabout-gnu-command) | **G**; complete existing plugin/composition/Tk GIF gate |
| autoware_behavior_velocity_rtc_interface | Behavior-velocity RTC scene support; library | [7.3.2](JOURNAL.md#2026-11-22-phase-732--behavior-velocity-rtc-scene-support) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_speed_bump_module | Speed-bump velocity plugin; library, plugins | [9.11](JOURNAL.md#2026-11-27-phase-911--speed-bump-velocity-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_template_module | Template velocity plugin and joint experimental gate; library, plugins | [9.11](JOURNAL.md#2026-11-27-phase-911--template-velocity-plugin-and-joint-experimental-gate) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_traffic_light_module | Traffic-light library/plugins and indexed dilemma-zone Python command | [9.20.2](JOURNAL.md#phase-9202-traffic-plotter) | **G**; original suite +both plugin profiles +dilemma plotter |
| autoware_behavior_velocity_virtual_traffic_light_module | Virtual-traffic-light behavior-velocity plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--virtual-traffic-light-behavior-velocity-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_behavior_velocity_walkway_module | Walkway behavior-velocity plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--walkway-behavior-velocity-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-1 |
| autoware_bezier_sampler | Sampler spline derivatives at the first knot; library | [9.11](JOURNAL.md#2026-11-27--phase-911-sampler-spline-derivatives-at-the-first-knot) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_costmap_generator | Costmap generator; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--costmap-generator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_diffusion_planner | Parameterized native TensorRT and optional ORT CPU/CUDA/TensorRT planner; component, command, indexed models | [backend gate](JOURNAL.md#phase-9202-diffusion-ort) | **G**; 122 originals, actual model/planner/stage and installed-container gates; numerical diagnostics do not qualify driving accuracy |
| autoware_external_velocity_limit_selector | External velocity limit selection; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--external-velocity-limit-selection) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_freespace_planner | Freespace planner; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--freespace-planner) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_freespace_planning_algorithms | Freespace planning algorithms and Python binding; library, native programs, Python tools | [7.3.2](JOURNAL.md#2026-11-21-phase-732--freespace-planning-algorithms-and-python-binding) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2; native +Python binding/help; interactive plot unqualified |
| autoware_frenet_planner | Sampler spline derivatives at the first knot; library | [9.11](JOURNAL.md#2026-11-27--phase-911-sampler-spline-derivatives-at-the-first-knot) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_hazard_lights_selector | Hazard lights selector; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--hazard-lights-selector) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_in_lane_mrm_planner | In-lane MRM planner; library, component/command, Python tools | [9.11](JOURNAL.md#2026-11-27--phase-911-in-lane-mrm-planner); [9.20.2](JOURNAL.md#phase-9202-inlane-gnu-analyzer) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_manual_lane_change_handler | Manual lane selection; library, component/command | [7.3.2](JOURNAL.md#2026-11-21-phase-732--manual-lane-selection) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_minimum_rule_based_planner | Minimum-rule-based planner; library, component/command, plugins | [9.11](JOURNAL.md#2026-11-27--phase-911-minimum-rule-based-planner); [9.20.2](JOURNAL.md#phase-9202-minrule-gtest-ownership) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_mission_planner_universe | Universe mission planner; library, component/command | [7.3.2](JOURNAL.md#2026-11-21-phase-732--universe-mission-planner) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_motion_velocity_boundary_departure_prevention_module | Boundary-departure prevention motion plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--boundary-departure-prevention-motion-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_motion_velocity_dynamic_obstacle_stop_module | Dynamic-obstacle-stop motion plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--dynamic-obstacle-stop-motion-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_motion_velocity_obstacle_cruise_module | Obstacle-cruise motion plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--obstacle-cruise-motion-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_motion_velocity_obstacle_slow_down_module | Obstacle-slow-down motion plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--obstacle-slow-down-motion-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_motion_velocity_obstacle_velocity_limiter_module | Obstacle velocity limiter motion plugin; library, native programs, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--obstacle-velocity-limiter-motion-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_motion_velocity_out_of_lane_module | Out-of-lane motion plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--out-of-lane-motion-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_motion_velocity_road_user_stop_module | Road-user stop motion plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--road-user-stop-motion-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_motion_velocity_run_out_module | Run-out motion plugin; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--run-out-motion-plugin) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_path_optimizer | Local path optimizer with generated MPC; library, component/command, Python tools | [7.3.2](JOURNAL.md#2026-11-22-phase-732--local-path-optimizer-with-generated-mpc) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2; actual generated MPC +indexed startup/plotter help |
| autoware_path_sampler | Path-sampler provider and node; library, component/command | [9.11](JOURNAL.md#2026-11-27--phase-911-path-sampler-provider-and-node) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2 |
| autoware_path_smoother | Path smoother; library, component/command, Python tools | [7.3.2](JOURNAL.md#2026-11-22-phase-732--path-smoother) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-2; native +indexed startup/plotter help |
| autoware_planning_validator | Planning validator node and status interface; library, component/command, interfaces | [7.3.2](JOURNAL.md#2026-11-22-phase-732--planning-validator-node-and-status-interface) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_planning_validator_intersection_collision_checker | Planning validator intersection collision checker; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--planning-validator-intersection-collision-checker) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_planning_validator_latency_checker | Planning validator latency checker; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--planning-validator-latency-checker) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_planning_validator_rear_collision_checker | Planning validator rear collision checker; library, plugins | [7.3.2](JOURNAL.md#2026-11-22-phase-732--planning-validator-rear-collision-checker) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_planning_validator_test_utils | Planning validator test utils; library | [7.3.2](JOURNAL.md#2026-11-22-phase-732--planning-validator-test-utils) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_planning_validator_trajectory_checker | Original trajectory-checker constexpr fixture with GNU; library, plugins | [GNU source gate](JOURNAL.md#gnu-checker-cleanup) | **G**; selected complete module gate |
| autoware_remaining_distance_time_calculator | Remaining distance time calculator; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--remaining-distance-time-calculator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3; startup; route-distance accuracy unqualified |
| autoware_rtc_interface | Shared RTC coordination library; library | [7.3.2](JOURNAL.md#2026-11-21-phase-732--shared-rtc-coordination-library) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3; rclcpp lifecycle; enabled transport unqualified |
| autoware_sampler_common | Sampler spline derivatives at the first knot; library | [9.11](JOURNAL.md#2026-11-27--phase-911-sampler-spline-derivatives-at-the-first-knot) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3; two original explicit skips retained |
| autoware_scenario_selector | Scenario selector; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--scenario-selector) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_surround_obstacle_checker | Surround-obstacle checker; library, component/command | [9.11](JOURNAL.md#2026-11-27--phase-911-surround-obstacle-checker) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_trajectory_adapter | Trajectory adaptation and latency; library | [9.10](JOURNAL.md#2026-11-26-phase-910--trajectory-adaptation-and-latency) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_trajectory_concatenator | Candidate trajectory concatenation and wrapper clocks; library | [9.10](JOURNAL.md#2026-11-26-phase-910--candidate-trajectory-concatenation-and-wrapper-clocks) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_trajectory_gate | Trajectory source gating and timeout diagnostics; library, component/command | [9.10](JOURNAL.md#2026-11-26-phase-910--trajectory-source-gating-and-timeout-diagnostics) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_trajectory_modifier | Trajectory modification and temporal MPC; library, component/command, plugins | [9.10](JOURNAL.md#2026-11-26-phase-910--trajectory-modification-and-temporal-mpc) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_trajectory_ranker | Trajectory ranking and six indexed metrics; library, plugins | [9.10](JOURNAL.md#2026-11-26-phase-910--trajectory-ranking-and-six-indexed-metrics) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_trajectory_selector | Trajectory selector and complete selection pipeline; library, component/command | [9.10](JOURNAL.md#2026-11-26-phase-910--trajectory-selector-and-complete-selection-pipeline) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |
| autoware_trajectory_validator | Trajectory validator, indexed plugins and report interfaces; library, plugins, interfaces | [9.10](JOURNAL.md#2026-11-26-phase-910--trajectory-validator-indexed-plugins-and-report-interfaces) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), planning-3 |

## Sensing

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_calibration_status_classifier | Sensor filters, CUDA preprocessing, model classifier and diagnostic/service node | [9.13](JOURNAL.md#phase-913-calibration-classifier); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; original five suites +FP16 model/service diagnostics |
| autoware_cuda_pointcloud_preprocessor | CUDA concatenation/downsample/crop/transform libraries, blackboard input and wrapper output commands | [9.14](JOURNAL.md#phase-914-cuda-preprocessor); [GNU](JOURNAL.md#unified-gnu-runtime) | **G**; CUDA originals +selected transport; no native Agnocast input |
| autoware_image_transport_decompressor | Compressed-image decoder/node shared libraries, component and command | [6.4.4](JOURNAL.md#2026-11-19-phase-644--image-transport-decompressor) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |
| autoware_imu_corrector | IMU correction and gyro bias/scale EKF estimator components/commands | [9.4](JOURNAL.md#2026-11-23-phase-94--imu-correction-and-gyro-estimation) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |
| autoware_pcl_extensions | Compiled PCL voxel-grid point-type extensions and indexed library identity | [9.4](JOURNAL.md#2026-11-23-phase-94--pcl-voxel-extensions) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |
| autoware_pointcloud_preprocessor | CPU cloud filters/concatenation, standalone no-ROS example, components/commands and Python launch tests | [9.4](JOURNAL.md#2026-11-23-phase-94--cpu-point-cloud-preprocessor) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |
| autoware_radar_objects_adapter | RadarObjects to detected/tracked conversion library and wrapper node | [9.1](JOURNAL.md#2026-11-23-phase-91--radar-objects-adapter) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |
| autoware_radar_scan_to_pointcloud2 | Radar-return to PointCloud2 converter component and command | [9.1](JOURNAL.md#2026-11-23-phase-91--radar-scan-to-pointcloud2) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |
| autoware_radar_static_pointcloud_filter | Radar/odometry/TF static-versus-dynamic partition component and command | [9.1](JOURNAL.md#2026-11-23-phase-91--static-radar-point-cloud-filtering) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |
| autoware_radar_threshold_filter | Amplitude/range/azimuth/height radar return filter component and command | [9.1](JOURNAL.md#2026-11-23-phase-91--radar-threshold-filter) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |
| autoware_radar_tracks_noise_filter | Crossing/noise radar-track partition component and command | [9.1](JOURNAL.md#2026-11-23-phase-91--radar-track-crossing-noise-filter) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), sensing |

## Simulator

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_carla_interface | CARLA client and adapter gate; library, component/command, Python tools | [9.18.2](JOURNAL.md#phase-9182-carla-gate) | **G**; real client/server-free suite; full server gate deferred |
| autoware_dummy_diag_publisher | Dummy diagnostic publication and system gate; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--dummy-diagnostic-publication-and-system-gate) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), simulator-1 |
| autoware_dummy_infrastructure | Dummy infrastructure; library, component/command | [9.18.1](JOURNAL.md#phase-918-dummy-infrastructure) | **G**; selected complete module gate |
| autoware_dummy_traffic_light_publisher | Dummy traffic-light publication; library, native programs | [7.3.2](JOURNAL.md#2026-11-22-phase-732--dummy-traffic-light-publication) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), simulator-1 |
| autoware_fault_injection | Fault injection; library, component/command | [9.18.1](JOURNAL.md#phase-918-fault-injection) | **G**; selected complete module gate |
| autoware_redundancy_command_selector | Redundancy command selector; library, component/command | [9.18.1](JOURNAL.md#phase-918-redundancy-selector) | **G**; selected complete module gate |
| autoware_vehicle_door_simulator | Vehicle door simulator; library, native programs | [7.3.1](JOURNAL.md#2026-11-21-phase-731--vehicle-door-simulator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), simulator-1 |
| tier4_dummy_object_rviz_plugin | Six dummy-object/checkpoint RViz tools and resources | [7.3.4](JOURNAL.md#2026-11-22-phase-734--tier4_dummy_object_rviz_plugin-bazel-module); [9.19](JOURNAL.md#phase-919-rviz-gate) | **G**; factory lifecycle only; no original functional suite |

## System

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_adapi_visualizers | ADAPI planning-factor visualizer; Python tools | [9.17.6](JOURNAL.md#phase-917-adapi-visualizers) | **G**; live marker/indexed command; original lint skip retained |
| autoware_command_mode_decider | Command-mode decider framework; library, component/command | [9.17.1](JOURNAL.md#phase-917-decider) | **G**; selected complete module gate |
| autoware_command_mode_decider_plugins | Default command-mode decision policy; library, plugins | [9.17.1](JOURNAL.md#phase-917-decider-policy) | **G**; selected complete module gate |
| autoware_command_mode_switcher | Command-mode switcher framework; library, component/command | [9.17.2](JOURNAL.md#phase-917-switcher) | **G**; selected complete module gate |
| autoware_command_mode_switcher_plugins | Command-mode switcher plugins; library, plugins | [9.17.2](JOURNAL.md#phase-917-switcher-plugins) | **G**; selected complete module gate |
| autoware_command_mode_types | Command-mode/source type headers; header/API | [9.3](JOURNAL.md#2026-11-23-phase-93--command-modesource-type-headers) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_component_state_monitor | Component state monitoring; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--component-state-monitoring) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_default_adapi_universe | Universe default AD API; library, component/command, Python tools | [7.3.2](JOURNAL.md#2026-11-22-phase-732--universe-default-ad-api) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1; 16 installed profiles +combined launch; no original Universe suite |
| autoware_diagnostic_graph_aggregator | Diagnostic graph aggregation; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--diagnostic-graph-aggregation) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_diagnostic_graph_merger | Diagnostic graph merger; library, component/command | [9.17.6](JOURNAL.md#phase-917-diagnostic-merger) | **G**; selected complete module gate |
| autoware_diagnostic_graph_utils | Diagnostic graph utilities; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--diagnostic-graph-utilities) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_driving_mode_manager | Driving-mode manager; library, component/command, plugins, interfaces | [9.17.3](JOURNAL.md#phase-917-driving-manager) | **G**; selected complete module gate |
| autoware_duplicated_node_checker | Duplicate-node monitoring; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--duplicate-node-monitoring) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_generic_service_divider | Generic service division; library, component/command, plugins | [9.17.5](JOURNAL.md#phase-917-service-divider) | **G**; selected complete module gate |
| autoware_hazard_status_converter | Hazard-status conversion; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--hazard-status-conversion) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_mrm_comfortable_stop_operator | Comfortable-stop operator; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--comfortable-stop-operator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_mrm_emergency_stop_operator | Emergency-stop operator; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--emergency-stop-operator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_mrm_handler | MRM handler; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--mrm-handler) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_mrm_in_lane_stop_operator | In-lane stop operator; library, component/command | [9.17.5](JOURNAL.md#phase-917-in-lane-stop) | **G**; selected complete module gate |
| autoware_mrm_reset_manager | MRM reset orchestration; library, component/command | [9.17.5](JOURNAL.md#phase-917-reset-manager) | **G**; selected complete module gate |
| autoware_mrm_steering_hold_stop_operator | Steering-hold stop operator; library, component/command | [9.17.5](JOURNAL.md#phase-917-steering-hold-stop) | **G**; selected complete module gate |
| autoware_pipeline_latency_monitor | Pipeline latency monitoring; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--pipeline-latency-monitoring); [readiness](JOURNAL.md#phase-9202-latency-cycle) | **G**; total/debug offset-conversion output and normal stop after a complete publication cycle |
| autoware_processing_time_checker | Processing-time monitoring; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--processing-time-monitoring) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_redundancy_adapi_switcher | Redundancy ADAPI forwarding; library, component/command | [9.17.4](JOURNAL.md#phase-917-adapi-forwarding) | **G**; selected complete module gate |
| autoware_redundancy_switcher_interface | Redundancy-switcher interface; library, component/command | [9.17.4](JOURNAL.md#phase-917-redundancy-framework) | **G**; selected complete module gate |
| autoware_redundancy_switcher_interface_plugins | Redundancy-switcher adapters and protocol; library, component/command, plugins | [9.17.4](JOURNAL.md#phase-917-redundancy-adapters) | **G**; selected complete module gate |
| autoware_system_monitor | System monitoring; library, component/command | [9.17.6](JOURNAL.md#phase-917-system-monitor) | **G**; x86/NVML; privileged readers/other platforms unqualified |
| autoware_topic_relay_controller | Typed and serialized topic relay; library, component/command | [9.17.5](JOURNAL.md#phase-917-topic-relay) | **G**; selected complete module gate |
| autoware_topic_state_monitor | Topic-state monitor launch dependency; library, component/command | [7.3.3](JOURNAL.md#2026-11-22-phase-733--topic-state-monitor-launch-dependency) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), system-1 |
| autoware_velodyne_monitor | Velodyne HTTP monitoring; library, component/command | [9.17.6](JOURNAL.md#phase-917-velodyne-monitor) | **G**; loopback HTTP/diagnostics; hardware unqualified |

## Vehicle

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_accel_brake_map_calibrator | Accel/brake map calibrator and tools; library, native programs, Python tools | [9.12](JOURNAL.md#phase-912-calibrator); [9.20.2](JOURNAL.md#phase-9202-calibrator-commands) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), vehicle-1 |
| autoware_external_cmd_converter | External command conversion; library, component/command | [7.3.2](JOURNAL.md#2026-11-22-phase-732--external-command-conversion) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), vehicle-1 |
| autoware_raw_vehicle_cmd_converter | Raw vehicle command conversion; library, component/command, Python tools | [7.3.2](JOURNAL.md#2026-11-22-phase-732--raw-vehicle-command-conversion) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), vehicle-1 |
| autoware_steer_offset_estimator | Steering-offset estimator; library, component/command | [9.12](JOURNAL.md#2026-11-27--phase-912-steering-offset-estimator) | **G**: [GNU refresh](JOURNAL.md#phase-9202-gnu-module-refresh), vehicle-1 |

## Visualization

| Package | Public contract | Evidence | State and remaining qualification |
| --- | --- | --- | --- |
| autoware_bag_time_manager_rviz_plugin | RViz bag-time panel/plugin and indexed icons | [9.19](JOURNAL.md#phase-919-bag-panel) | **G**; factory +initialized public interaction; no original functional suite |
| autoware_traffic_light_rviz_plugin | Map-backed traffic-light RViz display/plugin | [9.19](JOURNAL.md#phase-919-traffic-display) | **G**; factory +initialized public interaction; no original functional suite |
| tier4_active_generator_rviz_plugin | Trajectory-generator selection RViz panel/plugin | [9.19](JOURNAL.md#phase-919-active-panel) | **G**; factory +initialized public interaction; no original functional suite |
| tier4_adapi_rviz_plugin | Four ADAPI route/mode/door RViz panels/tools | [7.3.4](JOURNAL.md#2026-11-22-phase-734--tier4_adapi_rviz_plugin-bazel-module); [9.19](JOURNAL.md#phase-919-rviz-gate) | **G**; factory lifecycle only; no original functional suite |
| tier4_camera_view_rviz_plugin | Bird-eye/third-person RViz controllers and tools | [9.19](JOURNAL.md#phase-919-camera-tools) | **G**; factory +initialized public interaction; no original functional suite |
| tier4_control_mode_rviz_plugin | RViz control-mode panel/plugin | [7.3.4](JOURNAL.md#2026-11-22-phase-734--tier4_control_mode_rviz_plugin-bazel-module); [9.19](JOURNAL.md#phase-919-rviz-gate) | **G**; factory lifecycle only; no original functional suite |
| tier4_manual_lane_change_rviz_plugin | Manual Left/Auto/Right lane-selection RViz panel/plugin | [9.19](JOURNAL.md#phase-919-manual-lane-panel) | **G**; factory +initialized public interaction; no original functional suite |
| tier4_perception_rviz_plugin | Feature-cloud object RViz display/plugin | [9.19](JOURNAL.md#phase-919-feature-display) | **G**; factory +initialized public interaction; no original functional suite |
| tier4_planning_factor_rviz_plugin | Planning-factor RViz display/plugin | [7.3.4](JOURNAL.md#2026-11-22-phase-734--tier4_planning_factor_rviz_plugin-bazel-module); [9.19](JOURNAL.md#phase-919-rviz-gate) | **G**; factory lifecycle only; no original functional suite |
| tier4_state_rviz_plugin | Two state/factor RViz panels and custom widgets | [7.3.4](JOURNAL.md#2026-11-22-phase-734--tier4_state_rviz_plugin-bazel-module); [9.19](JOURNAL.md#phase-919-rviz-gate) | **G**; factory lifecycle only; no original functional suite |
| tier4_traffic_light_rviz_plugin | Traffic-signal publishing RViz panel/plugin | [9.19](JOURNAL.md#phase-919-traffic-panel) | **G**; factory +initialized public interaction; no original functional suite |
| tier4_vehicle_rviz_plugin | Five vehicle-state RViz displays/plugins and resources | [7.3.4](JOURNAL.md#2026-11-22-phase-734--tier4_vehicle_rviz_plugin-bazel-module); [9.19](JOURNAL.md#phase-919-rviz-gate) | **G**; factory lifecycle only; no original functional suite |

## Active-suite review and unresolved tasks

No additional omitted **active original test surface** was confirmed beyond the blocked model/export task. Whole-module historical selections retain package-local original runners, including custom calibration registrations and the CPU preprocessor's Python launch suite; original drivers composed at the root remain in their owning companion selections. Header/helper-only follower-base and planning-validator-test-utils are exercised by complete actual consumer suites. Shape's complete CPU/original and default-GPU/root-peer selections now pass, including the learned protocol and both enabled geometric peers.

Concrete additions accepted in this audit are CUDA occupancy/fusion, utility/goal examples, the perception-utils index, three installed plotters, the roundabout GNU command regression and SIMPL's CPU helper profile. Diffusion's optional ORT and classifier's no-SDK/debug-GUI gates pass. The actual installed calibration-command mains and the in-lane bag-analysis/GNU startup fix also pass. Removing the minimum-rule planner's unused production test-helper dependency preserves clean plugin teardown. YOLOX's indexed node cold/warm and single-image save/default-window commands pass. Shape's public CPU and learned commands also pass, including the separate shared-template constructor-shutdown correction. BEVFormer is deferred; reopening it requires the real model/export prerequisite and complete module gate.

Comment-disabled CenterPoint/TransFusion legacy GPU drivers, blind-spot's obsolete utility registration, original disabled tracker/planner cases and system-monitor's inactive platform/old drivers are not active-suite omissions. Uninstalled loose scripts and alternative implementations are not automatically public build targets. The selected no-SDK SIMPL profile intentionally has no prediction node; CPU helper acceptance is distinct from GPU inference. No speculative scientific-Python bootstrap migrations are justified before an actual existing-gate failure.

Revisit this matrix when source contracts, selected dependencies/toolchain, public runtime packaging or supported profiles change. Follow the [module acceptance rule](../../AGENTS.md#working-rules) and [phase plan](PLAN.md#phase-9-broader-universe-coverage-in-progress); an unavailable required SDK/model/device leaves that task incomplete.

