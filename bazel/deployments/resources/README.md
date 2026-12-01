# Unified injected resources and field-editable configuration

This parked PoC uses one software product and one unified injected-resource set.
ODD-bound and vehicle-bound resources are not managed separately. ML models
remain in the Bazel graph and software release. The deployer has no launch
profile, vehicle assignment or ROS/Bazel startup knowledge.
The implementation is parked on deployment-editable-config, on top of
deployment-resource-state. It does not change the bazel branch's products.

## Layout and contract

The OCI image and application-only OSTree contain executable directories:

~~~text
/opt/autoware/run                         single product entrypoint
/opt/autoware/...                         software, libraries and ML models
/opt/autoware-deployer/deployer...        example deployer and pinned Python
/usr/share/autoware/assets/baseline/      read-only unified injected resources
/usr/lib/autoware-deployment/start       generic example startup command
~~~

The product owns everything behind its run command: environment setup,
dependencies and process startup. It may use ROS launch, a native executable
or another mechanism. The deployer invokes run directly, forwards arguments,
and provides only these application-facing directories:

- AUTOWARE_RESOURCE_PREFIX: the writable working set.
- AUTOWARE_GENERATED_DIR: persistent generated outputs, such as bags and engines.

The deployed resource directory is the read-only baseline. The deployer makes
one working copy; it does not clone a second baseline into device state:

~~~text
STATE/
  working/                               one persistent dirty working set
  selection.json                         identities and installed path bindings
  generated/                             outputs, separate from injected inputs
~~~

There are two resource payload copies: the supplied baseline and one persistent
working set. Software and the baseline remain at their installed locations.
Selection metadata records identities and baseline paths, not another payload.
There are no per-baseline working directories or deployment activation catalogue.

Resource files are opaque to the deployer. The product owns any required ament
package names, configuration schema and missing-resource errors. The example
core consumes the indexed map plus complete autoware_core and
autoware_core_control resource packages, while the probe consumes map/calibration fixtures.
There is no per-ODD/per-vehicle selection or compatibility framework.

## Build and run

The core software target keeps its existing run entrypoint and runtime closure.
software_runtime removes only explicitly selected resource-package files and
aliases; resource_prefix packages those same complete own-package shares and
ament package markers. CORE_RESOURCE_PACKAGES in BUILD.bazel is the one product
selection used by both partitions. Resource packages may contain only their
own share tree and package marker; executable/library installations and model
packages are rejected. All code, libraries, transitive dependencies and model
packages remain software-owned. These are product/test declarations, not
Starlark rules for assigning a deployment to an ODD or individual vehicle.

Archives remain build intermediates or native transport. OCI/OSTree assembly
uses pkg_tar dependencies to install their contents as files, without nesting
software archives inside the image. Build the example variants sequentially:

~~~sh
bazel build --config=runtime --config=expensive \
  //bazel/deployments/resources:core_injected_oci
bazel build --config=runtime --config=expensive \
  //bazel/deployments/resources:core_injected_ostree
~~~

For native delivery, extract transport archives once into installed software
and baseline directories. Then use the shipped deployer:

~~~sh
deployer start --software /opt/autoware \
  --resources /releases/injected-resources --state /var/lib/autoware
~~~

The image startup command resolves software relative to its installed release
root. It also works from a relocated OSTree checkout. Set AUTOWARE_STATE_DIR
to persistent writable storage. AUTOWARE_RESOURCE_BASELINE can select an external
read-only unified resource directory instead of the example baseline. Pre-create
container state storage writable by UID/GID 1000. The image root can remain
read-only, with writable temporary storage as required by the application.

Only the first preparation initializes the working set from its baseline.
That baseline stays fixed for this state directory. Restarts, software updates
and calibration edits never replace it or reset the working set. An equivalent
baseline at a relocated path is accepted; a different resource snapshot is
rejected without changing state. Resource redeployment, migration/reset and
independent ODD/vehicle update policies are deferred.

To prepare installed software and its resource baseline, stop the application:

~~~sh
deployer prepare --software /opt/autoware \
  --resources /releases/injected-resources --state /var/lib/autoware
deployer run --state /var/lib/autoware
~~~

Prepare records software/reference locations while preserving every working
file and deletion. Start performs the same idempotent preparation before invoking
the product. Missing or unbound working state is rejected rather than silently
reseeded. The image/native release manager owns software availability and rollback;
restoring older working contents requires a reviewed checkpoint. There is no
baseline switching, activation catalogue or automatic resource migration command.

The real core's existing xacro command requires software paths without
whitespace. Use normal paths such as /opt/autoware. The generic deployer and
non-ROS probe do not impose that application-specific restriction.

## Working changes and generated outputs

Edit injected configuration in the working set, leaving its baseline read-only.
Stop resource writers before checkpointing or changing selections:

~~~sh
deployer status --state /var/lib/autoware
deployer checkpoint --state /var/lib/autoware \
  --output /var/lib/autoware/before-update.tar
