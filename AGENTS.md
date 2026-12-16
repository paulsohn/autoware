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
