cmake_minimum_required(VERSION 3.16)
project(autoware_tensorrt_vad_models NONE)
find_package(ament_cmake REQUIRED)
install(FILES
  README.md
  deploy_metadata.yaml
  vad-carla-tiny.param.json
  vad-carla-tiny_backbone.onnx
  vad-carla-tiny_head.onnx
  vad-carla-tiny_head_no_prev.onnx
  SHA256SUMS
  MODEL_PROVENANCE.md
  DESTINATION share/${PROJECT_NAME}
)
ament_package()
