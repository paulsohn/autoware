# Diffusion Planner model inputs

Imported from https://huggingface.co/AutowareFoundation/diffusion_planner,
tag v5.0 (annotated tag bfd50193841f20b2131fd546feaf2f8456f0133e), immutable
commit 423efde67f5414734da43a7ad856c17ceb8b51aa. The model card declares
Apache-2.0. The current autoware_launch configuration selects this version;
its normalization JSON and the component require major version 5.

Keep this checkout flat at src/models/diffusion_planner, without a v5.0 directory.
It owns autoware_diffusion_planner_models, its :models/:ament_index targets,
package.xml and colcon/ament_cmake support. SHA256SUMS checks all four materialized
ONNX payloads plus normalization and deployment metadata. Preserve upstream
Git LFS attributes and publish LFS objects with the containing repository.

Upstream HF refs lack this build metadata. Colcon users need the augmented
repository, --symlink-install and a sourced environment. Resolve resources
through this package's share. Precision, batch size, inference backend and
writable engine-cache policy belong to consumers. Keep indexed inputs immutable.
