# Autoware + Bazel integration experiment

This branch is a personal experiment that integrates Autoware with Bazel on top
of the ROS Central Registry (RCR). It does not track the upstream Autoware build
system and must not change `main`.

Before working, read `docs/bazel/PLAN.md`, then the latest entries in
`docs/bazel/JOURNAL.md`. Use `docs/bazel/DEVELOPING.md` and its topic references
only for steady-state development of targets that already have Bazel support.
Adoption sequencing, experiments, and milestones belong in PLAN.md and JOURNAL.md.

## Documentation conventions

- Keep `docs/bazel/DEVELOPING.md` a short entry point: daily commands,
  configuration choices, ownership, verification and links. Put detailed
  steady-state procedures and package-specific notes in topic references under
  `docs/bazel/development/`; extend an existing topic before creating another.
- Give each procedure one authoritative home. Link to it from the entry point
  and other documents instead of repeating command catalogs or policies. When
  moving a section, update incoming links, relative links and navigation.
- Keep adoption sequencing, decisions and experiment evidence in PLAN/JOURNAL.
  Do not grow the developer guide with a new section for every integration task.

## Repository layout

- `src/` contains source snapshots imported as squashed git subtrees. Edit these
  files in place. Do not run `vcs import` or `vcs pull` into `src/`.
- Import model repositories as squashed git subtrees under `src/models/`,
  preserving model-family/purpose subpaths where practical, but omitting
  version-only directories from the local checkout path. Select versions through
  pinned revisions and repository metadata instead. Each model repository owns
  one Bazel module, one ament package
  index and its model/metadata targets; keep MODULE.bazel, BUILD.bazel,
  package.xml and minimal colcon/ament_cmake build support inside that boundary.
  Do not replace these indexes with a metarepository-owned aggregate package.
  For diffusion_planner, import only the current autoware_launch-selected
  revision into `src/models/diffusion_planner`, with no version subdirectory.
  Record immutable upstream provenance and validate LFS/Xet materialization.
- Update every affected autoware_launch model-path parameter together with its
  provider. Resolve model paths exclusively through each repository's indexed
  resources; remove the common model `data_path` argument and its propagation.
  Do not retain HOME/external-directory fallbacks or inject absolute workspace
  paths. Colcon users must obtain and build the required model packages and
  source the resulting environment; Ansible downloads into HOME alone no longer
  satisfy launcher dependencies. Validate per-repository lookup, dependency
  declarations and colcon --symlink-install behavior, including flat diffusion.
- `repositories/`, `docker/`, and `ansible/` are reference implementations for
  the existing build and deployment. Do not extend them for Bazel integration.
