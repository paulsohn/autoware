# Injectable deployment resources

This parked PoC separates deployment assets from an unchanged software artifact.
ML models remain declared Bazel inputs and stay in the software release.
Only explicitly selected `_asset` packages, such as maps and synthetic vehicle
calibration, enter the deployment resource prefix. Source-owned configuration
and libraries remain software-owned. No production provisioning backend or
automatic vehicle calibration is implemented.

## Artifact and state layout

Both OCI and application-only OSTree carry the same payload:

```text
/opt/autoware-deployer/deployer[.runfiles/]    pinned deployer/Python runtime
/opt/autoware/                               executable software with ML models
/usr/share/autoware/assets/baseline/          immutable indexed _asset baseline
/usr/lib/autoware-deployment/profile.json     launch and required-provider contract
/usr/lib/autoware-deployment/start            example entrypoint
```

Software executes directly from its installed tree. The deployer copies only
asset baselines and working resources into writable persistent state, normally
`/var/lib/autoware`. It never installs software into that state directory:

```text
vehicle.json                       non-secret vehicle assignment
resources/<resource-content-sha>/
  baseline/                        deployed indexed asset snapshot
  working/                         writable indexed assets, including calibration
deployments/<selection-sha>/
  deployment.json                  identities and installed software path binding
  baseline -> ../../resources/<resource-content-sha>/baseline
  working -> ../../resources/<resource-content-sha>/working
active -> deployments/<selection-sha>
```

The selection identity binds software/resource content digests, the canonical
launch profile and vehicle assignment. Content identities cover relative paths,
file bytes, internal software links and executable roles. Normalize ordinary
read/write permission differences so read-only trees and OSTree's canonical
permissions retain the same identity. Asset working-state differences still
record actual permission changes. Installed absolute paths are bindings rather
than identity inputs. Two asset selections reuse the same software tree while
their deployment identities differ. No archives are nested inside either image.
The model ownership fixture contains bytes labelled as a model resource to
verify packaging and lookup; it does not perform model inference.

`software_runtime` uses the ament provider's file mapping to exclude each
explicit asset package's payload, marker and canonical runfiles paths.
`asset_prefix` exposes those same complete packages to standard `pkg_tar`.
It rejects model packages and non-resource install paths. The source target
and its analysis dependencies remain intact; this partitions release outputs,
not the component dependency declarations. It does not move models outside
the build graph or scan filenames to guess which resources are deployable.

## Prepare and activate a deployment

Build the example deployer with its bundled interpreter:

```sh
bazel build --config=runtime //bazel/deployments/resources:deployer
```

A backend can supply an already-indexed resource directory without supplying Bazel
rules. Each `_asset` package must contain its package marker, `package.xml` and
complete resources under `share/<package>/`. Executables, arbitrary top-level
files and symlinks are rejected. For optional native transport, package it outside
its input directory, then extract it before invoking the deployer:

```sh
deployer pack --prefix /staging/vehicle-assets --output /staging/resources.tar
mkdir /releases/vehicle-assets
tar -xf /staging/resources.tar -C /releases/vehicle-assets
```

Use the built deployer executable above, or its relocated packaged equivalent,
for the commands below. The example `core_profile.json` selects the original
headless core and requires `autoware_map_asset`. A profile's `asset_arguments`
can supply indexed files to supported launch arguments. The calibration fixture
demonstrates that mechanism; it does not add a new calibration argument to core.
There is no automatic merge of arbitrary YAML or partial software-package overlay.

```sh
deployer install --software /opt/autoware \
  --resources /releases/vehicle-assets --profile /releases/profile.json \
  --vehicle vehicle-17 --state /var/lib/autoware
# Save the printed deployment SHA as DEPLOYMENT_ID.
deployer activate --state /var/lib/autoware --deployment "$DEPLOYMENT_ID"
deployer run --state /var/lib/autoware
```

Stop the affected application and resource writers before activation or resource
maintenance. Activation changes one selection pointer; it does not update running
nodes. The launcher sources the selected software setup, then places the
working resource prefix before the software prefix in `AMENT_PREFIX_PATH`.
`SOFTWARE_PREFIX`, the launch file, executable and `LD_LIBRARY_PATH` remain
software-owned. Missing required asset packages fail instead of falling back
to sample resources. Software contents are checked before execution.

## Edit calibration and inspect its difference

A calibration tool writes to the indexed working share, not the image layer,
OSTree checkout, baseline or engine cache. Keep this state on persistent storage.
Use the same filesystem permissions or a dedicated service identity for the
application and authorized resource writers.

```sh
# Example for a deployment containing a vehicle calibration asset package.
readlink -f /var/lib/autoware/active
deployer status --state /var/lib/autoware
deployer checkpoint --state /var/lib/autoware \
  --output /var/lib/autoware/calibration-before-update.tar
```

