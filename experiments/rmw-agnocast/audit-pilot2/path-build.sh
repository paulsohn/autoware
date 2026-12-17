set -e
cd /work
src=/repo/experiments/rmw-agnocast/standalone/workload-results/final-19183e3/scripts/probe
mkdir -p path-probe
cp "$src"/{sample.cpp,CMakeLists.txt,cie_benchmark_qos.cpp} path-probe/
cd path-probe
sed -i 's/ITEMS ros native/ITEMS ros/;s/ITEMS scalar twist imu path image/ITEMS path/' CMakeLists.txt
python3 - <<'PY'
from pathlib import Path
p=Path("sample.cpp")
s=p.read_text().replace("int64_t arrival{}", "int64_t done{}; uintptr_t label{}; int64_t arrival{}")
s=s.replace("  std::array<Sample,frames>", """  const bool ordinary = std::getenv("ORDINARY") != nullptr;
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  require(paths.find(std::string(std::getenv("EXPECT_LIB")) + "/librmw_agnocast.so") != paths.npos);
  require(paths.find("/work/candidate/install/rclcpp/lib/librclcpp.so") != paths.npos);
  require(paths.find("/work/candidate/install/agnocastlib/lib/libagnocast.so") != paths.npos);
  std::array<Sample,frames>""")
s=s.replace("    auto loan=pub->borrow_loaned_message();", """    if (ordinary) {
      T value;
      fill(value,i,size);
      row.output=reinterpret_cast<uintptr_t>(&value);
      row.data_out=storage(value);
      row.label=reinterpret_cast<uintptr_t>(value.poses.back().header.frame_id.data());
      row.publish=now();
      pub->publish(value);
      row.done=now();
      return;
    }
    auto loan=pub->borrow_loaned_message();""")
s=s.replace("    row.data_out=storage(value);\n    row.publish", """    row.data_out=storage(value);
    row.label=reinterpret_cast<uintptr_t>(value.poses.back().header.frame_id.data());
    row.publish""").replace("pub->publish(std::move(loan));","pub->publish(std::move(loan)); row.done=now();").replace("row.data_in=storage(*msg);","row.data_in=storage(*msg); row.label=reinterpret_cast<uintptr_t>(msg->poses.back().header.frame_id.data());").replace("<<x.data_out<<","<<x.data_out<<' '<<x.label<<' '<<x.done<<")
p.write_text(s)
PY
cd ..
source ros/install/local_setup.bash
source candidate/install/local_setup.bash
colcon build --paths path-probe --executor sequential --build-base path-build --install-base path-install --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
