# VAD model inputs

Imported from https://huggingface.co/AutowareFoundation/tensorrt_vad,
tag v0.1, immutable commit 1539e852f94d7a9afdc32b90cf65149fd0b429aa.
The model card declares Apache-2.0. Preserve its Git LFS attributes, original
model/metadata bytes and publish materialized LFS objects with this repository.
SHA256SUMS covers all three ONNX payloads, parameter JSON and deployment metadata.
ONNX size/hash must agree with the immutable Hugging Face blobs API.

This checkout lives at src/models/vad without a version directory. The pinned
revision and metadata select v0.1; future revision changes keep this local path
stable. It owns autoware_tensorrt_vad_models, its :models/:ament_index targets,
package.xml and minimal colcon/ament_cmake support. The package share points
directly to these model files: consumers must not append a version directory.
Upstream HF refs lack the build metadata; colcon users need this augmented
checkout, --symlink-install and a sourced environment.

The export describes six cameras, RGB normalization, 640x384 inputs, a 106x200
BEV with 256 features, three decoder layers, 300 object queries, 100 map queries
and six commands/six future steps. Its backbone, first-frame head and temporal
head are one coherent model revision. This data provider does not qualify native
inference, accuracy or real-vehicle behavior. Consumer/product configuration
owns precision, writable engine caches and execution policy. Production resource
binding and software/model separation remain deferred to Phase 9.21.
