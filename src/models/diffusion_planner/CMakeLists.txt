cmake_minimum_required(VERSION 3.16)
project(autoware_diffusion_planner_models NONE)
find_package(ament_cmake REQUIRED)
install(FILES
  README.md
  deploy_metadata.yaml
  diffusion_planner.onnx
  diffusion_planner.param.json
  diffusion_planner_decoder.onnx
  diffusion_planner_encoder.onnx
  diffusion_planner_turn_indicator.onnx
  SHA256SUMS
  MODEL_PROVENANCE.md
  DESTINATION share/${PROJECT_NAME}
)
ament_package()