~~~

Status reports added/deleted/changed files, permission changes, binary digests
and small UTF-8 patches against the deployed baseline. Checkpoint captures the
working set and changes.json. The baseline must remain available and match its
recorded identity. Checkpoints are selected snapshots, not continuous write
history. No baseline or working set is reset on an ordinary restart.

Generated artifacts go under AUTOWARE_GENERATED_DIR, never into injected inputs,
software or their resource checkpoints. The example ROS product routes its logs
there. Bag recording and engine-preparation commands must select output/cache
paths there through their normal interfaces. The product owns engine cache
identity and compatibility; creating this directory does not validate or
invalidate TensorRT engines automatically. See the engine compilation policy
in docs/bazel/DEVELOPING.md.

The storage probe writes synthetic bag/engine files to demonstrate separation
and persistence. These are not actual rosbag recordings or inference engines.

## Field-editable launch and parameters

The product assembly exports the complete autoware_core and
autoware_core_control resource packages into core_resources, together with the
map. Their launch/configuration sources stay in their original repositories.
The source packages and their ordinary Bazel/colcon installations are unchanged;
only this deployment product partitions their delivery. Do not move these
defaults into an asset module that depends on application sources.

The software-owned run script loads the top-level launch file from the working
prefix when injected; nested find-pkg-share lookups find the same working prefix
first. It still loads libraries and executables from software. Without injection,
the development launcher uses its original software-owned resource defaults.
The simulator launcher has no editable-launch export in this experiment.

Stop the application before editing these working files, leaving baseline and
software unchanged:

~~~text
/var/lib/autoware/working/share/autoware_core/launch/autoware_core.launch.xml
/var/lib/autoware/working/share/autoware_core_control/launch/autoware_core_control.launch.xml
/var/lib/autoware/working/share/autoware_core_control/config/simple_pure_pursuit.param.yaml
~~~

For example, change lookahead_gain from 1.0 to 1.25 in the controller YAML.
Restart through the same deployer run/start command. The controller consumes
the edited parameter; this is not a live parameter-reload mechanism. Change
the launch_api argument default from true to false in the top-level XML and
restart to omit the API group. Status/checkpoint reports both edits relative
to the original deployed files. The native core gate queries the real node's
lookahead_gain and observes API graph/service presence after these restarts.

The editable unit is a complete resource-only package, including its ament
marker. Do not overlay just a few files of a compiled package: ament chooses a
package prefix, not individual missing files, so such overlays can hide its
installed executables and other resources. Extending this slice requires an
explicit product export and consumer check; neither arbitrary writable software
nor a whole-install overlay is supported. A launch edit can select only existing
software dependencies. Adding a node, plugin or Python import outside the built
closure requires a new software release. Edited launch files change interpreted
behavior and must be reviewed as code, despite not being executable-mode files.

Effective deployment identity is the software identity, the fixed resource
baseline and the current working inventory/diff. A software update does not
silently refresh editable defaults. Use fresh state for this expanded baseline;
the previous map-only baseline cannot be replaced within already initialized
state. Baseline reconciliation and automatic merge/reset remain deferred.

## Verification and limits

Run the affected gates sequentially or with local_test_jobs=1:

~~~sh
bazel test --config=runtime --config=no-agnocast --config=expensive \
  --local_test_jobs=1 --test_output=errors \
  //bazel/tests/deployment_resources:deployer_test \
  //bazel/tests/deployment_resources:formats_test \
  //bazel/tests/deployment_resources:core_native_test \
  //bazel/tests/deployment_resources:reject_models_test \
  //bazel/tests/deployment_resources:reject_code_test \
  //bazel/tests/runtime_debug:launchers_test
~~~

The deployer suite checks direct execution, unified baseline/working differences,
working-set preservation across restarts/software updates, fixed-baseline
enforcement, checkpoints,
generated-output isolation, unsafe inputs and a non-ROS product
with no profile or vehicle metadata. The format gate checks actual OCI/OSTree
files, fsck/checkout and the relocated startup commands. The complete original
headless core peer validates the real entrypoint and separately supplied map.
The same gate then restarts the product after real parameter and launch edits,
checks their node/graph effects and proves they survive preparation, appear in
diff/checkpoint output and leave software/baseline identities unchanged.
Analysis tests reject model and executable packages as writable exports.
The launcher gate covers both core/simulator wrappers with and without injected
resources; it does not rerun the full GUI simulator.

State schema 3 does not automatically migrate or reset earlier prototype state.
Export needed edits with its previous tool before using fresh state. Artifact
authentication, fleet/vehicle assignment, separate ODD/vehicle management,
automatic calibration merge, engine lifecycle policy, state-schema migration
and OTA transport are outside this example. No container/OS boot, power-loss
durability, physical calibration validity or full modular driving acceptance is
claimed. Keep secrets outside ordinary resource artifacts and checkpoints.
