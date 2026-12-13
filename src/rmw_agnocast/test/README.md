# RMW contract tests

Use a Lyrical workspace with the patched rclcpp and the matching agnocastlib.
The tests use the real driver and heap hook. Choose an unused ROS domain
because some cases check exact endpoint counts. The domain isolation test
also uses the next domain modulo 101.

From the workspace root, source the ROS underlay and any dependency overlays.
For the packaged 2.4.1 hook, run

```bash
unset LD_PRELOAD
export ROS_DOMAIN_ID=73
export AGNOCAST_HOOK="$(dpkg-query -L agnocast-heaphook-v2.4.1 | grep '/libagnocast_heaphook[.]so$')"
test -f "$AGNOCAST_HOOK"
test -r /dev/agnocast
test -w /dev/agnocast
export CMAKE_BUILD_PARALLEL_LEVEL=1
colcon build --executor sequential --packages-up-to rmw_agnocast --cmake-args -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Release
source install/local_setup.bash
colcon test --packages-select rmw_agnocast --return-code-on-test-failure --ctest-args --output-on-failure
colcon test-result --test-result-base build/rmw_agnocast --verbose
```

For a different installation, export the absolute path to the matching hook.
An unset or empty `AGNOCAST_HOOK` skips the suite. A configured but invalid
path or inaccessible device fails it. Check the skip count before accepting
a run. The runner selects the build-tree RMW and preloads the hook only for
its child processes. It clears gateway configuration for local tests.

CTest runs the scenarios serially. To repeat one, append `-R '^topic_loan$'`
after `--output-on-failure`. The rosout test takes about 25 seconds because it
waits for real samples to expire. The lease test stops, resumes and kills
its own server. The deadline test counts C++ allocations inside its own
executable. The reader failure probe uses private reader state to inject
exceptions without adding fault switches to the middleware.

If three-process cases fail with `cannot watch local graph`, check the user's
available inotify instances. Containers sharing a host UID can share that
quota. An isolated test UID can avoid contention with desktop applications.
