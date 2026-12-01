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
/usr/lib/autoware-deployment/software.tar.gz  software with its ML models
/usr/lib/autoware-deployment/resources.tar.gz indexed _asset baseline
/usr/lib/autoware-deployment/profile.json     launch and required-provider contract
/usr/lib/autoware-deployment/start            example entrypoint
```

The deployer extracts these artifacts into an explicitly writable persistent
state directory, normally `/var/lib/autoware`:

```text
vehicle.json                       non-secret vehicle assignment
software/<software-archive-sha>/    shared software for all asset selections
resources/<resource-archive-sha>/
  baseline/                        deployed indexed asset snapshot
  baseline.json                    initial file digests and modes
  working/                         writable indexed assets, including calibration
deployments/<selection-sha>/
  deployment.json                  software/resource/profile/vehicle identities
  baseline -> ../../resources/<resource-archive-sha>/baseline
  working -> ../../resources/<resource-archive-sha>/working
active -> deployments/<selection-sha>
```

The selection identity binds the software archive digest, resource archive
digest, canonical launch profile and vehicle assignment. Two asset selections
reuse the exact software artifact. Their deployment identities differ.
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

A backend can supply an already-indexed resource prefix without supplying Bazel
rules. Each `_asset` package must contain its package marker, `package.xml` and
complete resources under `share/<package>/`. Executables, arbitrary top-level
files and symlinks are rejected. Package it outside its input directory:

```sh
deployer pack --prefix /staging/vehicle-assets --output /staging/resources.tar
```

Use the built deployer executable above, or its relocated packaged equivalent,
for the commands below. The example `core_profile.json` selects the original
headless core and requires `autoware_map_asset`. A profile's `asset_arguments`
can supply indexed files to supported launch arguments. The calibration fixture
demonstrates that mechanism; it does not add a new calibration argument to core.
There is no automatic merge of arbitrary YAML or partial software-package overlay.

```sh
deployer install --software /releases/software.tar.gz \
  --resources /staging/resources.tar --profile /releases/profile.json \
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
and launch profile in the product assembly. Keep the same software archive target.
The OCI image digest or OSTree commit changes, while the software archive digest
does not. Product assembly owns that choice; components do not reference it.

For deployment-time injection into the OCI product, bind-mount a complete
resource archive and optional profile read-only, then select them through
`AUTOWARE_RESOURCES_ARCHIVE` and `AUTOWARE_PROFILE`. Set the non-secret
`AUTOWARE_VEHICLE` assignment and mount persistent storage at
`AUTOWARE_STATE_DIR`. Pre-create that directory writable by UID/GID 1000.
The image root can remain read-only, with writable `/tmp` for ordinary runtime
temporary files. Resource edits occur in the persistent state directory,
not the read-only archive mount or the disposable container writable layer.

The OSTree artifact is an application repository, not a bootable OS image.
Check it out under a chosen release root, then invoke its shipped deployer with
the checked-out software/resource archives and an external persistent state
directory. It uses the same install/activate/run commands as native deployment.
Its sample `start` script assumes paths rooted at `/`; when executing an
application-only checkout without chroot, pass the checkout paths explicitly.
A host service manager owns stopping, starting and readiness checks.

Use software/state paths without whitespace for the real core profile, such as
the default `/var/lib/autoware`. Its existing vehicle xacro launch command splits
whitespace in resource paths. The deployer/probe checks support paths with spaces;
this does not qualify every original component launch command for those paths.

The `start` entrypoint initializes an empty state and restarts the same selection
without discarding edits. An image with a different selection refuses automatic
activation into existing state. Install it, checkpoint current edits, stop the
application and explicitly activate the new selection.

Archive hashes provide identity and corruption evidence, not authenticity or
authorization. A production deployer must authenticate artifacts, enforce
vehicle/profile compatibility and access control, manage state durability and
coordinate readiness/rollback. Device secrets do not belong in these archives
or checkpoints. This example has no secret provisioning or OTA transport.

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

The first gate checks actual ament lookup with two resource selections, unchanged
software/model content, writable calibration differences/checkpoints, dirty
activation refusal, rollback, vehicle binding and invalid inputs. The format
gate builds actual OCI blobs and an OSTree repository, verifies their matching
payloads, then runs both relocated deployers against the probe. It does not boot
a container or an OS. The core gate uses the unchanged complete headless core
behavior peer with a separately injected map. These checks do not establish
production calibration validity, power-loss durability or full vehicle acceptance.
