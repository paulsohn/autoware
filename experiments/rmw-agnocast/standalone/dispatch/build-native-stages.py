"""Add the standalone stage markers to private native crop and sync DSOs."""
from pathlib import Path
import shlex
import shutil
import subprocess

root = Path('/ws/build/universe-pipeline-native/obj')
out = Path('/ws/build/dispatch/universe/native-stages')
out.mkdir()
header = Path('/ws/src/universe_sync_benchmark/stage_trace.hpp')


def replace(path, marker, replacement):
    text = path.read_text()
    assert text.count(marker) == 1, path
    path.write_text(text.replace(marker, replacement))


def relink(name, relative):
    build = root / f'universe_{name}_benchmark'
    target = Path(f'CMakeFiles/universe_{name}.dir')
    flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
                 if ' = ' in line)
    args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
    assert '-O3' in args and '-DNDEBUG' in args
    link = shlex.split((build / target / 'link.txt').read_text())
    obj = out / (relative + '.o')
    subprocess.run([link[0], '-include', header, '-I', out / 'loan-input', *args,
                    '-c', out / relative, '-o', obj], cwd=build, check=True)
    link[link.index(str(target / (relative + '.o')))] = str(obj)
    link[link.index('-o') + 1] = str(out / f'libuniverse_{name}.so')
    link = [a.replace(f'={target}/link.d', f'={out}/{name}.d') for a in link]
    subprocess.run(link, cwd=build, check=True)


shutil.copytree(root / 'universe_sync_benchmark/loan-input', out / 'loan-input')
sync = 'loan-input/concatenate_and_time_sync_node.cpp'
replace(out / sync, 'this->cloud_callback(native_sync::collector_view(std::move(loan)), topic);',
        '''auto msg = native_sync::collector_view(std::move(loan));
        if (lidar_trace::enabled()) lidar_trace::mark("sync_in", rclcpp::Time(msg->header.stamp).nanoseconds());
        this->cloud_callback(std::move(msg), topic);''')
ipp, = (out / 'loan-input').rglob('concatenate_and_time_sync_node.ipp')
publish = 'native_sync::publish(*concatenated_cloud_publisher_, *concatenated_cloud_result.concatenate_cloud_ptr);'
replace(ipp, publish, '''const auto trace_stamp = rclcpp::Time(concatenated_cloud_result.concatenate_cloud_ptr->header.stamp).nanoseconds();
    if (lidar_trace::enabled()) lidar_trace::mark("out_start", trace_stamp);
    ''' + publish + '''
    if (lidar_trace::enabled()) lidar_trace::mark("out_return", trace_stamp);''')
relink('sync', sync)

shutil.copyfile(root / 'universe_crop_benchmark/filter.cpp', out / 'filter.cpp')
replace(out / 'filter.cpp', '    auto depth = max_queue_size_;', '''    if (lidar_trace::enabled()) {
      cb = [inner = cb](const PointCloud2ConstPtr msg) {
        const auto stamp = rclcpp::Time(msg->header.stamp).nanoseconds();
        lidar_trace::mark("crop_in", stamp);
        inner(msg);
        lidar_trace::mark("crop_out", stamp);
      };
    }
    auto depth = max_queue_size_;''')
relink('crop', 'filter.cpp')
