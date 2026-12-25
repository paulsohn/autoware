from pathlib import Path
src=Path('../../qualification/image/traffic')
target=Path('ws/src/gap_probe')
target.mkdir(exist_ok=True)
(target/'CMakeLists.txt').write_text((src/'CMakeLists.txt').read_text().replace('traffic_probe','gap_probe'))
(target/'cie_benchmark_qos.cpp').write_text((src/'cie_benchmark_qos.cpp').read_text())
s=(src/'sample.cpp').read_text()
start=s.index('    auto start=Clock::now()+100ms;')
end=s.index('  } else {',start)
s=s[:start]+'''    std::array<Clock::time_point,frames> deadlines;
    std::istringstream gaps(std::getenv("GAPS"));
    deadlines[0]=Clock::now()+150ms;
    for(int i=1;i<frames;++i) {
      int gap=0;
      require(bool(gaps>>gap) && gap>=20 && gap<=200);
      deadlines[i]=deadlines[i-1]+std::chrono::milliseconds(gap);
    }
    // Optional diagnostic only. Wake an otherwise sleeping thread without
    // touching the sample or acquiring an Agnocast or ROS lock.
    std::thread pulse;
    std::array<int64_t,frames> wakes{};
    if (const char * setting=std::getenv("PULSE_CPU")) {
      int cpu=std::stoi(setting);
      pulse=std::thread([&,cpu] {
        bind(cpu);
        for(int i=0;i<frames;++i) {
          std::this_thread::sleep_until(deadlines[i]-3ms);
          wakes[i]=now();
        }
      });
    }
    for(int i=0;i<frames;++i) {
      std::this_thread::sleep_until(deadlines[i]);
      send(i,nullptr);
    }
    if (pulse.joinable()) {
      pulse.join();
      for(int i=0;i<frames;++i) results[i].verified=wakes[i];
    }
''' + s[end:]
(target/'sample.cpp').write_text('#include <sstream>\n'+s)
