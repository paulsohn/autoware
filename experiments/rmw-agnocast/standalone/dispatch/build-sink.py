"""Compile one private verifier with a selectable read-only output backend."""
from pathlib import Path
import shlex
import subprocess
import sys

src = Path('/ws/src/universe_sync_benchmark')
build = Path('/ws/build/universe-pipeline/obj/universe_sync_benchmark')
target = Path('CMakeFiles/sync_fixture.dir')
out = Path('/ws/build/dispatch/universe/sink')
paired = '--paired' in sys.argv
if paired:
    sys.argv.remove('--paired')
completion = '--completion' in sys.argv
if completion:
    sys.argv.remove('--completion')
reuse = '--reuse' in sys.argv
if reuse:
    sys.argv.remove('--reuse')
probe = '--copy-faults' in sys.argv
if probe:
    sys.argv.remove('--copy-faults')
cpu = sys.argv[1:] in (['--cpu-history'], ['--native-cpu-history'])
dual = sys.argv[1:] in (['--dual-history'], ['--native-dual-history'])
native = sys.argv[1:] in (['--native-history'], ['--native-cpu-history'], ['--native-dual-history'])
long_run = native or cpu or dual or sys.argv[1:] == ['--history']
retention = long_run or sys.argv[1:] == ['--retention']
if retention:
    out = out.with_name('history' if long_run else 'retention')
if native:
    build = Path('/ws/build/universe-pipeline-native/obj/universe_sync_benchmark')
    out = out.with_name('native-history')
if cpu:
    out = out.with_name('native-cpu-history' if native else 'cpu-history')
if dual:
    out = out.with_name('native-dual-history' if native else 'dual-history')
if reuse:
    assert dual
    out = out.with_name(out.name + '-reuse')
if probe:
    assert dual
    out = out.with_name(out.name + '-faults')
if completion:
    assert reuse and not native and not probe
    out = out.with_name('completion-pair' if paired else 'completion')
assert not paired or completion
out.mkdir()
text = (src / 'fixture.cpp').read_text()
sub = '  auto sub = node->create_subscription<Cloud>("/output", qos, receive);'
data = '      const auto & bytes = static_cast<const std::vector<uint8_t> &>(c.data);'
assert text.count(sub) == text.count(data) == 1
text = '#include "host_cloud_view.hpp"\n' + text.replace(sub, '''  const bool view = std::getenv("AGNOCAST_RMW_HOST_VIEW") != nullptr;
  rclcpp::SubscriptionOptions options;
  if (view) options.acceptable_buffer_backends = "agnocast_host_view";
  auto sub = node->create_subscription<Cloud>("/output", qos, receive, options);''')
text = text.replace(data, '''      check(c.data.get_backend_type() == (view ? "agnocast_host_view" : "cpu"),
            "unexpected sink backend");
      const auto & bytes = view ?
        dynamic_cast<const rmw_agnocast::HostCloudView &>(*c.data.get_impl()).bytes() :
        static_cast<const std::vector<uint8_t> &>(c.data);''')
if retention:
    from retention import reader
    text = reader(text, cpu)
    if long_run:
        # Match the existing extended source with strict, ordered sink checks.
        text = text.replace('isolation ? 32 : 24', 'isolation ? 32 : 104')
        text = text.replace('sets == 24', 'sets == 104')
if native:
    # Use the existing local Buffer facade over the native loan. A direct
    # cross-process Buffer virtual call would use the publisher's vtable.
    marker = 'receive(native_sync::cpu_copy(std::move(loan)));'
    assert text.count(marker) == 1
    if not cpu:
        text = text.replace(marker, 'receive(native_sync::collector_view(std::move(loan)));')
    text = text.removeprefix('#include "host_cloud_view.hpp"\n')
if dual:
    marker = '    arrival[stamp] = node->now().nanoseconds() - stamp;'
    assert text.count(marker) == 1
    text = text.replace('  auto receive = [&](Cloud::ConstSharedPtr c) {',
                        '  std::map<int64_t, int64_t> copied;\n  auto receive = [&](Cloud::ConstSharedPtr c) {')
    text = text.replace(marker, Path(__file__).with_name('dual.inc').read_text().rstrip())
    marker = '    if (has_cloud) std::cout << "sample,"'
    assert text.count(marker) == 1
    text = text.replace(marker, '    std::cout << "copied," << seq << "," << copied.at(stamp) << std::endl;\n' + marker)
if reuse:
    marker = '  std::map<int64_t, int64_t> copied;'
    assert text.count(marker) == 1
    text = text.replace(marker, '''  // The verifier consumes one cloud at a time and retains no private copies.
  auto local = std::make_shared<Cloud>();
  local->data.resize(3 * segment_points * sizeof(Point));
  const auto * storage = local->data.data();
''' + marker)
    marker = '    auto local = std::make_shared<Cloud>(*c);'
    assert text.count(marker) == 1
    text = text.replace(marker, Path(__file__).with_name('reuse.inc').read_text().rstrip())
    text = text.replace('    check(dst.data() != src.data()', '''    check(dst.data() == storage, "destination moved");
    check(dst.data() != src.data()''')
    text = text.replace('  size_t live = 0;', '''  std::cout << "stable_private_buffer=" << cloud_count.load() << std::endl;
  size_t live = 0;''')