`status` reports added, modified and deleted files against that selection's
deployed baseline. It includes file digests, permission changes and text patches
for small UTF-8 files. Binary and large-file changes retain digest evidence.
`checkpoint` saves the entire effective working prefix with `changes.json`,
including baseline identities and deletions. It checks for concurrent changes
while copying. Stop writers before checkpointing; the PoC does not coordinate
arbitrary external calibration processes or record every intermediate edit.
Store successive checkpoints if edit history is required.

Repeated installation/start of the same selection preserves its working copy.
A software-only update with the same resource baseline reuses that working copy,
so it preserves calibration. A new resource baseline starts a separate working
copy. Activation refuses to leave a
dirty active selection unless `--preserve-dirty` is explicit. That option keeps
the old working copy; it does not apply old calibration to the new baseline.
Rollback selects the earlier working copy with its edits intact. Reviewing and
reapplying compatible calibration changes is a deployer/operator task.
There is no automatic cross-version merge or factory reset.

## Inject into OCI or OSTree

Build the affected core artifact with the costly-target opt-in:

```sh
bazel build --config=runtime --config=expensive \
  //bazel/deployments/resources:core_injected_oci
bazel build --config=runtime --config=expensive \
  //bazel/deployments/resources:core_injected_ostree
```

For build-time injection, select another declared `asset_prefix`/resource archive
and launch profile in the product assembly. Feed software and resource archives
through `pkg_tar(deps=...)` to install their contents in the payload. Do not put
the archive files themselves in `files`. These archives are build intermediates,
as in the ordinary bazel branch. Keep the same software target: the image digest
or OSTree commit changes, while the software content identity does not. Product
assembly owns that choice; components do not reference it.

For deployment-time injection into the OCI product, bind-mount a complete
indexed resource directory and optional profile read-only, then select them through
`AUTOWARE_RESOURCE_PREFIX` and `AUTOWARE_PROFILE`. Set the non-secret
`AUTOWARE_VEHICLE` assignment and mount persistent storage at
`AUTOWARE_STATE_DIR`. Pre-create that directory writable by UID/GID 1000.
The image root can remain read-only, with writable `/tmp` for ordinary runtime
temporary files. Resource edits occur in the persistent state directory,
not the immutable input prefix or disposable container writable layer. The
software tree stays inside the immutable image and is never copied into state.

The OSTree artifact is an application repository, not a bootable OS image.
Check it out under a chosen release root and invoke its shipped `start` script
with `AUTOWARE_STATE_DIR` pointing to external persistent state and
`AUTOWARE_VEHICLE` set. The script resolves software/deployer/default-asset paths
relative to its installed location, so it works in an image or relocated checkout.
The same install/activate/run commands also accept installed directory prefixes.
A host service manager owns stopping, starting and readiness checks.

Software rollback must restore the matching OCI image or OSTree/software tree
before selecting its compatible saved asset state. The deployer retains asset
working copies, not previous executable trees. Do not delete an installed
software prefix still needed by a native application deployment.

Use software/state paths without whitespace for the real core profile, such as
the default `/var/lib/autoware`. Its existing vehicle xacro launch command splits
whitespace in resource paths. The deployer/probe checks support paths with spaces;
this does not qualify every original component launch command for those paths.

The `start` entrypoint initializes an empty state and restarts the same selection
without discarding edits. An image with a different selection refuses automatic
activation into existing state. Install it, checkpoint current edits, stop the
application and explicitly activate the new selection.

Content hashes provide identity and corruption evidence, not authenticity or
authorization. A production deployer must authenticate artifacts, enforce
vehicle/profile compatibility and access control, manage state durability and
coordinate readiness/rollback. Device secrets do not belong in resource artifacts
or checkpoints. This example has no secret provisioning or OTA transport.
The direct-tree state format is schema 2. The initial archive-installer schema 1
is not migrated or reset automatically; preserve/export its asset edits before
adopting a new state directory. No production state migration is implemented.

## Verify the experiment

Run these gates sequentially:

```sh
bazel test --config=runtime --config=no-agnocast \
  //bazel/tests/deployment_resources:deployer_test --test_output=errors
bazel test --config=runtime --config=no-agnocast \
  //bazel/tests/deployment_resources:formats_test --test_output=errors
bazel test --config=runtime --config=no-agnocast --config=expensive \
  //bazel/tests/deployment_resources:core_native_test --test_output=errors
```

The first gate checks actual ament lookup with two resource selections, direct
execution/read-only software, relocation-stable identity, retained model content,
writable calibration differences/checkpoints, dirty
activation refusal, rollback, vehicle binding and invalid inputs. The format
gate builds actual OCI blobs and an OSTree repository, verifies their matching
unpacked payloads, verifies that no software/resource archives are embedded,
then runs both relocated entrypoints against the probe. Software must execute
from the installed artifact tree without a state-directory software copy. It does not boot
a container or an OS. The core gate uses the unchanged complete headless core
behavior peer with a separately injected map. These checks do not establish
production calibration validity, power-loss durability or full vehicle acceptance.