- With arrows meaning "supplies inputs to", keep dependency direction
  `(BCR/RCR modules + third_party/)` -> `src/` -> `bazel/`, plus
  `assets/` -> `src/` and `bazel/`. Deployment-selectable resource providers and metadata
  belong under `assets/`; source-owned resources remain with their components.
  Keep the current `assets/map/` integration git-tracked as its own module,
  owning acquisition and its resource index; root selects its local override.
  Name asset modules and their resource packages with the `_asset` suffix.
  Components may depend on public asset-module targets and indexed resources,
  using logical module names rather than metarepository paths; root selects
  the concrete asset repository/revision. External asset injection and deployer
  responsibilities remain a sketch in `assets/README.md`;
  do not introduce a backend or provisioning framework without a concrete task.
  Keep ML models in the Bazel graph and software release. Deployment separation
  applies to selected `_asset` packages and deployment configuration. Preserve
  a deployed asset baseline and persistent writable state with inspectable
  differences; do not reset calibration on ordinary application restart.
  Assemble executable software trees directly into OCI/OSTree artifacts.
  Archives are build/transport intermediates, not runtime software installers.
  Keep the example deployer to one software-owned run entrypoint, one fixed
  read-only unified resource baseline, one persistent working set and separate
  generated outputs. Initialize the working set only once. Defer resource
  redeployment and independent ODD/vehicle management; those are not graph inputs.
  `bazel/` owns product composition, standalone integration tests and interface
  collections; it may also consume third-party providers directly. `src/`
  components own their build definitions. Reusable SDK/dependency definitions,
  generic dependency helpers and dependency patches live under `third_party/`
  and must not depend on Autoware components or product labels.
  Asset providers likewise must not depend on application implementations or
  product targets; generic registry/third-party rules may support them.
  The root owns version selection from `third_party/`, registry releases and
  local overrides; architecture/product settings also remain root-owned.
  Keep model/compiler APIs parameterized and concrete engine preparation policy
  product-owned; see [engine compilation policy](docs/bazel/development/gpu-models.md#engine-compilation-policy).
  Directory placement alone does not require a new facade Bazel module.
  Keep standalone module checkout roots out of main-repository recursive
  discovery through `.bazelignore`; consume their logical module targets.
  See [recursive discovery and IDE targets](docs/bazel/development/build-rules.md#recursive-discovery-and-ide-targets).
- Keep runnable product composition and launchers under `bazel/runtime/`;
  native bundles, OCI/OSTree assembly and service definitions belong under
  `bazel/deployments/`. Keep verification companions under `bazel/tests/`.
  `images/` contains only `dev.Dockerfile`, the optional Bazel builder bootstrap
  environment; use a source mount and persistent cache rather than maintaining
  a prebuilt workspace/cache image. Keep integration documentation under
  `docs/bazel/`. See [directory conventions](docs/bazel/development/build-rules.md#source-and-package-layout).
- Keep interface collection and product-level plugin assembly under `bazel/`.
  Defer a separate `autoware_bazel` source repository until a concrete
  cross-repository need requires it. Keep component-specific build support with
  its component; components must not depend on metarepository paths or labels.
  The metarepository selects source overrides and composes interface sets
  usable by bridges, loggers, or other consumers.
- Keep existing source packages unchanged except for Bazel definitions/build
  support. Modify existing implementation or original tests only when a
  demonstrated issue blocks Bazel integration/testing (including ROS/toolchain
  compatibility) or the implementation is genuinely incorrect; document and
  validate the fix separately.
- Put newly added Autoware-specific integration tests, adapters and fixtures
  under `bazel/` (normally `bazel/tests/<package>/`), not inside original source packages.
  Keep original upstream tests in place and expose them through package-local
  Bazel rules. Compose added tests at the root without component-to-root labels.
  Tests for local dependency patches or rules may stay with their owner. For contract
  tests of registry rules used as published, follow the [test placement convention](docs/bazel/development/build-rules.md#source-and-package-layout).
  Generic dependency test/runtime helpers belong with their third-party owner.
  Expose reusable fixtures through public testonly targets; do not hardcode
  metarepository consumer paths in the reusable layer's visibility declarations.
- BUILD declarations define supported interfaces; registering interfaces and
  their dependencies is the developer's responsibility. Undeclared interface
  sources remain outside the Bazel graph. Validate generated targets and
  consumers rather than enforcing source-directory completeness.

## Working rules

- Work directly on branch `bazel` and push validated commits to remote
  `paulsohn`.
- Prepare related packages together and share build/test invocations using their
  existing targets. This is a working method, not a reason to add aggregate
  targets or change package boundaries. Keep complete acceptance evidence and
  separate commits per module/package.
- Commit each validated module/package boundary separately, including its
  relevant journal and documentation updates. A phase may contain several
  commits; do not accumulate independent integrations into one phase commit.
- Use signed-off Conventional Commits. Keep source compatibility fixes in
  separate `fix(src/<repository>): ...` commits from Bazel build definitions.
- Preface every Bazel dependency patch file with its affected module/version,
  observed failure, rationale and scope, verification, and upstream status or
  reference before the diff. Keep verification claims current.
- Prefer source snapshots under `src/` whenever a required dependency is present
  locally. Missing Bazel definitions are integration work: add package-local
  MODULE/BUILD declarations transitively for required local dependencies,
  including message packages, and select them with root local_path_override.
  Omit the version in each locally overridden root bazel_dep. Place each direct
  dependency's module override immediately after its bazel_dep. Keep
  transitive-only overrides in a separate labeled block. See
  [dependency declarations](docs/bazel/development/build-rules.md#dependency-declarations).
  Group root inputs as BCR/RCR/Conda, third_party, core, universe, launcher,
  then bazel. Keep asset/model/sensor providers before source consumers and
  root product includes last, following the linked declaration convention.
  Keep SDK release selection root-owned and architecture-specific artifact
  resolution inside dependency providers; components consume public logical
  SDK labels rather than architecture-specific artifact repositories.
  Select target SDKs/archives from explicit target platforms, independently of
  execution tools; follow the [cross-platform convention](docs/bazel/development/build-rules.md#target-and-execution-platforms).
  CPU profiles must not force the worker CPU; keep native tool execution and
  emulator selection independent of the application architecture.
  Prefer maintained dependency rules over local emulator/wrapper implementations;
  keep ordinary compiled targets and compose explicit cross-execution tests above them.
  Do not substitute an older registry source because it already has Bazel
  support. Use registry sources for dependencies absent locally; use a registry
  counterpart for a local package only when the user explicitly requests a
  source-selection comparison. Validate the affected local dependency closure.
- For CMake-only dependency shims or metapackages, experiment with direct
  Bazel toolchain/library providers before adding an otherwise empty module.
  Omit the shim only after inspecting its exported effects and validating the
  complete affected consumer suites; preserve required flags, definitions and
  runtime resources in the owning Bazel targets. Journal the evidence. This
  does not permit replacing locally available implementation or interface code.
- Introduce only what the current experiment requires. Investigate a dependency
  or patch when a current target exposes the need; do not pre-apply anticipated
  fixes.
- Keep build metadata and action declarations in Starlark; use declared tools
  for content processing and runtime behavior. Prefer standard and maintained
  test rules; local helpers require a demonstrated gap, with narrow reuse of an
  existing launcher preferred over a new custom rule family. Keep application
  libraries as dependencies/configuration rather than application-specific test
  rule families; generic language/runtime adapters are a separate concern. Follow the
  [build-support language convention](docs/bazel/development/build-rules.md#build-support-languages).
- Minimize changes under `third_party/`; prefer definitions matching pinned
  BCR/RCR releases and keep necessary dependency fixes suitable for upstream
  porting. Source components should consume standard dependency APIs rather than
  newly invented APIs that require our vendored variant. Keep product/test runtime
  composition in `bazel/`; see the linked build-support convention.
- Define integration tasks at module/package scope and identify the complete
  existing test suite and required behavior checks before implementation.
  Declare a module task successful only after that whole suite passes in the
  required configurations. Prepare dependencies and runtime prerequisites
  needed by those tests. Probe runtime prerequisites from the same execution
  environment used by the tests; dependency-related skips, omitted test groups, and
  failures deferred to another session do not satisfy the completion gate.
  Keep working through in-scope failures. If an external prerequisite prevents
  completion, report the task as incomplete with the evidence and required
  next action; do not narrow the acceptance scope to claim success.
- Keep validation proportional to the affected module and behavior. Routine
  work builds affected targets and runs the changed module's complete suite
  with Cyclone DDS plus relevant behavior checks. Full system communication
  matrices are for communication-layer changes or explicitly scoped milestones,
  not automatic requirements for every commit or phase. Select the required
  middleware configurations in advance and record exactly what passed.
  Reuse passing results for unchanged code/configuration; documentation-only
  updates do not require runtime reruns. Preserve the complete module gate.
- Preserve source-owned initialization-wait strategies and native timing
  contracts when failures arise only under emulation. Keep timing accommodations
  temporary to the experiment and restore test code afterwards; do not retain
  emulator-only timeout APIs. Record unqualified originals instead of repairing
  fixture flakiness for QEMU. Follow the
  [original-test convention](docs/bazel/development/testing.md#required-test-selection).
- Treat versions, flags, and patches as hypotheses until a command in this
  branch validates them. Pin accepted inputs in git and record why in PLAN.md.
- Develop and validate Lyrical compatibility independently. When a current
  target needs a source fix, inspect AWF's Lyrical trackers and related PRs,
  compare their actual scope, and align compatible fixes where practical.
  Record local commit/PR associations and verification dates in
  `docs/bazel/UPSTREAM_AWF.md`; distinguish matching fixes from related work.
  Do not pre-apply unrelated changes or treat an upstream PR as local test
  evidence.
- Write each JOURNAL.md entry so a reader without this branch can repeat the
  experiment in their own repository. Record the purpose, prerequisites and
  inspected inputs, minimum integration pattern and rationale, transferable
  know-how and decisions, exact verification commands and observable results,
  diagnosed failures as symptom/cause/fix, and remaining limitations or next
  step. Do not rely on the diff alone to explain how the integration works.
  Keep routine build invocations in the developer guide or its topic references.
  Journals record affected build targets, configurations and results; retain
  commands for experiment-specific procedures and tests. Do not journal session
  instructions about who runs builds or when to pause.
- When an experiment establishes a generally applicable convention, update the
  [adoption checklist](docs/bazel/PLAN.md#before-starting-your-integration) and
  its linked rule/evidence in the same commit. Keep the checklist concise;
  link to the authoritative description rather than duplicate it.
- Keep one journal entry per meaningful module task. Consolidate routine
  reruns into the final result and explain consequential failures through
  their symptom, cause, and fix. Update the same entry while the task remains
  incomplete; do not create a milestone for each test invocation or label an
  incomplete module integration as successful.
- Keep developer-specific resource limits and paths in ignored
  `user.bazelrc`. Do not commit convenience symlinks or Bazel output trees.
- Run build, test, and behavior checks appropriate to each commit. State
  explicitly when a documentation-only commit has no runtime validation.
- Do not run pre-commit for this experiment. Run only targeted format and
  static checks against files changed by the current task.
  Keep diffs minimal: preserve existing declaration, argument, dependency and
  import order unless a concrete task-related reason requires changing it.
  Limit formatting to affected blocks and remove unrelated formatter changes.
- Run heavy builds sequentially and respect the resource limits in
  `user.bazelrc`.
- Costly system/deployment targets are opt-in through `--config=expensive`.
  Follow the steady-state [expensive-target convention](docs/bazel/development/testing.md#expensive-targets):
  run only affected gates when needed, reuse unchanged passing evidence, and
  never count a disabled/skipped gate as passing required module acceptance.
- Use Cyclone DDS for routine validation. Reserve Fast DDS checks for major
  milestones, and always obtain the user's approval before running any Fast
  DDS build, test, or behavior check. Earlier results do not authorize a rerun.
- Add a finding to `UPSTREAM_RCR.md` or `UPSTREAM_AWF.md` only after the
  experiment supplies reproducible evidence and the finding is useful outside
  this repository.