if probe:
    text = '#include <sys/resource.h>\n' + text
    text = text.replace('  std::map<int64_t, int64_t> copied;',
                        '  std::map<int64_t, int64_t> copied, faults;')
    text = text.replace('    const auto readable =', '''    struct rusage before{}, after{};
    check(!getrusage(RUSAGE_THREAD, &before), "before copy");
    const auto readable =''')
    text = text.replace('    check(ready > readable', '''    check(!getrusage(RUSAGE_THREAD, &after), "after copy");
    check(before.ru_majflt == after.ru_majflt, "major fault on copy");
    faults[stamp] = after.ru_minflt - before.ru_minflt;
    check(ready > readable''')
    text = text.replace('    std::cout << "copied,"',
                        '    std::cout << "faults," << seq << "," << faults.at(stamp) << std::endl;\n'
                        '    std::cout << "copied,"')
if completion:
    text = '#include <unistd.h>\n' + text
    for marker, addition in [
        ('  auto status = node->create_subscription<Info>', '  std::map<int64_t, int64_t> metadata;'),
        ('    check(infos.emplace', '    const auto seen = node->now().nanoseconds();'),
        ('    ++info_count;', '    metadata.emplace(rclcpp::Time(m->header.stamp).nanoseconds(), seen);'),
        ('    std::ofstream(path / "sink-ready")', Path(__file__).with_name('completion.inc').read_text()),
        ('    std::ifstream in(path / "stamps");', Path(__file__).with_name('completion-end.inc').read_text()),
        ('    std::cout << "copied,"', '    std::cout << "metadata," << seq << "," << metadata.at(stamp) - stamp << std::endl;'),
    ]:
        assert text.count(marker) == 1, marker
        text = text.replace(marker, addition + '\n' + marker)
if paired:
    # Both arms validate the same private bytes. Release the loan in the
    # cloud callback even if the point checks run in the metadata callback.
    start = text.index('    auto & offsets = verified[stamp];')
    end = text.index('  // The verifier consumes', start)
    checks = text[start:end]
    text = text[:start] + '  };\n' + text[end:]
    marker = '  auto receive = [&](Cloud::ConstSharedPtr c) {'
    assert text.count(marker) == 1
    text = text.replace(marker, '''  const bool defer = std::getenv("SYNC_DEFER_POINTS") != nullptr;
  std::cout << "defer_points=" << defer << std::endl;
  int64_t pending = 0;
  auto check_points = [&](int64_t stamp) {
    if (pending != stamp || (defer && !infos.count(stamp))) return;
    const auto & c = *local;
    const auto & bytes = static_cast<const std::vector<uint8_t> &>(c.data);
    const int seq = sequence.at(stamp);
    pending = 0;
''' + checks + marker + '''
    check(!pending, "unverified private buffer would be overwritten");''')
    marker = '    verify_payload(*c, cloud_count.load(), stamp);'
    assert text.count(marker) == 1
    text = text.replace(marker, marker + '\n    pending = stamp;\n    check_points(stamp);')
    text = text.replace('    ++info_count;', '''    check_points(rclcpp::Time(m->header.stamp).nanoseconds());
    ++info_count;''')
    text = text.replace('  const auto spin_ns =', '''  check(!pending && verified.size() == size_t(sets), "missing point checks");
  const auto spin_ns =''')
(out / 'fixture.cpp').write_text(text)
flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args and '-DNDEBUG' in args
assert ('-DSYNC_NATIVE' in args) == native
link = shlex.split((build / target / 'link.txt').read_text())
obj = out / 'fixture.cpp.o'
subprocess.run([link[0], *args, '-I', src, '-I/ws/src/rmw_agnocast', '-c',
                out / 'fixture.cpp', '-o', obj], cwd=build, check=True)
link[link.index(str(target / obj.name))] = str(obj)
link[link.index('-o') + 1] = str(out / 'sync_fixture')
link = [a.replace(f'={target}/link.d', f'={out}/link.d') for a in link]
subprocess.run(link, cwd=build, check=True)

launch = (src / 'launch/three_lidar.launch.py').read_text()
marker = '    sink = Node(package="universe_sync_benchmark", executable="sync_fixture",'
assert launch.count(marker) == 1
launch = launch.replace(marker, '''    if os.environ["SYNC_SINK_BACKEND"] in ("view", "hold", "release", "dual"):
        sink_env["AGNOCAST_RMW_HOST_VIEW"] = "1"
    sink = Node(package="universe_sync_benchmark", executable="''' + str(out / 'sync_fixture') + '''",''')
if long_run:
    marker = 'dict(env, PIPELINE_SOURCE="1")'
    assert launch.count(marker) == 1
    launch = launch.replace(marker, 'dict(env, PIPELINE_SOURCE="1", SYNC_EXTENDED="1")')
(out / 'sink.launch.py').write_text(launch)
