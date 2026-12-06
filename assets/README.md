# Deployment-selectable assets

This is a PoC convention and a deployment design sketch. The map integration
under [map/](map/README.md) stays git-tracked as its own Bazel module. It owns
the resource index, archive pin and BUILD overlay; the root selects it with
`bazel_dep` and `local_path_override`. Its provenance identifies the existing
checksum-pinned archive. Map payloads are fetched by Bazel;
this move does not vendor them into Git. No deployer backend or injection
mechanism is implemented here.

A validated local deployer example is parked on `deployment-resource-state` at
`bfd04416e`, with its [implementation guide](https://github.com/paulsohn/autoware/blob/bfd04416e35a69548799ea1437ebf643190f9a1a/bazel/deployments/resources/README.md).
It demonstrates OCI/application-only OSTree injection, writable indexed assets,
baseline differences and checkpoints. Its implementation is not merged here.
Software executes directly from the installed OCI/OSTree tree; only assets
are copied into writable device state. Archives remain build/transport inputs,
not nested software packages extracted during application startup.
The example has one fixed read-only injected baseline, one persistent dirty
working set and separate generated outputs. It has no deployer launch profile,
vehicle assignment or baseline-switching lifecycle. Maps are ODD-bound and
calibration is vehicle-bound, but independent management is deferred. The
broader sketches below describe future deployer responsibilities, not build
graph configuration or implemented PoC requirements.

Arrows below mean "supplies inputs to":

```text
BCR/RCR modules + third_party/ -> src/ -> bazel/
assets/ -> src/
assets/ --------------------------------> bazel/
```

`assets/` owns deployment-selectable resource inputs and metadata. `bazel/`
composes software and selected resources, runs integration checks and assembles
deployable artifacts. Generic registry/third-party build rules can serve both.
Keep source-owned defaults, meshes and original fixtures with their components;
existing model repositories retain their `src/models/` ownership. Asset
providers must not depend on application implementations or product targets.
Name asset modules/resource packages with the `_asset` suffix; the current map
provider is `autoware_map_asset`. Components under `src/` may consume its public
module targets and ament index, declaring that dependency in their own module
and package metadata. Use logical names, not metarepository `//assets/` paths.
The root selects the concrete repository/revision; `bazel/` remains the primary
product/validation/packaging consumer.

## Public resource permissions

Bazel asset providers declare readable, non-executable modes for their public
data files at acquisition/export. Archive-created permissions may depend on the
producer's umask; owner-readable files can become inaccessible when packaging
assigns root ownership and the deployed process uses another uid. Packaging
should preserve the provider's intended modes. Validate access as the actual
runtime identity, including inside read-only images. See the
[replay-map provider](replay_map/README.md) and its
[permission experiment](../docs/bazel/JOURNAL.md#phase-9222-replay-map-permissions).

## Proposed selection and packaging

- Development products select declared sample resources, so a fresh checkout
  needs no personal provisioning. Tests use the same indexed layout as releases.
  A developer's optional local resource selection belongs in ignored
  `user.bazelrc`, with actual files exposed as declared Bazel inputs.
- A deployer selects immutable software, model/domain assets and vehicle
  configuration. It can stage published indexed artifacts without running Bazel.
  An optional Bazel assembly target can combine those declared artifacts;
  runtime-only data enters its validation/packaging graph, not compilation.
  Changing a map/model should reuse unchanged compiled software. Preprocessing
  performed by a Bazel action must declare its inputs.
- For backend-supplied data, prefer the selected snapshot plus a manifest of
  version/digest, layout and compatibility metadata. Keep stable Bazel adapters
  here, rather than requiring each deployment to supply build rules. Repositories
  that own useful Bazel targets can instead expose their pinned public targets.
- Bazel can emit independently published resource packages or a combined
  archive/image with selected resources and their indexes. Reuse provider
  packaging mappings; the deployer selects complete artifacts rather than
  maintaining a separate list of individual files to copy.
- Separate asset updates could later use Bazel-built resource packages with the
  same indexed layout and compatibility contract. Bytes supplied after a software
  build are runtime inputs; they are not retroactive dependencies of that build.

## Proposed software and deployment identities

This independent-selection design is deferred; the current example treats
injected resources as one opaque set with a fixed baseline.

Select the software, domain assets, vehicle configuration and launch profile by
separate immutable identities. A deployment manifest binds those identities to
its platform requirements and credential-binding references:

```text
software release S: binaries, libraries and software-owned resources
assembly D_alpha:   S + domain assets A_alpha + vehicle config V_alpha + profile C_alpha
assembly D_beta:    S + domain assets A_beta  + vehicle config V_beta  + profile C_beta
```

D_alpha and D_beta have different identities. Both reuse the exact software
artifact S, verified by digest. Promote the tested software artifact instead of
recompiling it for each deployment. An optional Bazel assembly target consumes
that artifact and declared asset snapshots; the deployer can also stage published
artifacts without Bazel. Runtime-only assets enter validation/packaging when
assembled with Bazel, rather than software compilation. If an input genuinely affects generated code
or compilation, it also affects S and must not be presented as an asset-only
change. Cache reuse does not by itself prove byte-identical independent rebuilds.

Current demo bundles combine software, sample assets and package configuration
in one runfiles tree. Initially S can retain those defaults while a deployment
selects other resource providers. This still requires the launcher changes below.
Separating software and default-asset outputs is a later packaging option. That
separation must preserve runtime dependencies
and package indexes; deleting files from an existing bundle is insufficient.

Non-secret vehicle identifiers and calibration snapshots can be declared assembly
inputs or immutable references in the manifest. Keep their storage and revision
policy vehicle-owned. The manifest records the selected revisions and actual
credential bindings without containing private key or secret values. Writable
logs and derived engine caches remain outside immutable release artifacts.

ML models remain in the Bazel graph and software release, preserving their
repository-owned packaging/index targets. Separate only deployment-selectable
`_asset` packages and configuration. The parked experiment preserves a deployed
baseline and persistent writable working assets, reports changes against that
baseline and captures explicit checkpoints. Software-only updates reuse edits
against the same fixed baseline. Different baselines for existing state are
rejected; resource redeployment/migration is deferred. External model injection remains a
separate possible future task, not part of this asset-state implementation.

## Proposed indexed switching mechanism

This is a future interface, not an implemented command or manifest schema.

1. Select an existing software artifact plus the domain/vehicle asset snapshots
   and supported launch profile. Bind those identities in the deployment
   manifest. An optional Bazel assembly consumes them as declared inputs;
   staging already-published indexed packages does not require Bazel.
2. Stage software and asset baselines read-only at versioned locations. Seed
   persistent writable asset prefixes from those baselines and track their
   differences. Each asset repository keeps its own package index. A replacement supplies the
   complete indexed resource package under its logical name, such as
   autoware_map_asset; it does not overlay arbitrary individual files.
3. Resolve the manifest once at startup and keep its versioned paths fixed for
   the whole process tree. Use one SOFTWARE_PREFIX for software launch files
   and libraries, independently of the ordered resource search prefixes:

   ```sh
   export AMENT_PREFIX_PATH="$VEHICLE_WORKING_PREFIX:$DOMAIN_WORKING_PREFIX:$SOFTWARE_PREFIX"
   export LD_LIBRARY_PATH="$SOFTWARE_PREFIX/lib"
   ```

   The deployment autoware_map_asset marker takes precedence over the default
   marker. Existing find-pkg-share lookups resolve the selected map without
   map_path injection. Asset prefixes supply resources; application executable,
   plugin and library selection remains software-owned.
4. Supply configuration through supported launch arguments or explicitly
   selected parameter files. Assemble an effective product configuration and
   validate it against that interface. Arbitrary YAML merges are not automatic;
   do not shadow a source package such as autoware_launch with a partial directory
   containing only parameters, hiding its launch files and other resources.
5. Check digests, vehicle assignment, platform/profile compatibility and actual
   indexed lookup results before starting the application. Required deployment
   providers must resolve to the selected snapshots; missing providers must fail
   rather than silently use sample assets. Provision secrets through their
   runtime bindings. Prepare engines from injected ONNX inputs as described below.
6. Stop the affected application, activate the staged manifest as one selection,
   restart and check readiness. A pointer change does not hot-reload running
   nodes. Retain previous compatible releases for recovery, while preserving
   vehicle records and checking their current compatibility before rollback.

The assembled directory/archive changes identity when assets or configuration
change; its software component keeps identity S. An OCI assembly likewise gains
a new image digest if assets are embedded. Keeping the whole image digest fixed
requires staging the selected resources externally and recording their bindings.
Neither approach permits hidden, unrecorded mutation of active asset contents.

## Current launcher gaps and proposed validation

The registry's launch runner respects an explicit AMENT_PREFIX_PATH and ament
resource lookup searches prefixes in order. Our current root
[setup template](../bazel/runtime/setup.bash.in) instead forces one prefix.
Both [run](../bazel/runtime/run) and
[run_simulator.sh.in](../bazel/runtime/run_simulator.sh.in) then use that variable
as a single launch-file directory. The parked branch adds optional resource/output
directory inputs to the software-owned entrypoint while preserving its own
launch-file prefix. The deployer should invoke that complete command, without
interpreting setup, runfiles or a launch-profile schema. These launcher changes
are not yet merged here. Fixed demo design arguments remain product-owned.

A future implementation should validate these behaviors before claiming support:

- Switch two complete map providers with the same software digest and verify
  actual package-share resolution and required resource contents.
- Reject missing providers and incompatible profiles before launch, while keeping
  the default development product runnable without personal provisioning.
- Verify explicit vehicle/configuration selections in both launchers, including
  nested children, without inheriting arbitrary caller ROS/library environments.
- Exercise injected models with identical IO shapes but different contents, so
  selecting a new model cannot silently reuse an engine from another model.
- Exercise activation/restart/recovery while preserving vehicle-owned records
  and recording the effective software/resource/credential selection.

## Injected model and engine preparation

This is a possible future alternative. The parked asset-state implementation
keeps ML models in Bazel and the software release.

An ONNX model supplied with a deployment is an asset input; it does not become
an input of an earlier engine-producing software build. For this proposed
injection profile, generate the engine from the selected ONNX and external
weights at runtime/on-device preparation, using the selected SDK/GPU/product
settings. Do not reuse an engine packaged for the default model or send the
injected model through a prepared-only path before preparation has succeeded.
A future fixed-model Bazel engine action would be a different product profile.

Runtime preparation can happen in a separate process before application
activation. It does not require enabling engine building in every inference
node. The existing YOLOX preparation tool and prepared-only inference contract
remain applicable; other consumers retain their qualified generation APIs.
Caches must be writable and separate from indexed/read-only model inputs, and
keyed to the selected model and preparation profile. See the authoritative
[engine compilation policy](../docs/bazel/development/gpu-models.md#engine-compilation-policy)
for input identity and current loader limitations. The selected model must
still match the consumer's IO/preprocessing and supported SDK/precision contract.
Model repository ownership
under src/models/ and per-repository indexes remain unchanged.

## Proposed deployer responsibility

Select and record the exact software/resource/configuration combination; request
assembly from the build backend; verify and stage the resulting artifacts; check
vehicle assignment and compatibility; then coordinate engine preparation,
activation, readiness and recovery. Product launchers would establish declared
resource prefixes and resolve package shares without workspace or HOME lookups.

Maps and domain parameters can be versioned resources. Vehicle identity and
calibration require vehicle-bound revision and persistence policies. Keep device
private keys and hardware-backed credentials in protected runtime provisioning;
only contracts or synthetic fixtures belong in ordinary build inputs. Software
rollback must preserve vehicle records and apply explicit configuration/state
compatibility policy.

This sketch does not add backend services, production asset profiles, credential
handling, deployment tooling or an OTA implementation. Revisit it after Universe
coverage, within the existing
[deployment requirements](../docs/bazel/PLAN.md#runtime-packaging-and-deployment-requirements).
