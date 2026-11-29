# SIMPL model inputs

Imported from https://huggingface.co/AutowareFoundation/simpl_prediction,
tag v0.1, immutable commit e6218be55cdf82c0bb59b3672bb7e948ef12e549.
The model card declares Apache-2.0. SHA256SUMS records the materialized ONNX
payload and deployment metadata; the ONNX hash/size match the immutable HF blobs
API. Preserve the original Git LFS attributes and publish LFS objects with the
containing repository.

This repository owns autoware_simpl_prediction_models, its :models/:ament_index
targets, package.xml and minimal colcon/ament_cmake support. Colcon users need
this augmented checkout, --symlink-install and a sourced environment; upstream
HF refs do not contain package metadata. Resolve inputs through this package's
share. Keep precision/profile and writable engine-cache selection with consumers.

The current development fixture selects v0.1: 50 agents, eight history steps,
300 polylines with ten points, six modes and 80 future steps. Those export-time
shapes agree with the original component defaults. This provider does not
qualify model accuracy or native GPU execution. Production model binding and
software/resource separation are deferred to Phase 9.21; owning Bazel metadata
here does not require Bazel on a deployment host.
