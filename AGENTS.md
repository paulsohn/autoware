# Upstream fixes from the rmw_agnocast experiment

Only port **verified** fixes that apply independently to AWF Agnocast, rcl or
rclcpp. Reproduce the failure on an affected baseline and show that the same
check passes with the fix. Keep hypotheses and experiment-specific changes here.

- Use the corresponding fork in `~/workspace/agnocast`, `~/workspace/rcl` or
  `~/workspace/rclcpp`. Check for an existing upstream fix and reuse an existing
  PR branch for the same issue. Otherwise create one branch per independent fix
  from the upstream target, identifying any prerequisite branch explicitly.
- Validate the port against its base, sign off the commit and prepare local
  issue and PR drafts in the fork's `.git/pr-drafts/`. Follow its template and
  describe the reproducer, cause, scope, evidence and outstanding checks.
- Record the branch and evidence in the experiment journal. Push verified PR
  branches to the corresponding paulsohn fork. Keep drafts local. The user
  opens issues and pull requests personally.

## Integrated rmw_agnocast qualification

For production decisions, benchmark the intended deployment as one unit.
Freeze the kernel module, heap hook, agnocastlib, rmw_agnocast, rcl and
rclcpp for each arm. Keep both endpoints on the same revision. Check
the loaded driver identity and required capability inside the workload
environment, verify mapped userspace libraries and reject missing or
mismatched evidence. A shared version string cannot distinguish a
patched driver from the packaged one.

Label partial stacks as compatibility or diagnostic runs. Do not combine
a host application benchmark and a separate guest driver test into a claim
about integrated behavior. Use the [benchmark guide](experiments/rmw-agnocast/standalone/BENCHMARK.md)
for the guarded replay and required evidence.
