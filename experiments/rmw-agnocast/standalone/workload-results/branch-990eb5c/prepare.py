"""Create two disposable colcon source trees using the qualified fixture inputs."""
from pathlib import Path
import shutil

g = Path("build/early/generic")
f = g / "full-990eb5c"
d = g / "branch-990eb5c"
obj = Path("build/universe-pipeline-native/obj/universe_crop_benchmark")


def replace(text, before, after):
    assert text.count(before) == 1, before
    return text.replace(before, after)


for arm in ("native", "ros"):
    src = d / arm / "src"
    src.parent.mkdir(exist_ok=True)
    shutil.copytree(f / "pressure/src", src, dirs_exist_ok=True)
    shutil.copy(d / "trace.cpp", src)
    if arm == "native":
        shutil.copy(obj / "filter.cpp", src)
        shutil.copy(g / "broad-629a9d6/universe/native-crop.cpp", src / "crop.cpp")
        shutil.copy("src/universe_crop_benchmark/endpoint.cpp", src)
    cmake = src / "CMakeLists.txt"
    s = cmake.read_text()
    if arm == "native":
        s = '\n'.join(line for line in s.splitlines() if not any(
            k in line for k in ('/buffer_crop',' BEFORE PRIVATE','shmem_buffer::','target_compile_definitions')))
        s = s.replace("ament_package()", "autoware_agnocast_wrapper_setup(universe_crop)\nautoware_agnocast_wrapper_setup(universe_endpoint)\nament_package()")
    s = s.replace("ament_package()", """
add_library(branch_trace SHARED trace.cpp)
target_link_libraries(branch_trace dl)
target_link_libraries(universe_endpoint branch_trace)
target_link_libraries(universe_crop branch_trace)
ament_package()""")
    cmake.write_text(s)
    header = '#include <cstdint>\nextern "C" void stage_mark(const char *, int64_t = 0);\n'
    file = src / "endpoint.cpp"
    s = file.read_text()
    start = '    if (!pub_->get_subscription_count()) return;'
    s = replace(s, start, start + '\n    stage_mark("prepare");')
    s = replace(s, '    auto msg = ' if arm == 'native' else '    auto * msg = ',
                '    stage_mark("allocating");\n    auto msg = ' if arm == 'native'
                else '    stage_mark("allocated");\n    auto * msg = ')
    if arm == 'native':
        s = replace(s, '    msg->header.frame_id =', '    stage_mark("allocated");\n    msg->header.frame_id =')
    s = replace(s, '    msg->header.stamp = stamp;', '    msg->header.stamp = stamp;\n    stage_mark("source", stamp.nanoseconds());')
    s = replace(s, '    if (++frame_ == frames)', '    stage_mark("sent", stamp.nanoseconds());\n    if (++frame_ == frames)')
    s = replace(s, '    const auto latency =', '    stage_mark("sink", rclcpp::Time(msg.header.stamp).nanoseconds());\n    const auto latency =')
    file.write_text(header + s)
    file = src / "filter.cpp"
    s = file.read_text()
    i = s.index('::faster_input_indices_callback(')
    i = s.index('{', i)+1
    tail = s[i:]
    stamp = 'rclcpp::Time(cloud->header.stamp).nanoseconds()'
    tail = '\n  const auto bench_stamp = '+stamp+';\n  stage_mark("callback", bench_stamp);' + tail
    key = '  if (std::getenv("AGNOCAST_RMW_HOST_LOAN")) {' if arm=='ros' else '  auto output = allocate_output_message();'
    tail = replace(tail, key, '  stage_mark("new_output", bench_stamp);\n'+key)
    for value in ('output','loan') if arm == 'ros' else ('output',):
        key = 'pub_output_->publish(std::move('+value+'));'
        tail = replace(tail, key, 'stage_mark("publish", bench_stamp);\n  '+key+'\n  stage_mark("sent", bench_stamp);')
    file.write_text(header + s[:i] + tail)
    file = src / "crop.cpp"
    s = file.read_text()
    i = s.index('::faster_filter(')
    i = s.index('{',i)+1
    s = s[:i] + '\n  const auto bench_stamp = rclcpp::Time(input->header.stamp).nanoseconds();\n  stage_mark("crop", bench_stamp);' + s[i:]
    for marker,key in [('bytes','  const std::vector<uint8_t> & bytes =' if arm=='native' else '  benchmark::InputBytes view('),
                       ('resize','  output.data.resize(input_size);' if arm=='native' else '  benchmark::resize_point_payload('),
                       ('loop','  size_t output_size = 0;'),('finish','  output.data.resize(output_size);')]:
        s = replace(s, key, '  stage_mark("'+marker+'", bench_stamp);\n'+key)
    file.write_text(header+s)

# Preload the same linked probe before process startup to observe transport events.
s = (f/'run_detail.py').read_text()
key = '        if role in role_cpus:'
s = replace(s, key, '''        library = os.environ["BENCH_PROBE"]
        child_env["LD_PRELOAD"] += ":" + library
        child_env["BRANCH_TIMES"] = str(out.with_suffix("." + label))
''' + key)
(d/'diagnostic.py').write_text(s)
s = (f/'view-runtime.sh').read_text()
s = s.replace('full-990eb5c/pressure/build/universe_crop_benchmark/', 'branch-990eb5c/$BENCH_BUILD/build/universe_crop_benchmark/')
s = s.replace('/ws/build/ipc-stage/ros/install/universe_crop_benchmark/lib/libuniverse_endpoint', '/ws/build/$crop_tree/install/universe_crop_benchmark/lib/libuniverse_endpoint')
s = s.replace('full-990eb5c/cid', 'branch-990eb5c/cid')
(d/'diag-runtime.sh').write_text(s)
s = (d/'view.sh').read_text().replace('full-990eb5c/view-runtime.sh','branch-990eb5c/diag-runtime.sh')
s = s.replace('full-990eb5c/run_detail.py','branch-990eb5c/diagnostic.py').replace('$f/crop/', '$f/traces/')
(d/'diag.sh').write_text(s)
