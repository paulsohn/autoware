cmake_minimum_required(VERSION 3.16)
project(autoware_simpl_prediction_models NONE)
find_package(ament_cmake REQUIRED)
install(FILES
  README.md
  simpl.onnx
  deploy_metadata.yaml
  SHA256SUMS
  MODEL_PROVENANCE.md
  DESTINATION share/${PROJECT_NAME}
)
ament_package()
